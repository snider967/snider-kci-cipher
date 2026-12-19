#!/usr/bin/env python3
"""E-026: what the held-out decks below ChaCha20 have in common, exactly as pre-registered.

The rules are in docs/data/2026-12-18-x86_64/E-026-preregistration.md; this script was written, tested on made-up blocks and
committed before any `deck ... picks` line of keys 5000..5063 or 7000..7063 was read. It runs nothing new: it reads the
config A blocks of E-023 (table v06c) and E-025 (table v06d) through e023_score's block checks. In short:
- Weak set: the 7 decks the registered scorers put below the reference (5060, 5017, 5014; 7033, 7054, 7031, 7002). The
  script stops if the blocks do not give exactly these. Near set: every deck costing less than the reference + 1 bit.
- T1 (the registered test): the largest number of weak decks sharing one loop at one position (rounds 1..6).
  T2: the same for a pair of loops at adjacent positions. T3: repeated picks, 6 minus the number of different loops, summed.
  T4: the count of the commonest loop among all picks of the set. Each gets p = P(statistic >= observed) for sets of decks
  with uniform, independent picks, from TRIALS simulated sets with a fixed seed. T5: T1..T4 on the near set and on the weak
  set without deck 5014.
- T6: Kruskal-Wallis H of deck cost across the 8 loops, per position and per table; p by PERMS random relabellings with a
  fixed seed (the groups hold about 8 decks each, too few to lean on the chi-square approximation); Holm over the 12 tests.
- D1: each weak deck's chosen differential (the candidate of the search that gave its cost): forward bias eps_d, neutral-bit
  count, and backward bias confirm_eps / eps_d, beside the ChaCha20 reference candidate's (the median seed's).
- E26-1 PASS if T1 on the weak set is at most 4. E26-2 PASS if at most 2 weak decks pick loop 5 in round 5. E26-3 PASS if at
  least 6 of 7 weak decks have |eps_d| no larger than the reference candidate's (as printed) and more neutral bits.
  E26-4 PASS if some backward position (round 4, 5 or 6) has a Holm-adjusted p below 0.05 in either table.

A block that is incomplete or not the registered one, picks that differ between a deck's two searches, or a weak set other
than the registered one stop the script with exit status 2.

usage: python3 -I tools/analysis/e026_picks.py [--trials N] [--perms N] [--v06c DIR] [--v06d DIR]
"""
import collections
import importlib.util
import os
import random
import statistics
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("e025_score", os.path.join(_here, "e025_score.py"))
e025 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e025)
e023 = e025.e023          # one copy of the module, so BlockError is one class
pnb_ci = e023.pnb_ci

ROUNDS = 6
LOOPS = 8
BACKWARD = (3, 4, 5)      # positions (0-based) of rounds 4, 5, 6: the inverted rounds of the 6-round attack
TRIALS = 200000
PERMS = 50000
NULL_SEED = 26026
PERM_SEED = 26126
EXPERIMENTS = (   # table, block prefix, default folder, config A, registered weak decks, registered near-set size
    ("v06c", "e023", os.path.join("docs", "data", "2026-12-14-x86_64"), e023.CONFIGS["a"], (5060, 5017, 5014), 9),
    ("v06d", "e025", os.path.join("docs", "data", "2026-12-16-x86_64"), e025.CONFIGS["a"], (7033, 7054, 7031, 7002), 7),
)
DOUBTFUL = "kci_deck5014"  # its interval covers the reference (E-023)


def read_extra(path):
    """The lines e023_score does not parse: {deck: picks}, {candidate: eps_d}, {candidate: (pnbs, confirm_eps)}."""
    picks, fwd, best = {}, {}, {}
    for line in open(path, encoding="utf-8"):
        f = line.split()
        if len(f) >= 3 and f[0] == "deck" and f[2] == "picks":
            p = tuple(int(x) for x in f[3:])
            if len(p) != ROUNDS or any(not 0 <= x < LOOPS for x in p):
                raise e023.BlockError(f"{path}: bad picks line for {f[1]}")
            if f[1] in picks:
                raise e023.BlockError(f"{path}: picks of {f[1]} given twice")
            picks[f[1]] = p
        elif len(f) >= 4 and f[0] == "sweep" and "eps_d" in f:
            fwd[f[1]] = float(f[f.index("eps_d") + 1])
        elif len(f) >= 5 and f[0] == "sweep" and f[2] == "best" and f[3] == "pnbs" and "confirm_eps" in f:
            best[f[1]] = (int(f[4]), float(f[f.index("confirm_eps") + 1]))
    return picks, fwd, best


