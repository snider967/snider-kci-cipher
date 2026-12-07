#!/bin/sh
# Before/after study for the AVX2 Poly1305 path: this tree ("new") against a base commit ("old", default origin/main
# before the change), same harness (bench/perf/kci_perf.c from this tree), same protocol as run_study.sh:
# runs interleaved across the 4 binaries with a rotating order, randomised cell order inside each round.
# Writes bench/perf/results/$TAG/ (speed CSVs gzipped, check and ct CSVs, meta.csv). Keep the machine idle.
#   sh bench/perf/ab_poly1305.sh 2026-12-06-poly1305-avx2 6b9a4c6
# Env: CCS (compilers, default "gcc clang"), EXP (pre-registered criteria for ab_analyze.py, default E-001), TITLE,
# CT (dudect targets on the gcc-new build, default "poly1k aead1k aead64 memcmp").
set -e
cd "$(dirname "$0")/../.."
TAG=${1:?tag}; BASE=${2:-origin/main}
CCS=${CCS:-gcc clang}; CT=${CT:-poly1k aead1k aead64 memcmp}; EXP=${EXP:-E-001}; TITLE=${TITLE:-AVX2 Poly1305}
export KCI_PERF_BASELINES=1   # baselines (drift controls) in every build, portable ones too
NEWFLAGS=${NEWFLAGS:-}   # extra CFLAGS for the new build only (e.g. a kernel variant in a pilot)
RUNS=${RUNS:-5}; ROUNDS=${ROUNDS:-60}; MS=${MS:-4}; CTN=${CTN:-5000000}
OUT=bench/perf/results/$TAG; mkdir -p $OUT
OLD=build-ab-base; rm -rf $OLD; mkdir -p $OLD
git archive "$BASE" | tar -x -C $OLD
CCS=$(for cc in $CCS; do command -v $cc >/dev/null 2>&1 && echo $cc; done | tr "\n" " ")
for cc in $CCS; do
  # new: this tree (AVX2 dispatch, the default build)
  b=build-perf-$cc-new
  make -s BUILD=$b CC=$cc CFLAGS="-O2 $NEWFLAGS" $b/libkci.a
  $cc -std=c11 -O2 -Wall -Wextra -Iinclude -Isrc/core -DKCI_PERF_CFLAGS="\"$cc -O2 (this tree)\"" \
      bench/perf/kci_perf.c $b/libkci.a -ldl -lpthread -lm -o $b/kci_perf
  # old: the base commit's library, same harness
  b=build-perf-$cc-old
  (cd $OLD && make -s BUILD=lib-$cc CC=$cc CFLAGS="-O2" lib-$cc/libkci.a)
  mkdir -p $b
  $cc -std=c11 -O2 -Wall -Wextra -I$OLD/include -I$OLD/src/core -DKCI_PERF_CFLAGS="\"$cc -O2 (base $BASE)\"" \
      bench/perf/kci_perf.c $OLD/lib-$cc/libkci.a -ldl -lpthread -lm -o $b/kci_perf
done
B=""; for cc in $CCS; do B="$B $cc-new $cc-old"; done; NB=$(echo $B | wc -w)
{ echo "date,$(date -Is)"; echo "kernel,$(uname -r)"; echo "loadavg_start,$(cat /proc/loadavg)";
  echo "git_new,$(git rev-parse HEAD) + working tree"; echo "git_old,$(git rev-parse "$BASE")";
  echo "runs,$RUNS"; echo "experiment,$EXP"; echo "title,$TITLE"; echo "rounds,$ROUNDS"; echo "batch_ms,$MS"; echo "ct_n,$CTN"; echo "newflags,$NEWFLAGS"; } > $OUT/meta.csv
for b in $B; do build-perf-$b/kci_perf check > $OUT/check-$b.csv; done
i=0
for run in $(seq 1 $RUNS); do
  set -- $B; n=$((i % NB)); while [ $n -gt 0 ]; do x=$1; shift; set -- "$@" $x; n=$((n-1)); done
  for b in "$@"; do
    echo "speed run $run $b $(date +%T)" >&2
    build-perf-$b/kci_perf speed $run $ROUNDS $MS > $OUT/speed-$b-run$run.csv
  done
  i=$((i+1))
done
for t in $CT; do
  echo "ct gcc-new $t $(date +%T)" >&2; build-perf-gcc-new/kci_perf ct $t $CTN > $OUT/ct-gcc-new-$t.csv; done
echo "loadavg_end,$(cat /proc/loadavg)" >> $OUT/meta.csv
echo "date_end,$(date -Is)" >> $OUT/meta.csv
gzip -9f $OUT/speed-*.csv
rm -rf $OLD
echo DONE >&2
