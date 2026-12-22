#!/bin/sh
# E-029: loop 1 variants of the v0.6 table (v06d) against the 3-round bias bar
# (pre-registration: docs/data/2026-12-21-x86_64/E-029-preregistration.md). Run from the repository root:
# sh tools/analysis/run_e029.sh.
# Order, as registered: every variant of e029-variants.txt at N = 2^14 (about 1.5 min each on 8 threads, the baseline
# v06d first); then the N = 2^18 runs the scorer says are owed (about 21 min each); then, for each variant the list
# marks `trails` that meets the bias bar at both sample counts, the trail bars on the 169 starts that play loop 1,
# linear (about 5 min) then differential (about 50 min); then the score.
# A finished file ends with "# done ..." and is kept, so starting the script again after an interruption skips it; a
# file cut off mid-way is run again from its start (every figure is deterministic, so this cannot change a result), and
# the restart is noted in $OUT/e029-restarts.txt.
# The scorer checks each file as soon as it is finished. A file that fails a tool check stops the run with exit status
# 2 before anything else is measured; nothing is deleted or rerun, and what follows is recorded in an amendment.
set -eu
OUT=docs/data/2026-12-21-x86_64
BIN=./build/kci_rotsearch
PY=.venv/bin/python
TRAILS=tools/analysis/kci_trails.py
LIST=$OUT/e029-variants.txt
REG=$OUT/E-029-preregistration.md
score() { python3 -I tools/analysis/e029_score.py "$@"; }

# the registration, the list, the tools and the tests are committed as they stand, and the commit is on the remote
for f in "$REG" "$LIST" tools/analysis/run_e029.sh tools/analysis/e029_score.py tests/analysis/test_e029_score.py; do
    git ls-files --error-unmatch "$f" > /dev/null 2>&1 || { echo "run_e029: $f is not committed"; exit 1; }
done
[ -z "$(git status --porcelain --untracked-files=all -- tools tests src include Makefile "$REG" "$LIST")" ] ||
    { echo "run_e029: uncommitted or untracked files under tools/, tests/, src/ or include/, a changed Makefile, registration or list: commit them first"; exit 1; }
[ -n "$(git branch -r --contains HEAD)" ] || { echo "run_e029: this commit is on no remote branch: push the registration first"; exit 1; }
[ -x "$PY" ] || { echo "run_e029: no $PY (pysat + cadical195 needed for the trail bars)"; exit 1; }
make -s "$BIN"   # rebuilt if its sources changed (tools/analysis, src/, include/), all of them checked clean above
# the frozen tables, the verify-table mode, the --table option of kci_trails.py and the scorer (the opt-in slow tests stay off)
env -u KCI_SLOW_TESTS python3 -I -m unittest discover -s tests/analysis -k IsFrozen -k VerifyTable -k TrailsTable -k test_e029_score

header() {   # header NAME COMMAND-TEXT
    echo "# E-029 $1: $2"
    echo "# started $(date -u +%Y-%m-%dT%H:%MZ), $(uname -m), $(nproc) threads, $(gcc --version | head -1), commit $(git rev-parse --short HEAD)"
}
finished() { [ -f "$1" ] && tail -1 "$1" | grep -q '^# done'; }
restarted() {   # restarted FILE: a file cut off mid-way is about to be run again from its start; keep a trace of it
    [ -f "$1" ] || return 0
    echo "$(date -u +%Y-%m-%dT%H:%MZ) restart $(basename "$1"): the cut-off file had $(wc -l < "$1") lines; $(grep -m1 '^# started' "$1" || echo 'no started line')" >> "$OUT/e029-restarts.txt"
    echo "$(basename "$1"): cut off mid-way, run again from its start (noted in e029-restarts.txt)"
}
done_line() {   # done_line FILE NAME: close the file, then the tool checks on everything finished so far
    echo "# done $(date -u +%Y-%m-%dT%H:%MZ)" >> "$1"
    echo "$2: finished"
    score check "$OUT"
}

VARIANTS=$(score list "$OUT")            # also checks the list and every file already there
rot_of() { echo "$VARIANTS" | awk -v l="$1" '$1 "" == l "" {print $2}'; }

bias() {   # bias LABEL LOG2_SAMPLES
    f="$OUT/e029-$1-$2.txt"
    if finished "$f"; then echo "$1 2^$2: done already"; return; fi
    table=$(score table "$(rot_of "$1")")
    restarted "$f"
    header "$1" "kci_rotsearch verify-table $table $2" > "$f"
    "$BIN" verify-table "$table" "$2" >> "$f"
    done_line "$f" "$1 2^$2"
}

trail() {   # trail LABEL KIND MAX
    f="$OUT/e029-$1-trails-$2.txt"
    if finished "$f"; then echo "$1 trails $2: done already"; return; fi
    table=$(score table "$(rot_of "$1")")
    restarted "$f"
    header "$1 trails" "kci_trails.py table 3 <169 starts that play loop 1> --table $table --kind $2 --max $3 --jobs 8 (3 rounds, input full)" > "$f"
    # shellcheck disable=SC2046
    "$PY" -I "$TRAILS" table 3 $(score starts) --table "$table" --kind "$2" --max "$3" --jobs 8 >> "$f"
    done_line "$f" "$1 trails $2"
}

for label in $(echo "$VARIANTS" | awk '{print $1}'); do bias "$label" 14; done
OWED=$(score need18 "$OUT")
for label in $OWED; do bias "$label" 18; done
DUE=$(score trailsdue "$OUT")
for label in $DUE; do trail "$label" lin 6; trail "$label" diff 12; done
rc=0
score "$OUT" > "$OUT/e029-score.txt" || rc=$?
cat "$OUT/e029-score.txt"
[ "$rc" -eq 0 ] || { echo "run_e029: the score is not complete (exit status $rc)"; exit "$rc"; }
echo "E-029 run complete"
