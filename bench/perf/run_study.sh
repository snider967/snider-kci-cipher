#!/bin/sh
# Full runtime/performance study. Run from anywhere; writes bench/perf/results/$TAG/*.csv (gzipped at the end).
# Keep the machine otherwise idle while it runs.
set -e
cd "$(dirname "$0")/../.."
TAG=${1:-$(date +%Y-%m-%d)}
RUNS=${RUNS:-5}; ROUNDS=${ROUNDS:-60}; MS=${MS:-4}; CTN=${CTN:-5000000}
OUT=bench/perf/results/$TAG; mkdir -p $OUT
sh bench/perf/build.sh
B="gcc-avx2 gcc-portable clang-avx2 clang-portable"
{ echo "date,$(date -Is)"; echo "kernel,$(uname -r)"; echo "loadavg_start,$(cat /proc/loadavg)";
  echo "git,$(git rev-parse HEAD)"; echo "runs,$RUNS"; echo "rounds,$ROUNDS"; echo "batch_ms,$MS"; echo "ct_n,$CTN"; } > $OUT/meta.csv
for b in $B; do build-perf-$b/kci_perf check > $OUT/check-$b.csv; done
# throughput: runs interleaved across builds, order rotated each run
i=0
for run in $(seq 1 $RUNS); do
  set -- $B; n=$((i % 4)); while [ $n -gt 0 ]; do x=$1; shift; set -- "$@" $x; n=$((n-1)); done
  for b in "$@"; do
    echo "speed run $run $b $(date +%T)" >&2
    build-perf-$b/kci_perf speed $run $ROUNDS $MS > $OUT/speed-$b-run$run.csv
  done
  i=$((i+1))
done
for b in gcc-avx2 clang-avx2; do for run in 1 2 3; do
  echo "kdf $b $run $(date +%T)" >&2; build-perf-$b/kci_perf kdf $run 7 > $OUT/kdf-$b-run$run.csv; done; done
for b in gcc-avx2 gcc-portable; do for run in 1 2; do
  echo "threads $b $run $(date +%T)" >&2; build-perf-$b/kci_perf threads $run 5 1.0 > $OUT/threads-$b-run$run.csv; done; done
for b in gcc-avx2 gcc-portable; do for t in keysetup block stream512 aead64 ctmemcmp memcmp; do
  echo "ct $b $t $(date +%T)" >&2; build-perf-$b/kci_perf ct $t $CTN > $OUT/ct-$b-$t.csv; done; done
PY=python3; [ -x .venv/bin/python ] && .venv/bin/python -c "import numpy" 2>/dev/null && PY=.venv/bin/python
if $PY -c "import numpy" 2>/dev/null; then
  for run in 1 2 3; do echo "legacy $run $(date +%T)" >&2; $PY -I bench/perf/legacy_py.py $run > $OUT/legacy-py-run$run.csv; done
else echo "legacy,skipped,numpy not installed" >> $OUT/meta.csv; fi
echo "loadavg_end,$(cat /proc/loadavg)" >> $OUT/meta.csv
echo "date_end,$(date -Is)" >> $OUT/meta.csv
gzip -9f $OUT/speed-*.csv
echo DONE >&2
