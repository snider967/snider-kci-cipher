#!/bin/sh
# E-023: held-out evaluation of the frozen v06c table (pre-registration: docs/data/2026-12-14-x86_64/E-023-preregistration.md).
# Run from the repository root: sh tools/analysis/run_e023.sh. About 8.5 h on 8 threads. Blocks run in the registered order;
# a finished block's file is kept, so a rerun after an interruption skips it. A block cut off mid-way is rerun from its start.
set -eu
OUT=docs/data/2026-12-14-x86_64
BIN=./build/kci_compare
make -s "$BIN"
python3 -I -m unittest discover -s tests/analysis -k V06cIsFrozen   # the table in the binary is the frozen one
decks() { i=$1; while [ "$i" -le "$2" ]; do printf '%s ' "$i"; i=$((i + 1)); done; }

block() {   # block NAME R SEEDX LIST...
    name=$1 R=$2 sx=$3; shift 3
    f="$OUT/$name.txt"
    if [ -f "$f" ] && grep -q '^# done' "$f"; then echo "$name: done already"; return; fi
    {
        echo "# E-023 $name: kci_compare --table v06c --seedx $sx pnbtopk $R 3 24 12 8 ($# instances)"
        echo "# started $(date -u +%Y-%m-%dT%H:%MZ), $(uname -m), $(nproc) threads, $(gcc --version | head -1), commit $(git rev-parse --short HEAD)"
    } > "$f"
    "$BIN" --table v06c --seedx "$sx" pnbtopk "$R" 3 24 12 8 "$@" >> "$f"
    echo "# done $(date -u +%Y-%m-%dT%H:%MZ)" >> "$f"
    echo "$name: $(grep -c '^topk' "$f") instances"
}

for s in 1 2 3 4 5; do block "e023-a-chacha-s$s" 6 "$s" chacha; done
block e023-a-s1 6 1 $(decks 5000 5063)
for s in 1 2 3 4 5; do block "e023-b-chacha-s$s" 5 "$s" chacha; done
block e023-b-s1 5 1 $(decks 5000 5031)
block e023-a-s2 6 2 $(decks 5000 5063)
echo "E-023 run complete"
