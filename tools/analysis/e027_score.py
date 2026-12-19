#!/usr/bin/env python3
"""Score E-027 (the weak decks replayed with one half swapped) exactly as pre-registered.

The rules are in docs/data/2026-12-18-x86_64/E-027-preregistration.md; this script was written, tested on made-up blocks and
committed before any replay of either arm was run. In short:
- Blocks: e027-chacha-s1..s5 (ChaCha20, seeds 1..5) and one block per weak deck, e027-dDECK (seed 6, that deck's table), with
  the 17 instances e027_instances.py lists for it. A replay's cost is its `topk NAME min` value, one search. An unmeasurable
  replay is never below anything and ranks above every measured cost.
- The reference is the median of the five ChaCha20 costs.
- Primary test: theta = the share of pairs (one keep-backward replay, one keep-forward replay of the same deck) in which the
  keep-backward replay is cheaper, ties counting half, pooled over the 7 decks. p: two-sided, from PERMS relabellings of the
  16 replays within each deck with a fixed seed, p = (1 + relabellings at least as far from 0.5) / (1 + PERMS).
- Secondary: per arm, replays costing less than the reference + 1 bit and less than the reference; per deck, each arm's
  median and which is lower; per table, each arm's median beside the median single-search cost of the 64 held-out decks
  (search 1 of E-023 or E-025); each control beside the deck's recorded cost.
- E27-1 PASS if theta > 0.5 and p < 0.05. E27-2 PASS if in each arm fewer than half of the replays cost less than the
  reference + 1. E27-3 PASS if keep-backward has more such replays than keep-forward. E27-4 PASS if at least 6 of the 7
  controls are measurable and within 1.0 bit of the deck's recorded cost, as printed.

A block that is incomplete or not the registered one, a `picks` line that disagrees with its instance, or an instance list
that is not the generator's stops the script with exit status 2. While any block is missing nothing is scored.

usage: python3 -I tools/analysis/e027_score.py [DIR]     (DIR defaults to docs/data/2026-12-18-x86_64)
"""
import importlib.util
import os
import random
import statistics
import sys

