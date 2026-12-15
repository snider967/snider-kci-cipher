#!/bin/sh
# Exhaustive bounded check of kci_stream_xor's keystream accounting (src/core/kci_stream.c); harness tests/formal/stream_enum.c.
# usage: sh tests/formal/run.sh        from the repository root; about 2 minutes on one core.
# Exit 0 = P1-P3 hold in every case of all four configurations; 1 = a property failed (FAIL lines name the case); 2 = setup.
set -u
CC=${CC:-gcc}
# The scaled (4-byte block) configurations are a faithful model only if kci_stream.c takes every size from the named constants.
bad=$(sed 's#/\*.*##; s#//.*##; /^ *\*/d' src/core/kci_stream.c | grep -o -E '\b[0-9]+\b' | grep -v -x -E '0|1|3|4|32' | sort -u | tr '\n' ' ')
[ -z "$bad" ] || { echo "run.sh: kci_stream.c has numeric literals ($bad): re-check the scaling in stream_enum.c"; exit 2; }
work=$(mktemp -d "${TMPDIR:-/tmp}/kci-formal.XXXXXX") || exit 2
trap 'rm -rf "$work"' EXIT
fail=0
for cfg in "SCALED x86-64:-DSCALED" "SCALED NEON:-DSCALED -DPATH_NEON" "REAL x86-64:" "REAL NEON:-DPATH_NEON"; do
    name=${cfg%%:*}; flags=${cfg#*:}
    $CC -O2 -std=c11 -Wall -Wextra -Werror $flags -I include -I src/core tests/formal/stream_enum.c -o "$work/e" || { echo "$name: build failed"; exit 2; }
    "$work/e" > "$work/out" 2>&1; rc=$?
    echo "$name: $(tail -1 "$work/out")"
    if [ $rc != 0 ]; then fail=1; grep '^FAIL' "$work/out" | sed 's/^/  /'; fi
done
[ $fail = 0 ] && echo "PASS: P1-P3 hold in every case in scope" || echo "FAILED: see the FAIL lines above"
exit $fail
