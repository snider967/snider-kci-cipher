#!/usr/bin/env python3
"""Score E-023 (held-out evaluation of the frozen v06c table) exactly as pre-registered.

The rules are in docs/data/2026-12-14-x86_64/E-023-preregistration.md; this script was written and committed before the
held-out KCI results were read. In short:
- A deck's cost in one search is its `topk NAME min` value. In config A it is the lower of its two searches. A deck with no
  measurable cost in any search is unmeasurable: never below the reference, ranked above every measured cost, and counted
  separately.
- The ChaCha20 reference is the median of the five seeded `topk chacha min` values; the minimum and maximum are reported too.
- Below the reference means a printed cost strictly less than the reference (both as printed, to 0.1 bit).
- For each deck below or within 1 bit of the reference: a 95 % interval from the chosen candidate's confirmation bias and a
  one-sided z-test of "deck cost < reference" (pnb_ci.py, the E-022 method), Holm-corrected over the decks tested. The
  reference's SE is that of the median seed's chosen candidate.

A block file is used only if it is complete (`# done`) and its parameters, seed and instance list are the registered ones;
otherwise the script stops with exit status 2. A missing block leaves the predictions that need it NOT SCORED.

usage: python3 -I tools/analysis/e023_score.py [DIR]     (DIR defaults to docs/data/2026-12-14-x86_64)
"""
import importlib.util
import math
import os
import statistics
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("pnb_ci", os.path.join(_here, "pnb_ci.py"))
pnb_ci = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pnb_ci)

DEFAULT_DIR = os.path.join("docs", "data", "2026-12-14-x86_64")
CONFIGS = {   # config -> (R, deck indices, deck-search seeds)
    "a": (6, range(5000, 5064), (1, 2)),
    "b": (5, range(5000, 5032), (1,)),
}
CHACHA_SEEDS = (1, 2, 3, 4, 5)
CENS = math.inf   # an unmeasurable cost


class BlockError(Exception):
    pass


class Block:
    """One block file: topk results {instance: (cost or CENS, cand or None)}, sweeps from pnb_ci.parse, and logn."""

    def __init__(self, path, R, seedx, instances, table="v06c", k=8):
        self.path = path
        lines = open(path, encoding="utf-8").read().splitlines()
        if not any(l.startswith("# done") for l in lines):
            raise BlockError(f"{path}: incomplete (no '# done' line)")
        params = [l.split() for l in lines if l.startswith("pnbtopk.params")]
        if len(params) != 1:
            raise BlockError(f"{path}: expected one pnbtopk.params line")
        p = params[0]
        got = {k: p[p.index(k) + 1] for k in ("R", "r", "logn", "k")}
        want = {"R": str(R), "r": "3", "logn": "24", "k": str(k)}
        if got != want:
            raise BlockError(f"{path}: parameters {got}, registered {want}")
        if f"pnbtopk.table {table}" not in lines:
            raise BlockError(f"{path}: table is not {table}")
        sx = [l.split()[1] for l in lines if l.startswith("pnbtopk.seedx")]
        if sx != [str(seedx)]:
            raise BlockError(f"{path}: seedx {sx}, registered {seedx}")
        self.topk = {}
        for l in lines:
            f = l.split()
            if len(f) >= 4 and f[0] == "topk" and f[2] == "min":
                if f[1] in self.topk:
                    raise BlockError(f"{path}: {f[1]} reported twice")
                self.topk[f[1]] = (CENS, None) if f[3] == "unmeasurable" else (float(f[3]), int(f[f.index("cand") + 1]))
        if sorted(self.topk) != sorted(instances):
            extra, missing = set(self.topk) - set(instances), set(instances) - set(self.topk)
            raise BlockError(f"{path}: instances differ from the registered list (extra {sorted(extra)[:5]}, "
                             f"missing {sorted(missing)[:5]})")
        self.sweeps, self.logn = pnb_ci.parse(path)

    def sweep(self, name):
        """The chosen candidate's confirmation sweep (pnb_ci.Sweep), or None."""
        c = self.topk[name][1]
        return None if c is None else self.sweeps.get(f"{name}_c{c}")


