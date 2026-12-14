#!/usr/bin/env python3
"""Uncertainty and multiplicity for the PNB key-recovery costs of `kci_compare` (E-022).

Stage 1 is a selection run (`pnbtail`, E-013). Stage 2 is a re-measurement with fresh seeds (`pnbrepeat`), which also holds
the ChaCha20 reference. Every cost is recomputed from confirm_eps and the PNB-set size (the printed costs are rounded to 0.1).
Its uncertainty comes from the confirmation bias only: SE(eps) = sqrt((1 - eps^2) / 2^logn). The 95 % interval re-evaluates
the cost at eps +/- 1.96 SE; the z-tests use the delta-method SE, |d cost / d eps| * SE(eps). Both are conditional on the
(ID, OD) and PNB set the search chose. They describe the estimate of this one attack, not what any attacker could do.
Decks cheaper than ChaCha20 in stage 1 are tested in stage 2: one-sided z on the log2 cost, then Holm (family-wise error)
and Benjamini-Hochberg (false discovery rate) over the selected decks.

usage: python3 -I tools/analysis/pnb_ci.py STAGE1_FILE STAGE2_FILE
"""
import collections
import math
import statistics
import sys

Z95 = 1.959964


def log2_time(m, eps):
    """log2 attack time for m guessed key bits and bias eps; the same formula and alpha grid as pn_log2_time in kci_compare.c."""
    best = 1e9
    a = 1.0
    while a <= m:
        n = ((math.sqrt(a * math.log(4.0)) + 3.0 * math.sqrt(1.0 - eps * eps)) / abs(eps)) ** 2
        t = math.log2(2.0 ** (m - 200) * n + 2.0 ** (256 - a - 200)) + 200
        best = min(best, t)
        a += 0.25
    return best


def holm(p):
    """Holm (1979) step-down adjusted p-values, in the input order (as R's p.adjust 'holm')."""
    n = len(p)
    order = sorted(range(n), key=lambda i: p[i])
    adj, run = [0.0] * n, 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (n - k) * p[i]))
        adj[i] = run
    return adj


def bh(p):
    """Benjamini-Hochberg (1995) step-up adjusted p-values, in the input order (as R's p.adjust 'BH')."""
    n = len(p)
    order = sorted(range(n), key=lambda i: p[i], reverse=True)
    adj, run = [0.0] * n, 1.0
    for k, i in enumerate(order):
        run = min(run, n * p[i] / (n - k))
        adj[i] = run
    return adj


Sweep = collections.namedtuple("Sweep", "pnbs eps")   # the cheapest PNB-set size and its confirmation bias


def parse(path):
    """{instance: Sweep, or None when unmeasurable} and log2 of the sample count, from kci_compare output."""
    out, logn = {}, None
    for line in open(path, encoding="utf-8"):
        f = line.split()
        if len(f) > 2 and f[0].endswith(".params") and "logn" in f:
            logn = int(f[f.index("logn") + 1])
        elif len(f) > 3 and f[0] == "sweep" and f[2] == "best":
            measurable = f[3] != "none" and f[f.index("confirm_log2_time") + 1] != "unmeasurable"
            out[f[1]] = Sweep(int(f[4]), float(f[f.index("confirm_eps") + 1])) if measurable else None
    if logn is None:
        sys.exit(f"pnb_ci: no params line with logn in {path}")
    return out, logn


def cost(s):
    return log2_time(256 - s.pnbs, s.eps)


def eps_se(s, logn):
    return math.sqrt((1.0 - s.eps * s.eps) / 2.0 ** logn)


def interval(s, logn):
    """95 % interval (lo, hi) of the log2 cost from the bias's sampling error; hi is inf when the bias could be 0."""
    se, m = eps_se(s, logn), 256 - s.pnbs
    low_eps = abs(s.eps) - Z95 * se
    return log2_time(m, abs(s.eps) + Z95 * se), (log2_time(m, low_eps) if low_eps > 0 else math.inf)


def cost_se(s, logn):
    """Delta-method SE of the log2 cost: |d cost / d eps| * SE(eps), the derivative by a central difference."""
    h, m = 1e-6, 256 - s.pnbs
    slope = (log2_time(m, abs(s.eps) + h) - log2_time(m, abs(s.eps) - h)) / (2 * h)
    return abs(slope) * eps_se(s, logn)


def one_sided_p(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__.strip().splitlines()[-1])
    s1, logn1 = parse(argv[1])
    s2, logn2 = parse(argv[2])
    chacha = s2.get("chacha_s1")
    if chacha is None:
        sys.exit("pnb_ci: stage 2 has no measurable chacha_s1")
    c_cost, c_se = cost(chacha), cost_se(chacha, logn2)
    c_lo, c_hi = interval(chacha, logn2)

    decks1 = {k: v for k, v in s1.items() if k.startswith("kci_deck")}
    measured1 = {k: cost(v) for k, v in decks1.items() if v is not None}
    selected = sorted((k for k, c in measured1.items() if c < c_cost), key=measured1.get)
    print(f"stage1.decks {len(decks1)}")
    print(f"stage1.unmeasurable {len(decks1) - len(measured1)}")
    print(f"stage1.below_chacha {len(selected)}")
    print(f"stage1.cheapest {min(measured1.values()):.1f}")
    print(f"stage2.chacha {c_cost:.1f} ci95 {c_lo:.2f} {c_hi:.2f}")

    for name, data, logn in (("stage1", s1, logn1), ("stage2", s2, logn2)):
        widths = []
        for v in data.values():
            if v is not None and cost(v) <= c_cost + 10:
                lo, hi = interval(v, logn)
                widths.append((hi - lo) / 2)
        print(f"{name}.max_ci_halfwidth_within_10_bits {max(widths):.2f} of {len(widths)}")

    rows = []   # (deck, stage-2 cost or None, one-sided p)
    for k in selected:
        v = s2.get(k)
        if v is None:
            rows.append((k, None, 1.0))
        else:
            rows.append((k, cost(v), one_sided_p((c_cost - cost(v)) / math.hypot(cost_se(v, logn2), c_se))))
    p_holm, p_bh = holm([p for _, _, p in rows]), bh([p for _, _, p in rows])
    shifts = [c2 - measured1[k] for k, c2, _ in rows if c2 is not None]
    print(f"stage2.selected_remeasured {len(shifts)}")
    print(f"stage2.below_chacha {sum(c2 is not None and c2 < c_cost for _, c2, _ in rows)}")
    print(f"stage2.within_0.6 {sum(abs(x) <= 0.6 for x in shifts)}")
    print(f"stage2.holm_0.05 {sum(q <= 0.05 for q in p_holm)}")
    print(f"stage2.bh_0.05 {sum(q <= 0.05 for q in p_bh)}")
    print(f"stage2.shift_mean {statistics.mean(shifts):+.2f} median {statistics.median(shifts):+.2f}")
    for (k, c2, p), qh, qb in zip(rows, p_holm, p_bh):
        if c2 is None:
            print(f"deck {k} stage1 {measured1[k]:.2f} stage2 none")
        else:
            lo, hi = interval(s2[k], logn2)
            print(f"deck {k} stage1 {measured1[k]:.2f} stage2 {c2:.2f} ci95 {lo:.2f} {hi:.2f} "
                  f"p {p:.2e} holm {qh:.2e} bh {qb:.2e}")


if __name__ == "__main__":
    main(sys.argv)