_here = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(_here, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


e026 = _load("e026_picks")
inst = _load("e027_instances")
e025, e023 = e026.e025, e026.e023

DEFAULT_DIR = os.path.join("docs", "data", "2026-12-18-x86_64")
ROOT = os.path.dirname(os.path.dirname(_here))
SEEDX = 6
PERMS = 50000
PERM_SEED = 27027
RECORDED = {5060: 140.5, 5017: 140.6, 5014: 141.0, 7033: 140.3, 7054: 140.4, 7031: 140.6, 7002: 140.7}   # E-023, E-025
BASELINE = {   # table -> (folder, block, seed): search 1 of the held-out evaluation, one search per deck as here
    "v06c": (os.path.join(ROOT, "docs", "data", "2026-12-14-x86_64"), "e023-a-s1", 1, e023.CONFIGS["a"]),
    "v06d": (os.path.join(ROOT, "docs", "data", "2026-12-16-x86_64"), "e025-a-s2", 2, e025.CONFIGS["a"]),
}
KB, KF = "keep_backward", "keep_forward"


def name(picks):
    return f"kci_picks{picks}"


def load_blocks(d):
    """(reference facts or None, {deck: {arm: [costs]}} or None, [missing block names])."""
    listed = os.path.join(d, "e027-instances.txt")
    if not os.path.exists(listed):
        raise e023.BlockError(f"{listed}: missing")
    if open(listed, "rb").read() != ("\n".join(inst.lines()) + "\n").encode():   # byte for byte: the run script reads it too
        raise e023.BlockError(f"{listed}: not the list e027_instances.py generates")
    missing = []
    chacha = [e023.load(d, f"e027-chacha-s{s}", 6, s, ["chacha"], "v06d") for s in e023.CHACHA_SEEDS]
    missing += [f"e027-chacha-s{s}" for s, b in zip(e023.CHACHA_SEEDS, chacha) if b is None]
    by_deck = {}
    for table, deck, arm, picks in inst.instances():
        by_deck.setdefault((table, deck), []).append((arm, picks))
    costs = {}
    for (table, deck), rows in by_deck.items():
        b = e023.load(d, f"e027-d{deck}", 6, SEEDX, [name(p) for _, p in rows], table)
        if b is None:
            missing.append(f"e027-d{deck}")
            continue
        printed = e026.read_extra(b.path)[0]
        for _, p in rows:
            if printed.get(name(p)) != tuple(int(x) for x in p):
                raise e023.BlockError(f"{b.path}: picks line of {name(p)} missing or not {p}")
        costs[deck] = {a: [b.topk[name(p)][0] for arm, p in rows if arm == a] for a in inst.ARMS}
    ref = None
    if all(b is not None for b in chacha):
        cc = [b.topk["chacha"][0] for b in chacha]
        if e023.CENS in cc:
            raise e023.BlockError("a ChaCha20 reference run is unmeasurable")
        ref = dict(ref=statistics.median(cc), costs=cc)
    return ref, costs, missing


def u_stat(kb, kf):
    """Pairs with kb < kf, ties counting half."""
    return sum((a < b) + 0.5 * (a == b) for a in kb for b in kf)


def theta_test(costs, perms, seed):
    """(theta, p) for {deck: {arm: [costs]}}: pooled share of same-deck pairs with keep-backward cheaper; within-deck relabelling."""
    decks = sorted(costs)
    pairs = sum(len(costs[d][KB]) * len(costs[d][KF]) for d in decks)
    theta = sum(u_stat(costs[d][KB], costs[d][KF]) for d in decks) / pairs
    # U from midranks: U_kb<kf = n_kb * n_kf + n_kb (n_kb + 1) / 2 - (rank sum of kb), ranks ascending over the deck's replays
    strata = []
    for d in decks:
        both = costs[d][KB] + costs[d][KF]
        strata.append((e026.ranks(both), len(costs[d][KB]), len(costs[d][KF])))
    rng = random.Random(seed)
    far = abs(theta - 0.5) - 1e-12
    hit = 0
    for _ in range(perms):
        u = 0.0
        for r, nb, nf in strata:
            u += nb * nf + nb * (nb + 1) / 2 - sum(rng.sample(r, nb))
        hit += abs(u / pairs - 0.5) >= far
    return theta, (1 + hit) / (1 + perms)


def med(xs):
    m = statistics.median(xs)
    return "unmeasurable" if m == e023.CENS else f"{m:.1f}"


def baseline(table):
    """Median single-search cost of the table's 64 held-out decks, or None if that block is not there."""
    d, block, seed, cfg = BASELINE[table]
    b = e023.load(d, block, cfg[0], seed, [f"kci_deck{i}" for i in cfg[1]], table)
    return None if b is None else [b.topk[k][0] for k in b.topk]


def score(d, out, perms=PERMS):
    ref, costs, missing = load_blocks(d)
    if ref:
        out("chacha " + " ".join(f"s{s} {c:.1f}" for s, c in zip(e023.CHACHA_SEEDS, ref["costs"])))
        out(f"reference median {ref['ref']:.1f} min {min(ref['costs']):.1f} max {max(ref['costs']):.1f}")
    if missing:
        out(f"missing {' '.join(missing)}")
        return None
    r = ref["ref"]
    facts = {}
    table_of = {deck: table for table, deck, _ in inst.WEAK}
    for deck in sorted(costs):
        c = costs[deck]
        out(f"deck {deck} table {table_of[deck]} control {e023.fmt(c['control'][0])} recorded {RECORDED[deck]:.1f} "
            f"keep_backward {' '.join(e023.fmt(x) for x in c[KB])} keep_forward {' '.join(e023.fmt(x) for x in c[KF])}")
    for arm in (KB, KF):
        allc = [x for deck in costs for x in costs[deck][arm]]
        facts[arm, "n"] = len(allc)
        facts[arm, "near"] = sum(x < r + 1 for x in allc)
        facts[arm, "below"] = sum(x < r for x in allc)
        out(f"{arm}.replays {len(allc)} below_reference_plus_1 {facts[arm, 'near']} below_reference {facts[arm, 'below']} "
            f"median {med(allc)} min {e023.fmt(min(allc))}")
    lower = 0
    for deck in sorted(costs):
        mb, mf = statistics.median(costs[deck][KB]), statistics.median(costs[deck][KF])
        lower += mb < mf
        out(f"deck_medians {deck} keep_backward {med(costs[deck][KB])} keep_forward {med(costs[deck][KF])} "
            f"lower {'keep_backward' if mb < mf else 'keep_forward' if mf < mb else 'tie'}")
    out(f"decks_with_keep_backward_lower {lower} of {len(costs)}")
    for table in ("v06c", "v06d"):
        base = baseline(table)
        for arm in (KB, KF):
            allc = [x for deck in costs if table_of[deck] == table for x in costs[deck][arm]]
            out(f"{table}.{arm} median {med(allc)} held_out_single_search_median {'not available' if base is None else med(base)}")
    theta, p = theta_test(costs, perms, PERM_SEED)
    facts.update(theta=theta, p=p)
    out(f"theta {theta:.4f} p {p:.4f} pairs {sum(len(c[KB]) * len(c[KF]) for c in costs.values())} perms {perms} perm_seed {PERM_SEED}")
    within = 0
    for deck in sorted(costs):
        c = costs[deck]["control"][0]
        ok = c != e023.CENS and abs(c - RECORDED[deck]) <= 1.0 + 1e-9
        within += ok
        out(f"control {deck} cost {e023.fmt(c)} recorded {RECORDED[deck]:.1f} within_1_bit {'yes' if ok else 'no'}")
    facts.update(controls_within=within, decks=len(costs))
    return facts


def verdicts(f):
    """[(id, PASS / FAIL / NOT SCORED, detail)] for E27-1..4."""
    if f is None:
        return [(f"E27-{i}", "NOT SCORED", "a block is missing") for i in range(1, 5)]
    half = f[KB, "n"] / 2
    return [
        ("E27-1", "PASS" if f["theta"] > 0.5 and f["p"] < 0.05 else "FAIL", f"theta {f['theta']:.4f} p {f['p']:.4f} (> 0.5 and p < 0.05)"),
        ("E27-2", "PASS" if f[KB, "near"] < half and f[KF, "near"] < f[KF, "n"] / 2 else "FAIL",
         f"below reference + 1: keep_backward {f[KB, 'near']} of {f[KB, 'n']}, keep_forward {f[KF, 'near']} of {f[KF, 'n']} (each fewer than half)"),
        ("E27-3", "PASS" if f[KB, "near"] > f[KF, "near"] else "FAIL",
         f"below reference + 1: keep_backward {f[KB, 'near']}, keep_forward {f[KF, 'near']} (more in keep_backward)"),
        ("E27-4", "PASS" if f["controls_within"] >= 6 else "FAIL", f"{f['controls_within']} of {f['decks']} controls within 1 bit (>= 6)"),
    ]


def main(argv):
    if len(argv) > 2:
        sys.exit(__doc__.strip().splitlines()[-1])
    d = argv[1] if len(argv) == 2 else DEFAULT_DIR
    try:
        facts = score(d, print)
    except e023.BlockError as e:
        print(f"e027_score: {e}", file=sys.stderr)
        sys.exit(2)
    for pid, verdict, detail in verdicts(facts):
        print(f"{pid} {verdict}: {detail}")


if __name__ == "__main__":
    main(sys.argv)
