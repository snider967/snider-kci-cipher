#!/bin/sh
# E-028: the 3-round bias bar and the 3-round trail bars on the v0.6 table, v06d
# (pre-registration: docs/data/2026-12-19-x86_64/E-028-preregistration.md).
# Run from the repository root: sh tools/analysis/run_e028.sh. About 4 h on 8 threads, in the registered order:
# A (bias bar, N = 2^14, about 1.5 min), B' (linear trails, about 15 min), B (differential trails, about 3 h),
# A' (bias at N = 2^18 for v06d and v0.5, about 25 min each). A finished file ends with "# done ..." and is kept, so a
# rerun after an interruption skips it; a file cut off mid-way is rerun from its start.
set -eu
OUT=docs/data/2026-12-19-x86_64
BIN=./build/kci_rotsearch
PY=.venv/bin/python
TRAILS=tools/analysis/kci_trails.py
git diff --quiet HEAD -- tools tests || { echo "run_e028: uncommitted changes under tools/ or tests/: commit them first"; exit 1; }
make -s "$BIN"   # rebuilt if its sources changed, so the binary is built from the checked source
python3 -I -m unittest discover -s tests/analysis -k IsFrozen   # the binary's kci_loop_rot and kci_trails.py carry the frozen v06d
[ -x "$PY" ] || { echo "run_e028: no $PY (pysat + cadical195 needed for arm B)"; exit 1; }

# all 512 deck starts, a,b,c in lexicographic order; a bare pick list names the current table in kci_trails.py
STARTS=$(for a in 0 1 2 3 4 5 6 7; do for b in 0 1 2 3 4 5 6 7; do for c in 0 1 2 3 4 5 6 7; do printf '%s,%s,%s ' "$a" "$b" "$c"; done; done; done)

header() {   # header NAME COMMAND-TEXT
    echo "# E-028 $1: $2"
    echo "# started $(date -u +%Y-%m-%dT%H:%MZ), $(uname -m), $(nproc) threads, $(gcc --version | head -1), commit $(git rev-parse --short HEAD)"
}
finished() { [ -f "$1" ] && tail -1 "$1" | grep -q '^# done'; }
done_line() { echo "# done $(date -u +%Y-%m-%dT%H:%MZ)" >> "$1"; echo "$2: finished"; }

# A: the bias bar at N = 2^14, then the v0.5 table under the same binary as a tool check
f=$OUT/e028-a-verify14.txt
if finished "$f"; then echo "A: done already"; else
    header A "kci_rotsearch verify-v06d 14; then verify 14 (v0.5, tool check: expected worst start (5,0,5) = 0.2009)" > "$f"
    "$BIN" verify-v06d 14 >> "$f"
    echo "" >> "$f"; echo "## tool check: verify 14 (v0.5 table, same binary)" >> "$f"
    "$BIN" verify 14 >> "$f"
    done_line "$f" A
fi

# B': linear trails, all 512 starts
f=$OUT/e028-b2-trails-3r-v06d-all512-lin.txt
if finished "$f"; then echo "B': done already"; else
    header "B'" "kci_trails.py table 3 <512 starts> --kind lin --max 6 --jobs 8 (v06d, 3 rounds, input full)" > "$f"
    # shellcheck disable=SC2086
    "$PY" -I "$TRAILS" table 3 $STARTS --kind lin --max 6 --jobs 8 >> "$f"
    done_line "$f" "B'"
fi

# B: differential trails, all 512 starts
f=$OUT/e028-b-trails-3r-v06d-all512-diff.txt
if finished "$f"; then echo "B: done already"; else
    header B "kci_trails.py table 3 <512 starts> --kind diff --max 12 --jobs 8 (v06d, 3 rounds, input full)" > "$f"
    # shellcheck disable=SC2086
    "$PY" -I "$TRAILS" table 3 $STARTS --kind diff --max 12 --jobs 8 >> "$f"
    done_line "$f" B
fi

# A': the bias bar at N = 2^18, v06d then v0.5
f=$OUT/e028-a2-verify18-v06d.txt
if finished "$f"; then echo "A' v06d: done already"; else
    header "A' v06d" "kci_rotsearch verify-v06d 18" > "$f"; "$BIN" verify-v06d 18 >> "$f"; done_line "$f" "A' v06d"
fi
f=$OUT/e028-a2-verify18-v05.txt
if finished "$f"; then echo "A' v05: done already"; else
    header "A' v05" "kci_rotsearch verify 18" > "$f"; "$BIN" verify 18 >> "$f"; done_line "$f" "A' v05"
fi
echo "E-028 run complete"
