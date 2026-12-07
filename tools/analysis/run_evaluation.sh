#!/bin/sh
# Run the KCI-20 evaluation (E-008) and keep every raw output in docs/data/<date>/ for tools/analysis/compare_report.py.
#   sh tools/analysis/run_evaluation.sh [OUTDIR]          (default docs/data/$(date +%F)-$(uname -m))
# Analysis: schedule, diffusion, portability (3 and 4 rounds), statistics, tamper, deck recovery, PNB (build/kci_compare, OpenMP).
# Speed: kci_perf speed twice (plus dudect constant-time targets), once with OpenSSL's AES hardware paths masked (x86: AES-NI + PCLMULQDQ; ARM64: AES + PMULL),
# to model CPUs without AES instructions. Run on an idle machine; the analysis part uses every core, the speed part one.
# Copyright 2026 snider967. Licensed under the Apache License, Version 2.0.
set -e
cd "$(dirname "$0")/../.."
OUT=${1:-docs/data/$(date +%F)-$(uname -m)}
mkdir -p "$OUT"
CC=${CC:-gcc}
make -s analysis
b=build-perf-eval
make -s BUILD=$b CC=$CC CFLAGS="-O2" $b/libkci.a
$CC -std=c11 -O2 -Wall -Wextra -Iinclude -Isrc/core -DKCI_PERF_CFLAGS="\"$CC -O2\"" \
    bench/perf/kci_perf.c $b/libkci.a -ldl -lpthread -lm -o $b/kci_perf
{ echo "date $(date -Is)"; echo "machine $(uname -srm)"; echo "cpu $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')";
  echo "nproc $(nproc)"; echo "compiler $($CC --version | head -1)"; echo "git $(git rev-parse HEAD)$(git diff --quiet || echo ' + working tree')"; } > "$OUT/meta.txt"

if [ -z "$SKIP_ANALYSIS" ]; then
  build/kci_compare schedule 1000000 2000 > "$OUT/schedule.txt"
  build/kci_compare tamper 2000 > "$OUT/tamper.txt"
  build/kci_compare diffusion 20 > "$OUT/diffusion.txt"
  build/kci_compare portability 3 22 32 > "$OUT/portability3.txt"
  build/kci_compare portability 4 20 8 > "$OUT/portability4.txt"
  build/kci_compare stats 1000 1048576 > "$OUT/stats.txt"
  # deck recovery (E-009, E-010): about 25 minutes on 12 threads
  for a in "2 2 10 12 50:deckrec-r2d2" "3 3 14 12 50:deckrec-r3d3" "3 3 14 16 50:deckrec-r3d3-t16-posthoc" "3 1 12 16 50:deckrec-r3d1" \
           "4 1 20 20 32:deckrec-r4d1" "3 1 14 18 50 2:e010-r3-last1" "3 2 14 16 50 1:e010-r3-last2" "3 1 14 18 50 0:e010-r3-first1" \
           "3 3 12 16 50:e010-r3d3-n12" "3 3 16 16 50:e010-r3d3-n16" "4 1 21 22 32 3:e010-r4-last1"; do
    build/kci_compare deckrec ${a%%:*} > "$OUT/${a##*:}.txt"
  done
  # PNB key recovery (E-011, gamma 0.5) and the post-hoc PNB-set size sweep (E-012): about 25 minutes on 12 threads
  for a in "5 3 22 8:pnb-r5-f3" "5 2 22 8:pnb-r5-f2" "6 3 24 4:pnb-r6-f3"; do
    build/kci_compare pnb ${a%%:*} > "$OUT/${a##*:}.txt"
  done
  for a in "5 3 22 8:pnbsweep-r5-f3" "6 3 24 8:pnbsweep-r6-f3" "5 2 22 8:pnbsweep-r5-f2" "7 3 26 4:pnbsweep-r7-f3"; do
    build/kci_compare pnbsweep ${a%%:*} > "$OUT/${a##*:}.txt"
  done
fi

ROUNDS=${ROUNDS:-30}
case "$(uname -m)" in
  x86_64) MASK="OPENSSL_ia32cap=~0x200000200000000" ;;      # clear AES-NI (bit 57) and PCLMULQDQ (bit 33)
  aarch64) MASK="OPENSSL_armcap=0x1" ;;                      # NEON only: no AES, PMULL, SHA
  *) MASK="" ;;
esac
$b/kci_perf speed 1 $ROUNDS 4 > "$OUT/speed.csv"
[ -n "$MASK" ] && env $MASK $b/kci_perf speed 2 $ROUNDS 4 > "$OUT/speed-noaeshw.csv" && echo "noaeshw_env $MASK" >> "$OUT/meta.txt"
for t in aead64 aead1k aead1500 memcmp; do $b/kci_perf ct $t ${CTN:-1000000} > "$OUT/ct-$t.csv"; done
echo "date_end $(date -Is)" >> "$OUT/meta.txt"
echo "wrote $OUT"
