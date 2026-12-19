#!/bin/sh
# E-027: the 7 weak decks replayed with one half swapped (pre-registration: docs/data/2026-12-18-x86_64/E-027-preregistration.md).
# Run from the repository root: sh tools/analysis/run_e027.sh. About 7 h on 8 threads. The ChaCha20 reference runs first, then
# one block per weak deck in the order of e027-instances.txt; a finished block's file is kept, so a rerun after an
# interruption skips it. A block cut off mid-way is rerun from its start.
set -eu
OUT=docs/data/2026-12-18-x86_64
BIN=./build/kci_compare
LIST=$OUT/e027-instances.txt
git diff --quiet HEAD -- tools tests "$LIST" || { echo "run_e027: uncommitted changes under tools/, tests/ or the instance list: commit them first"; exit 1; }
make -s "$BIN"   # rebuilt if its sources changed, so the binary is built from the checked source
python3 -I -m unittest discover -s tests/analysis -k IsFrozen -k ExplicitPicks -k Instances   # frozen tables, explicit picks, the list

block() {   # block NAME TABLE SEEDX INSTANCE...
    name=$1 table=$2 sx=$3; shift 3
    f="$OUT/$name.txt"
    if [ -f "$f" ] && grep -q '^# done' "$f"; then echo "$name: done already"; return; fi
    {
        echo "# E-027 $name: kci_compare --table $table --seedx $sx pnbtopk 6 3 24 12 8 ($# instances)"
        echo "# started $(date -u +%Y-%m-%dT%H:%MZ), $(uname -m), $(nproc) threads, $(gcc --version | head -1), commit $(git rev-parse --short HEAD)"
    } > "$f"
    "$BIN" --table "$table" --seedx "$sx" pnbtopk 6 3 24 12 8 "$@" >> "$f"
    echo "# done $(date -u +%Y-%m-%dT%H:%MZ)" >> "$f"
    echo "$name: $(grep -c '^topk' "$f") instances"
}

for s in 1 2 3 4 5; do block "e027-chacha-s$s" v06d "$s" chacha; done
for deck in $(awk '{print $2}' "$LIST" | uniq); do
    table=$(awk -v d="$deck" '$2 == d {print $1; exit}' "$LIST")
    block "e027-d$deck" "$table" 6 $(awk -v d="$deck" '$2 == d {print "p" $4}' "$LIST")
done
echo "E-027 run complete"