def load(d, name, R, seedx, instances, table="v06c", k=8):
    path = os.path.join(d, name + ".txt")
    return Block(path, R, seedx, instances, table, k) if os.path.exists(path) else None


def fmt(c):
    return "unmeasurable" if c == CENS else f"{c:.1f}"


def score_config(d, cfg, out, configs=CONFIGS, prefix="e023", table="v06c"):
    """Score one configuration; returns a dict of facts the predictions use (with "missing" naming any absent block).
    configs, prefix and table let a later held-out experiment (E-025) reuse these rules with its own blocks; a config may
    give a fourth value, K (differentials per deck, default 8)."""
    R, idx, seeds, *opt = configs[cfg]
    K = opt[0] if opt else 8
    decks = [f"kci_deck{i}" for i in idx]
    chacha = [load(d, f"{prefix}-{cfg}-chacha-s{s}", R, s, ["chacha"], table, K) for s in CHACHA_SEEDS]
    search = [load(d, f"{prefix}-{cfg}-s{s}", R, s, decks, table, K) for s in seeds]
    missing = [f"{prefix}-{cfg}-chacha-s{s}" for s, b in zip(CHACHA_SEEDS, chacha) if b is None]
    missing += [f"{prefix}-{cfg}-s{s}" for s, b in zip(seeds, search) if b is None]
    facts = {"missing": missing}

    if all(b is not None for b in chacha):
        cc = [b.topk["chacha"][0] for b in chacha]
        if CENS in cc:
            raise BlockError(f"config {cfg}: a ChaCha20 reference run is unmeasurable")
        ref = statistics.median(cc)
        med_seed = sorted(range(len(cc)), key=lambda i: (cc[i], i))[len(cc) // 2]   # the seed whose cost is the median
        facts.update(ref=ref, ref_min=min(cc), ref_max=max(cc), spread=max(cc) - min(cc))
        out(f"{cfg}.chacha " + " ".join(f"s{s} {c:.1f}" for s, c in zip(CHACHA_SEEDS, cc)))
        out(f"{cfg}.reference median {ref:.1f} min {min(cc):.1f} max {max(cc):.1f} spread {max(cc) - min(cc):.1f}")
    if missing:
        out(f"{cfg}.missing {' '.join(missing)}")
        return facts

    rows = []   # (deck, cost, search index, per-search costs)
    for k in decks:
        per = [b.topk[k][0] for b in search]
        j = min(range(len(per)), key=lambda i: (per[i], i))
        rows.append((k, per[j], j, per))
    measured = [r for r in rows if r[1] != CENS]
    ref, lo_ref, hi_ref = facts["ref"], facts["ref_min"], facts["ref_max"]
    below = [r for r in rows if r[1] < ref]
    n = len(rows)
    facts.update(n=n, below=len(below), cheapest=min((r[1] for r in rows), default=CENS),
                 within3=sum(r[1] < ref + 3 for r in rows), rows=rows)   # not printed here; E-025 uses them
    out(f"{cfg}.decks {n} measurable {len(measured)} unmeasurable {n - len(measured)}")
    out(f"{cfg}.below_reference {len(below)} below_min {sum(r[1] < lo_ref for r in rows)} "
        f"below_max {sum(r[1] < hi_ref for r in rows)}")
    out(f"{cfg}.cheapest {fmt(facts['cheapest'])} margin {facts['cheapest'] - ref:+.1f}")
    if measured:
        cs = [r[1] for r in measured]
        out(f"{cfg}.measured_cost min {min(cs):.1f} median {statistics.median(cs):.1f} max {max(cs):.1f}")
    if not below:
        out(f"{cfg}.upper95_fraction_below {1 - 0.05 ** (1 / n):.4f}")

    if len(search) == 2:
        both = [r for r in rows if CENS not in r[3]]
        moves = [abs(r[3][0] - r[3][1]) for r in both]
        facts.update(both=len(both), moved3=sum(m > 3 for m in moves))
        out(f"{cfg}.searches_measurable_both {len(both)} only_one {sum((r[3][0] == CENS) != (r[3][1] == CENS) for r in rows)}")
        if moves:
            out(f"{cfg}.search_move median {statistics.median(moves):.1f} max {max(moves):.1f} "
                f"over3 {facts['moved3']} of {len(both)}")

    # Uncertainty for decks below or within 1 bit of the reference.
    ref_sw = chacha[med_seed].sweep("chacha")
    tested = [r for r in sorted(rows, key=lambda r: r[1]) if r[1] < ref + 1]
    ps, lines = [], []
    for k, c, j, per in tested:
        sw = search[j].sweep(k)
        if sw is None or ref_sw is None:
            ps.append(1.0)
            lines.append(f"{cfg}.near {k} cost {c:.1f} search {j + 1} (no confirmation sweep found)")
            continue
        logn = search[j].logn
        lo, hi = pnb_ci.interval(sw, logn)
        z = (pnb_ci.cost(ref_sw) - pnb_ci.cost(sw)) / math.hypot(pnb_ci.cost_se(sw, logn), pnb_ci.cost_se(ref_sw, chacha[med_seed].logn))
        ps.append(pnb_ci.one_sided_p(z))
        lines.append(f"{cfg}.near {k} cost {c:.1f} search {j + 1} exact {pnb_ci.cost(sw):.2f} ci95 {lo:.2f} {hi:.2f} "
                     f"searches {' '.join(fmt(x) for x in per)}")
    out(f"{cfg}.near_reference {len(tested)}")
    for line, p, q in zip(lines, ps, pnb_ci.holm(ps) if ps else []):
        out(f"{line} p {p:.2e} holm {q:.2e}")
    return facts


def verdicts(a, b):
    """[(id, PASS / FAIL / NOT SCORED, detail)] for E23-1..5."""
    def need(f, *keys):
        return f is not None and all(k in f for k in keys)
    v = []
    v.append(("E23-1", *(("PASS" if a["below"] == 0 else "FAIL", f"{a['below']} of {a['n']} below {a['ref']:.1f}")
                         if need(a, "below") else ("NOT SCORED", f"missing {' '.join(a['missing'])}"))))
    v.append(("E23-2", *(("PASS" if a["spread"] <= 2.0 + 1e-9 else "FAIL", f"spread {a['spread']:.1f} (<= 2.0)")
                         if need(a, "spread") else ("NOT SCORED", "ChaCha20 block missing"))))
    if need(a, "both"):
        frac = a["moved3"] / a["both"] if a["both"] else 0.0
        v.append(("E23-3", "PASS" if a["both"] and frac >= 0.10 else "FAIL",
                  f"{a['moved3']} of {a['both']} moved > 3 bits ({100 * frac:.1f} %, >= 10 %)"))
    else:
        v.append(("E23-3", "NOT SCORED", f"missing {' '.join(a['missing'])}"))
    v.append(("E23-4", *(("PASS" if a["cheapest"] >= a["ref"] + 2 else "FAIL",
                          f"cheapest {fmt(a['cheapest'])}, needs >= {a['ref'] + 2:.1f}")
                         if need(a, "cheapest") else ("NOT SCORED", f"missing {' '.join(a['missing'])}"))))
    v.append(("E23-5", *(("PASS" if b["below"] == 0 else "FAIL", f"{b['below']} of {b['n']} below {b['ref']:.1f}")
                         if need(b, "below") else ("NOT SCORED", f"missing {' '.join(b['missing'])}"))))
    return v


def main(argv):
    if len(argv) > 2:
        sys.exit(__doc__.strip().splitlines()[-1])
    d = argv[1] if len(argv) == 2 else DEFAULT_DIR
    try:
        a = score_config(d, "a", print)
        b = score_config(d, "b", print)
    except BlockError as e:
        print(f"e023_score: {e}", file=sys.stderr)
        sys.exit(2)
    for pid, verdict, detail in verdicts(a, b):
        print(f"{pid} {verdict}: {detail}")


if __name__ == "__main__":
    main(sys.argv)
