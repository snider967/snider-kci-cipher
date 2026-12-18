#!/usr/bin/env python3
"""Score E-025 (held-out evaluation of the frozen v06d table) exactly as pre-registered.

The rules are in docs/data/2026-12-16-x86_64/E-025-preregistration.md; this script was written and committed before the
held-out KCI results were read. They are E-023's rules (tools/analysis/e023_score.py, reused, not copied) applied to v06d's
blocks: keys 7000..7063 in config A (two searches, seeds 2 and 3, a deck's cost is the lower), 7000..7031 in config B (one search, seed 2) and
in config C (the stronger attack, 16 differentials per deck, seed 4), the
ChaCha20 reference is the median of five seeds, below means strictly less as printed, and decks below or within 1 bit get a
95 % interval and a Holm-corrected one-sided test. A block file that is incomplete or not the registered one stops the
script with exit status 2; a missing block leaves the predictions that need it NOT SCORED.

usage: python3 -I tools/analysis/e025_score.py [DIR]     (DIR defaults to docs/data/2026-12-16-x86_64)
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("e023_score", os.path.join(_here, "e023_score.py"))
e023 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e023)

DEFAULT_DIR = os.path.join("docs", "data", "2026-12-16-x86_64")
CONFIGS = {   # config -> (R, deck indices, deck-search seeds)
    "a": (6, range(7000, 7064), (2, 3)),   # seeds 2, 3: never used in tuning (seed 1 was)
    "b": (5, range(7000, 7032), (2,)),
    "c": (6, range(7000, 7032), (4,), 16),   # K 16: an attack configuration never used in tuning (K 8 was)
}
TUNING_WORST = 144.8    # v06d's worst tuning deck in stage 2 (docs/data/v06d-frozen.txt), for E25-3
V06C_WITHIN3 = 15       # v06c decks within 3 bits of the reference in E-023 config A (15 of 64), for E25-6


def score(d, out):
    a = e023.score_config(d, "a", out, CONFIGS, "e025", "v06d")
    b = e023.score_config(d, "b", out, CONFIGS, "e025", "v06d")
    c = e023.score_config(d, "c", out, CONFIGS, "e025", "v06d")
    if "within3" in a:
        out(f"a.within3_of_reference {a['within3']} of {a['n']}")
    if "rows" in a:   # each search on its own: the one-search result, and how much the second search adds
        for j, sd in enumerate(CONFIGS["a"][2]):
            per = [r[3][j] for r in a["rows"]]
            out(f"a.search_s{sd}_only below_reference {sum(x < a['ref'] for x in per)} of {a['n']} "
                f"cheapest {e023.fmt(min(per))}")
    return a, b, c


def verdicts(a, b, c):
    """[(id, PASS / FAIL / NOT SCORED, detail)] for E25-1..7."""
    def need(f, *keys):
        return all(k in f for k in keys)

    def missing(f):
        return ("NOT SCORED", f"missing {' '.join(f['missing'])}")
    v = []
    v.append(("E25-1", *(("PASS" if a["below"] == 0 else "FAIL", f"{a['below']} of {a['n']} below {a['ref']:.1f}")
                         if need(a, "below") else missing(a))))
    v.append(("E25-2", *(("PASS" if a["spread"] <= 2.0 + 1e-9 else "FAIL", f"spread {a['spread']:.1f} (<= 2.0)")
                         if need(a, "spread") else ("NOT SCORED", "ChaCha20 block missing"))))
    v.append(("E25-3", *(("PASS" if a["cheapest"] < TUNING_WORST else "FAIL",
                          f"cheapest {e023.fmt(a['cheapest'])}, tuning worst {TUNING_WORST}")
                         if need(a, "cheapest") else missing(a))))
    v.append(("E25-4", *(("PASS" if a["cheapest"] >= a["ref"] + 1 else "FAIL",
                          f"cheapest {e023.fmt(a['cheapest'])}, needs >= {a['ref'] + 1:.1f}")
                         if need(a, "cheapest") else missing(a))))
    v.append(("E25-5", *(("PASS" if b["below"] == 0 else "FAIL", f"{b['below']} of {b['n']} below {b['ref']:.1f}")
                         if need(b, "below") else missing(b))))
    v.append(("E25-6", *(("PASS" if a["within3"] < V06C_WITHIN3 else "FAIL",
                          f"{a['within3']} of {a['n']} within 3 bits, v06c had {V06C_WITHIN3} of 64")
                         if need(a, "within3") else missing(a))))
    v.append(("E25-7", *(("PASS" if c["below"] == 0 else "FAIL", f"{c['below']} of {c['n']} below {c['ref']:.1f}")
                         if need(c, "below") else missing(c))))
    return v


def main(argv):
    if len(argv) > 2:
        sys.exit(__doc__.strip().splitlines()[-1])
    d = argv[1] if len(argv) == 2 else DEFAULT_DIR
    try:
        a, b, c = score(d, print)
    except e023.BlockError as e:
        print(f"e025_score: {e}", file=sys.stderr)
        sys.exit(2)
    for pid, verdict, detail in verdicts(a, b, c):
        print(f"{pid} {verdict}: {detail}")


if __name__ == "__main__":
    main(sys.argv)
