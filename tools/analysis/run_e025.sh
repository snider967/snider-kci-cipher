#!/bin/sh
# E-025: held-out evaluation of the frozen v06d table (pre-registration: docs/data/2026-12-16-x86_64/E-025-preregistration.md).
# Run from the repository root: sh tools/analysis/run_e025.sh. About 12.5 h on 8 threads. Blocks run in the registered order;
# a finished block's file is kept, so a rerun after an interruption skips it. A block cut off mid-way is rerun from its start.
set -eu
OUT=docs/data/2026-12-16-x86_64
BIN=./build/kci_compare
git diff --quiet HEAD -- tools tests || { echo "run_e025: uncommitted changes under tools/ or tests/: commit them first"; exit 1; }
make -s "$BIN"   # rebuilt if analysis_common.h changed, so the binary is built from the checked source
python3 -I -m unittest discover -s tests/analysis -k V06dIsFrozen   # the table in the source is the frozen one
decks() { i=$1; while [ "$i" -le "$2" ]; do printf '%s ' "$i"; i=$((i + 1)); done; }

block() {   # block NAME R SEEDX K LIST...
    name=$1 R=$2 sx=$3 K=$4; shift 4
    f="$OUT/$name.txt"
    if [ -f "$f" ] && grep -q '^# done' "$f"; then echo "$name: done already"; return; fi
    {
        echo "# E-025 $name: kci_compare --table v06d --seedx $sx pnbtopk $R 3 24 12 $K ($# instances)"
        echo "# started $(date -u +%Y-%m-%dT%H:%MZ), $(uname -m), $(nproc) threads, $(gcc --version | head -1), commit $(git rev-parse --short HEAD)"
    } > "$f"
    "$BIN" --table v06d --seedx "$sx" pnbtopk "$R" 3 24 12 "$K" "$@" >> "$f"
    echo "# done $(date -u +%Y-%m-%dT%H:%MZ)" >> "$f"
    echo "$name: $(grep -c '^topk' "$f") instances"
}

for s in 1 2 3 4 5; do block "e025-a-chacha-s$s" 6 "$s" 8 chacha; done
block e025-a-s2 6 2 8 $(decks 7000 7063)
for s in 1 2 3 4 5; do block "e025-b-chacha-s$s" 5 "$s" 8 chacha; done
block e025-b-s2 5 2 8 $(decks 7000 7031)
block e025-a-s3 6 3 8 $(decks 7000 7063)
for s in 1 2 3 4 5; do block "e025-c-chacha-s$s" 6 "$s" 16 chacha; done
block e025-c-s4 6 4 16 $(decks 7000 7031)
echo "E-025 run complete"
