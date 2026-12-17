#!/bin/sh
# E-025: held-out evaluation of the frozen v06d table (pre-registration: docs/data/2026-12-16-x86_64/E-025-preregistration.md).
# Run from the repository root: sh tools/analysis/run_e025.sh. About 9 h on 8 threads. Blocks run in the registered order;
# a finished block's file is kept, so a rerun after an interruption skips it. A block cut off mid-way is rerun from its start.
set -eu
OUT=docs/data/2026-12-16-x86_64
BIN=./build/kci_compare
make -s "$BIN"
python3 -I -m unittest discover -s tests/analysis -k V06dIsFrozen   # the table in the binary is the frozen one
decks() { i=$1; while [ "$i" -le "$2" ]; do printf '%s ' "$i"; i=$((i + 1)); done; }

block() {   # block NAME R SEEDX LIST...
    name=$1 R=$2 sx=$3; shift 3
    f="$OUT/$name.txt"
    if [ -f "$f" ] && grep -q '^# done' "$f"; then echo "$name: done already"; return; fi
    {
        echo "# E-025 $name: kci_compare --table v06d --seedx $sx pnbtopk $R 3 24 12 8 ($# instances)"
        echo "# started $(date -u +%Y-%m-%dT%H:%MZ), $(uname -m), $(nproc) threads, $(gcc --version | head -1), commit $(git rev-parse --short HEAD)"
    } > "$f"
    "$BIN" --table v06d --seedx "$sx" pnbtopk "$R" 3 24 12 8 "$@" >> "$f"
    echo "# done $(date -u +%Y-%m-%dT%H:%MZ)" >> "$f"
    echo "$name: $(grep -c '^topk' "$f") instances"
}

for s in 1 2 3 4 5; do block "e025-a-chacha-s$s" 6 "$s" chacha; done
block e025-a-s1 6 1 $(decks 7000 7063)
for s in 1 2 3 4 5; do block "e025-b-chacha-s$s" 5 "$s" chacha; done
block e025-b-s1 5 1 $(decks 7000 7031)
block e025-a-s2 6 2 $(decks 7000 7063)
echo "E-025 run complete"
