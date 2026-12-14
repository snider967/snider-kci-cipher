#!/usr/bin/env python3
"""Uncertainty and multiplicity for the PNB key-recovery costs of `kci_compare` (E-022).

Stage 1 is a selection run (`pnbtail`, E-013), stage 2 a re-measurement with fresh seeds (`pnbrepeat`). Each confirmed cost
gets a 95 % interval from the sampling error of its confirmation bias only, SE(eps) = sqrt((1 - eps^2) / 2^logn): the interval
is conditional on the (ID, OD) and PNB set the search chose, and it bounds the estimate of this one attack, not what any
attacker could do. Decks selected in stage 1 (cost below ChaCha20) are tested in stage 2 against ChaCha20 (one-sided z on the
log2 cost), with Holm (family-wise) and Benjamini-Hochberg (false discovery rate) corrections over the selected decks.

usage: python3 -I tools/analysis/pnb_ci.py STAGE1_FILE STAGE2_FILE
"""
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


def parse(path):
    """{instance: (pnbs, confirm_eps, printed confirm cost or None)} and log2 of the sample count, from kci_compare output."""
    out, logn = {}, None
    for line in open(path):
        f = line.split()
        if len(f) > 2 and f[0].endswith(".params") and "logn" in f:
            logn = int(f[f.index("logn") + 1])
        elif len(f) > 3 and f[0] == "sweep" and f[2] == "best":
            if f[3] == "none":
                out[f[1]] = (None, None, None)
            else:
                c = f[f.index("confirm_log2_time") + 1]
                out[f[1]] = (int(f[4]), float(f[f.index("confirm_eps") + 1]), None if c == "unmeasurable" else float(c))
    if logn is None:
        sys.exit(f"pnb_ci: no params line with logn in {path}")
    return out, logn


def interval(pnbs, eps, logn):
    """95 % interval (lo, hi) of the log2 cost from the bias's sampling error; hi is inf when the bias could be 0."""
    se = math.sqrt((1.0 - eps * eps) / 2.0 ** logn)
    m = 256 - pnbs
    hi_eps = abs(eps) - Z95 * se
    return log2_time(m, abs(eps) + Z95 * se), (log2_time(m, hi_eps) if hi_eps > 0 else math.inf)


def one_sided_p(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__.strip().splitlines()[-1])
    s1, logn1 = parse(argv[1])
    s2, logn2 = parse(argv[2])
    chacha = s2.get("chacha_s1")
    if chacha is None or chacha[2] is None:
        sys.exit("pnb_ci: stage 2 has no measurable chacha_s1")
    c_cost = chacha[2]
    c_lo, c_hi = interval(chacha[0], chacha[1], logn2)
    c_se = (c_hi - c_lo) / (2 * Z95)

    decks1 = {k: v for k, v in s1.items() if k.startswith("kci_deck")}
    measured1 = {k: v for k, v in decks1.items() if v[2] is not None}
    selected = sorted((k for k, v in measured1.items() if v[2] < c_cost), key=lambda k: measured1[k][2])
    print(f"stage1.decks {len(decks1)}")
    print(f"stage1.unmeasurable {len(decks1) - len(measured1)}")
    print(f"stage1.below_chacha {len(selected)}")
    print(f"stage1.cheapest {min(v[2] for v in measured1.values()):.1f}")
    print(f"stage2.chacha {c_cost:.1f} ci95 {c_lo:.2f} {c_hi:.2f}")

    for name, data, logn in (("stage1", measured1, logn1), ("stage2", s2, logn2)):
        widths = []
        for v in data.values():
            if v[2] is not None and v[2] <= c_cost + 10:
                lo, hi = interval(v[0], v[1], logn)
                widths.append((hi - lo) / 2)
        print(f"{name}.max_ci_halfwidth_within_10_bits {max(widths):.2f} of {len(widths)}")

    rows = []
    for k in selected:
        v = s2.get(k)
        if v is None or v[2] is None:
            rows.append((k, None, None, None, 1.0))
            continue
        lo, hi = interval(v[0], v[1], logn2)
        se = (hi - lo) / (2 * Z95)
        rows.append((k, v[2], lo, hi, one_sided_p((c_cost - v[2]) / math.hypot(se, c_se))))
    remeasured = [r for r in rows if r[1] is not None]
    p_holm, p_bh = holm([r[4] for r in rows]), bh([r[4] for r in rows])
    shifts = [r[1] - measured1[r[0]][2] for r in remeasured]
    print(f"stage2.selected_remeasured {len(remeasured)}")
    print(f"stage2.below_chacha {sum(r[1] < c_cost for r in remeasured)}")
    print(f"stage2.within_0.6 {sum(abs(s) <= 0.6 + 1e-9 for s in shifts)}")
    print(f"stage2.holm_0.05 {sum(q <= 0.05 for q in p_holm)}")
    print(f"stage2.bh_0.05 {sum(q <= 0.05 for q in p_bh)}")
    print(f"stage2.shift_mean {statistics.mean(shifts):+.2f} median {statistics.median(shifts):+.2f}")
    for r, qh, qb in zip(rows, p_holm, p_bh):
        if r[1] is None:
            print(f"deck {r[0]} stage1 {measured1[r[0]][2]:.1f} stage2 none")
        else:
            print(f"deck {r[0]} stage1 {measured1[r[0]][2]:.1f} stage2 {r[1]:.1f} ci95 {r[2]:.2f} {r[3]:.2f} "
                  f"p {r[4]:.2e} holm {qh:.2e} bh {qb:.2e}")


if __name__ == "__main__":
    main(sys.argv)
