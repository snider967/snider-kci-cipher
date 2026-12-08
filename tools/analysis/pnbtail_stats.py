#!/usr/bin/env python3
"""Summarise `kci_compare pnbtail` output (E-013): per-deck eps_d, confirmed PNB cost, picks; Spearman rho(|eps_d|, cost),
quantiles, weak-deck share. Unmeasurable decks are censored high: ranked above every measured cost, never averaged.

usage: python3 -I tools/analysis/pnbtail_stats.py FILE [CHACHA_COST] [R]
"""
import math
import sys


def parse(path):
    decks = {}
    for line in open(path):
        f = line.split()
        if len(f) < 3:
            continue
        if f[0] == "deck":
            decks.setdefault(f[1], {})["picks"] = [int(x) for x in f[3:]]
        elif f[0] == "sweep" and "eps_d" in f:
            decks.setdefault(f[1], {})["eps_d"] = float(f[f.index("eps_d") + 1])
        elif f[0] == "sweep" and f[2] == "best":
            d = decks.setdefault(f[1], {})
            if f[3] == "none":
                d["cost"] = None
            else:
                d["pnbs"] = int(f[4])
                c = f[f.index("confirm_log2_time") + 1]
                d["cost"] = None if c == "unmeasurable" else float(c)
    return {k: v for k, v in decks.items() if k.startswith("kci_deck") and "eps_d" in v and "cost" in v}


def ranks(xs):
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


def pearson(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return sab / (sa * sb)


def main():
    path = sys.argv[1]
    chacha = float(sys.argv[2]) if len(sys.argv) > 2 else 141.5
    R = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    D = parse(path)
    names = sorted(D, key=lambda k: int(k.replace("kci_deck", "")))
    n = len(names)
    BIG = 1e9
    cost = [D[k]["cost"] if D[k]["cost"] is not None else BIG for k in names]
    eps = [abs(D[k]["eps_d"]) for k in names]
    meas = sorted(c for c in cost if c < BIG)
    cens = n - len(meas)
    rho = pearson(ranks(eps), ranks(cost))
    allc = sorted(cost)

    def q(p):
        v = allc[min(n - 1, int(p * (n - 1) + 0.5))]
        return "censored" if v >= BIG else f"{v:.1f}"

    weak = sum(1 for c in meas if c <= chacha + 5)
    print(f"tail.decks {n} measured {len(meas)} censored {cens} ({100 * cens / n:.1f} %)")
    print(f"tail.spearman_abs_eps_d_vs_cost {rho:.3f}")
    print(f"tail.min {meas[0]:.1f} q10 {q(0.10)} q25 {q(0.25)} median {q(0.5)} q75 {q(0.75)} q90 {q(0.90)}")
    print(f"tail.within5_of_chacha {weak} ({100 * weak / n:.1f} %) chacha {chacha}")
    print(f"tail.min_plus_deck_guess {meas[0] + 3 * R:.1f}")
    print("tail.cheapest (deck, cost, |eps_d|, pnbs, picks):")
    for k in sorted(names, key=lambda k: (D[k]["cost"] is None, D[k]["cost"] or 0))[:12]:
        d = D[k]
        print(f"  {k} {d['cost']} {abs(d['eps_d']):.4f} {d.get('pnbs')} {' '.join(map(str, d.get('picks', [])))}")
    # forward-prefix view: decks sharing the first 3 picks
    pref = {}
    for k in names:
        pref.setdefault(tuple(D[k].get("picks", [])[:3]), []).append(k)
    shared = {p: v for p, v in pref.items() if len(v) > 1}
    print(f"tail.distinct_forward_prefixes {len(pref)} shared {len(shared)}")
    for p, v in sorted(shared.items(), key=lambda kv: -len(kv[1]))[:8]:
        print(f"  prefix {' '.join(map(str, p))}: " + ", ".join(f"{k}={D[k]['cost']}/{abs(D[k]['eps_d']):.3f}" for k in v))


if __name__ == "__main__":
    main()
