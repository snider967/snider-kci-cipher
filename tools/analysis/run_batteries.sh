#!/bin/sh
# E-018 (B8): PractRand and TestU01 on KCI-20 / ChaCha20 keystream. Needs build/kci_keystream, build/kci_testu01
# (make TESTU01=<prefix> build/kci_testu01) and PractRand's RNG_test (PRACTRAND=<path to RNG_test>).
# Usage: sh tools/analysis/run_batteries.sh small|practrand|crush|full20 OUTDIR [JOBS]
set -e
cd "$(dirname "$0")/../.."
what=$1; OUT=$2; JOBS=${3:-4}
PR=${PRACTRAND:-$HOME/opt/kci-thirdparty/RNG_test}
mkdir -p "$OUT"
configs() { for R in 1 2 3 4 5 6; do echo "chacha $R 1"; for s in 1 2 3; do echo "kci $R $s"; done; done; }
case $what in
small)
  configs | xargs -P "$JOBS" -L 1 sh -c 'build/kci_testu01 --testu01 small $0 $1 $2 > "'"$OUT"'/testu01-small-$0-R$1-s$2.txt" 2>&1' ;;
practrand)   # stop at the first FAIL (RNG_test exits after a failure with -tlfail, the default) or at 16 GB
  configs | xargs -P "$JOBS" -L 1 sh -c 'build/kci_keystream $0 $1 $2 | "'"$PR"'" stdin32 -tlmax 16GB > "'"$OUT"'/practrand-$0-R$1-s$2.txt" 2>&1 || true' ;;
crush)
  for c in "chacha 3 1" "kci 3 1" "chacha 4 1" "kci 4 1" "chacha 20 1" "kci 20 1" "kci 5 1"; do echo "$c"; done |
    xargs -P "$JOBS" -L 1 sh -c 'build/kci_testu01 --testu01 crush $0 $1 $2 > "'"$OUT"'/testu01-crush-$0-R$1-s$2.txt" 2>&1' ;;
full20)
  for c in "kci 20 1" "chacha 20 1"; do echo "$c"; done |
    xargs -P 2 -L 1 sh -c 'build/kci_keystream $0 $1 $2 | "'"$PR"'" stdin32 -tlmax 256GB -multithreaded > "'"$OUT"'/practrand-$0-R$1-s$2-256GB.txt" 2>&1 || true' ;;
*) echo "usage: run_batteries.sh small|practrand|crush|full20 OUTDIR [JOBS]"; exit 2 ;;
esac