def candidate(extra, name, cand):
    """(eps_d, pnbs, confirm_eps) of one candidate; None where the block does not give it."""
    key = f"{name}_c{cand}"
    pn, ce = extra[2].get(key, (None, None))
    return extra[1].get(key), pn, ce


def load_experiment(table, prefix, d, cfg, weak, near_n):
    R, idx, seeds = cfg[:3]
    names = [f"kci_deck{i}" for i in idx]
    chacha = [e023.load(d, f"{prefix}-a-chacha-s{s}", R, s, ["chacha"], table) for s in e023.CHACHA_SEEDS]
    search = [e023.load(d, f"{prefix}-a-s{s}", R, s, names, table) for s in seeds]
    if any(b is None for b in chacha + search):
        raise e023.BlockError(f"{d}: a config A block of {prefix} is missing")
    cc = [b.topk["chacha"][0] for b in chacha]
    ref = statistics.median(cc)
    med = sorted(range(len(cc)), key=lambda i: (cc[i], i))[len(cc) // 2]
    extras = [read_extra(b.path) for b in search]
    decks = {}
    for k in names:
        ps = [x[0].get(k) for x in extras]
        if None in ps:
            raise e023.BlockError(f"{d}: no picks line for {k}")
        if len(set(ps)) != 1:
            raise e023.BlockError(f"{d}: picks of {k} differ between the searches")
        per = [b.topk[k][0] for b in search]
        j = min(range(len(per)), key=lambda i: (per[i], i))
        cand = search[j].topk[k][1]
        decks[k] = dict(picks=ps[0], cost=per[j], search=j + 1, cand=cand,
                        d1=candidate(extras[j], k, cand) if cand is not None else (None, None, None))
    below = sorted(k for k in names if decks[k]["cost"] < ref)
    if below != sorted(f"kci_deck{i}" for i in weak):
        raise e023.BlockError(f"{d}: decks below the reference are {below}, registered {sorted(weak)}")
    near = [k for k in names if decks[k]["cost"] < ref + 1]
    if len(near) != near_n:
        raise e023.BlockError(f"{d}: {len(near)} decks below or within 1 bit, registered {near_n}")
    ref_cand = chacha[med].topk["chacha"][1]
    return dict(table=table, ref=ref, decks=decks, weak=[f"kci_deck{i}" for i in weak], near=near, names=names,
                ref_seed=e023.CHACHA_SEEDS[med], ref_cand=ref_cand,
                ref_d1=candidate(read_extra(chacha[med].path), "chacha", ref_cand))


def t1(ds):
    """(largest count, [(position, loop)]) over the 48 single-pick cells."""
    c = collections.Counter((p, d[p]) for d in ds for p in range(ROUNDS))
    m = max(c.values())
    return m, sorted(k for k, v in c.items() if v == m)


def t2(ds):
    """(largest count, [(position, loop, next loop)]) over the adjacent-pair cells."""
    c = collections.Counter((p, d[p], d[p + 1]) for d in ds for p in range(ROUNDS - 1))
    m = max(c.values())
    return m, sorted(k for k, v in c.items() if v == m)


def t3(ds):
    """(total repeated picks, per-deck list)."""
    per = [ROUNDS - len(set(d)) for d in ds]
    return sum(per), per


def t4(ds):
    """(count of the commonest loop, [loops])."""
    c = collections.Counter(x for d in ds for x in d)
    m = max(c.values())
    return m, sorted(k for k, v in c.items() if v == m)


STATS = (("T1", t1), ("T2", t2), ("T3", t3), ("T4", t4))


def null(n, trials, seed):
    """{statistic: Counter of values} over `trials` sets of n decks with uniform, independent picks."""
    rng = random.Random(seed + n)
    h = {name: collections.Counter() for name, _ in STATS}
    for _ in range(trials):
        ds = [tuple(rng.randrange(LOOPS) for _ in range(ROUNDS)) for _ in range(n)]
        for name, f in STATS:
            h[name][f(ds)[0]] += 1
    return h


def tail(counter, k):
    """P(value >= k) under a null Counter."""
    return sum(v for x, v in counter.items() if x >= k) / sum(counter.values())


def critical(counter, level=0.05):
    """The smallest value whose tail probability is below `level`, with that probability; None if there is none."""
    best = None
    for k in sorted(counter, reverse=True):
        p = tail(counter, k)
        if p >= level:
            break
        best = (k, p)
    return best


def ranks(xs):
    """Average ranks, ties shared; an unmeasurable cost (inf) ranks above every measured one."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def kw_h(r, labels):
    """Kruskal-Wallis H from ranks, without the tie correction (a constant factor, the same in every relabelling)."""
    n = len(r)
    s, c = collections.defaultdict(float), collections.Counter(labels)
    for x, g in zip(r, labels):
        s[g] += x
    return 12 / (n * (n + 1)) * sum(s[g] ** 2 / c[g] for g in c) - 3 * (n + 1)


def kw_perm(costs, labels, perms, rng):
    """(H, p): p = (1 + relabellings with H* >= H) / (1 + perms)."""
    r = ranks(costs)
    h = kw_h(r, labels)
    lab = list(labels)
    hit = 0
    for _ in range(perms):
        rng.shuffle(lab)
        hit += kw_h(r, lab) >= h - 1e-12
    return h, (1 + hit) / (1 + perms)


def cells(name, where):
    if name == "T1":
        return ", ".join(f"round {p + 1} loop {l}" for p, l in where)
    if name == "T2":
        return ", ".join(f"rounds {p + 1}-{p + 2} loops {a} {b}" for p, a, b in where)
    if name == "T3":
        return "per deck " + " ".join(str(x) for x in where)
    return ", ".join(f"loop {l}" for l in where)


def num(x, spec):
    return "none" if x is None else format(x, spec)


def analyse(exps, trials, perms, out):
    """Print every registered line; returns the facts the predictions use."""
    for e in exps:
        out(f"{e['table']}.reference {e['ref']:.1f} decks {len(e['names'])} below {len(e['weak'])} near {len(e['near'])}")
        rd, rp, rc = e["ref_d1"]
        out(f"{e['table']}.ref_candidate seed {e['ref_seed']} cand {e['ref_cand']} eps_d {num(rd, '.5f')} pnbs {num(rp, 'd')} "
            f"confirm_eps {num(rc, '.6f')} backward {num(rc / rd if rd and rc is not None else None, '.5f')}")

    weak = [(e, k) for e in exps for k in e["weak"]]
    near = [(e, k) for e in exps for k in e["near"]]
    backward_side = 0
    for e, k in near:
        d = e["decks"][k]
        tag = "weak" if k in e["weak"] else "near"
        line = f"{tag} {k} table {e['table']} cost {d['cost']:.1f} picks {' '.join(str(x) for x in d['picks'])}"
        if tag == "weak":
            ed, pn, ce = d["d1"]
            rd, rp, _ = e["ref_d1"]
            fwd_le = None not in (ed, rd) and round(abs(ed), 5) <= round(abs(rd), 5)
            pnb_gt = None not in (pn, rp) and pn > rp
            backward_side += fwd_le and pnb_gt
            line += (f" search {d['search']} cand {d['cand']} eps_d {num(ed, '.5f')} pnbs {num(pn, 'd')} "
                     f"confirm_eps {num(ce, '.6f')} backward {num(ce / ed if ed and ce is not None else None, '.5f')} "
                     f"fwd_le_ref {'yes' if fwd_le else 'no'} pnbs_gt_ref {'yes' if pnb_gt else 'no'}")
        out(line)

    sets = (("weak", [e["decks"][k]["picks"] for e, k in weak]),
            ("weak_without_5014", [e["decks"][k]["picks"] for e, k in weak if k != DOUBTFUL]),
            ("near", [e["decks"][k]["picks"] for e, k in near]))
    nulls, facts = {}, {}
    for label, ds in sets:
        n = len(ds)
        if n not in nulls:
            nulls[n] = null(n, trials, NULL_SEED)
            for name, _ in STATS:
                c = critical(nulls[n][name])
                out(f"chance n {n} {name} " + ("no value with p < 0.05" if c is None else f"critical {c[0]} p {c[1]:.4f}"))
        out(f"{label}.n {n}")
        for name, f in STATS:
            v, where = f(ds)
            out(f"{label}.{name} {v} p {tail(nulls[n][name], v):.4f} ({cells(name, where)})")
            facts[label, name] = v
    facts["loop5_round5"] = sum(e["decks"][k]["picks"][4] == 5 for e, k in weak)
    facts["backward_side"] = backward_side
    facts["weak_n"] = len(weak)
    out(f"weak.loop5_round5 {facts['loop5_round5']} of {len(weak)}")
    out(f"weak.backward_side {backward_side} of {len(weak)}")

    rng = random.Random(PERM_SEED)
    tests = []
    for e in exps:
        costs = [e["decks"][k]["cost"] for k in e["names"]]
        for p in range(ROUNDS):
            labels = [e["decks"][k]["picks"][p] for k in e["names"]]
            h, pv = kw_perm(costs, labels, perms, rng)
            tests.append((e["table"], p, h, pv, len(set(labels))))
    adj = pnb_ci.holm([t[3] for t in tests])
    facts["t6"] = []
    for (table, p, h, pv, g), q in zip(tests, adj):
        out(f"T6 {table} round {p + 1} H {h:.2f} p {pv:.4f} holm {q:.4f} loops_present {g}")
        if q < 0.05:
            facts["t6"].append((table, p))
    return facts


def verdicts(f):
    """[(id, PASS / FAIL, detail)] for E26-1..4."""
    sig = ", ".join(f"{t} round {p + 1}" for t, p in f["t6"]) or "none"
    return [
        ("E26-1", "PASS" if f["weak", "T1"] <= 4 else "FAIL", f"largest shared single pick {f['weak', 'T1']} of {f['weak_n']} (<= 4)"),
        ("E26-2", "PASS" if f["loop5_round5"] <= 2 else "FAIL", f"loop 5 in round 5 for {f['loop5_round5']} of {f['weak_n']} (<= 2)"),
        ("E26-3", "PASS" if f["backward_side"] >= 6 else "FAIL",
         f"{f['backward_side']} of {f['weak_n']} with forward bias <= reference and more neutral bits (>= 6)"),
        ("E26-4", "PASS" if any(p in BACKWARD for _, p in f["t6"]) else "FAIL", f"positions significant after Holm: {sig}"),
    ]


def main(argv):
    opt = {"--trials": TRIALS, "--perms": PERMS, "--v06c": EXPERIMENTS[0][2], "--v06d": EXPERIMENTS[1][2]}
    args = argv[1:]
    if len(args) % 2 or any(a not in opt for a in args[::2]):
        sys.exit(__doc__.strip().splitlines()[-1])
    for a, v in zip(args[::2], args[1::2]):
        opt[a] = int(v) if a in ("--trials", "--perms") else v
    try:
        exps = [load_experiment(t, pre, opt["--" + t], cfg, weak, near_n) for t, pre, _, cfg, weak, near_n in EXPERIMENTS]
    except e023.BlockError as e:
        print(f"e026_picks: {e}", file=sys.stderr)
        sys.exit(2)
    print(f"e026.params trials {opt['--trials']} null_seed {NULL_SEED} perms {opt['--perms']} perm_seed {PERM_SEED}")
    facts = analyse(exps, opt["--trials"], opt["--perms"], print)
    for pid, verdict, detail in verdicts(facts):
        print(f"{pid} {verdict}: {detail}")


if __name__ == "__main__":
    main(sys.argv)
