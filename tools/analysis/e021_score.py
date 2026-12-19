#!/usr/bin/env python3
"""Score E-021 (weak-deck re-measure, 7 rounds, backward map) and E-022 (backward-proxy calibration) exactly as pre-registered.

Unmeasurable / "best none" costs are censored high: ranked above every measured cost (ties among themselves), never averaged;
for the C1 spread a censored triple counts as 256 (the brute-force bound).

usage: python3 -I tools/analysis/e021_score.py DIR [E013_FILE]
  DIR       holds pnbrepeat-r6.txt, pnbrepeat-r7.txt, pnbback-r6-624.txt, pnbback-r6-505.txt, backproxy-r6-r3.txt (missing = skipped)
  E013_FILE defaults to docs/data/2026-12-08-x86_64/pnbtail-r6-f3.txt
"""
import os
import statistics
import sys

WEAK = [230, 93, 37, 228, 240, 123, 77, 244, 29, 101, 95, 242, 58, 43, 48, 49, 162, 253, 55, 85, 193, 83, 117, 128, 28, 146, 165,
        64, 90, 102, 209, 194, 218, 250, 50, 125, 133, 167, 222, 154, 247]
CONTROL = [1, 2, 7, 13, 16, 18, 19, 21, 22, 26]
B_DECKS = [230, 93, 37, 228, 240, 123, 77, 244, 29, 101, 95, 242]
CENS = float("inf")


def costs(path):
    """name -> (confirm cost or CENS, picks or None)."""
    out, picks = {}, {}
    for line in open(path):
        f = line.split()
        if len(f) >= 3 and f[0] == "deck":
            picks[f[1]] = [int(x) for x in f[3:]]
        elif len(f) >= 4 and f[0] == "sweep" and f[2] == "best":
            if f[3] == "none":
                out[f[1]] = CENS
            else:
                c = f[f.index("confirm_log2_time") + 1]
                out[f[1]] = CENS if c == "unmeasurable" else float(c)
    return {k: (v, picks.get(k)) for k, v in out.items()}


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2.0 + 1
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = ranks(a), ranks(b)
    ma, mb = statistics.fmean(ra), statistics.fmean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float("nan")


def fmt(c):
    return "unmeas" if c == CENS else f"{c:.1f}"


def verdict(ok):
    return "MET" if ok else "MISSED"


def part_a(d, e013):
    p = os.path.join(d, "pnbrepeat-r6.txt")
    if not os.path.exists(p):
        return None
    new, old = costs(p), costs(e013)
    ch = [new[f"chacha_s{s}"][0] for s in (1, 2, 3) if f"chacha_s{s}" in new]
    print(f"== Part A ({len(new)} instances in file)")
    print("ChaCha20 seeds:", " ".join(fmt(c) for c in ch))
    rows = []
    for grp, lst in (("weak", WEAK), ("control", CONTROL)):
        for dk in lst:
            n = new.get(f"kci_deck{dk}", (None,))[0]
            o = old.get(f"kci_deck{dk}", (None,))[0]
            rows.append((grp, dk, o, n))
            print(f"  {grp:7s} deck {dk:3d}  E-013 {fmt(o) if o is not None else '-':>7s}  re-measured {fmt(n) if n is not None else 'missing':>7s}"
                  + (f"  delta {n - o:+.1f}" if n not in (None, CENS) and o not in (None, CENS) else ""))
    have_all = all(r[3] is not None for r in rows) and len(ch) == 3
    if not have_all:
        print("Part A incomplete: not scored.")
        return None
    w = [r for r in rows if r[0] == "weak"]
    c = [r for r in rows if r[0] == "control"]
    a1 = sum(1 for _, _, o, n in w if n != CENS and o != CENS and abs(n - o) <= 1.0)
    chm = statistics.median(ch)
    a2 = sum(1 for _, _, _, n in w if n < chm)
    a3 = all(x != CENS and abs(x - 141.5) <= 1.5 for x in ch)
    a4 = sum(1 for _, _, o, n in c if n != CENS and o != CENS and abs(n - o) <= 2.0)
    print(f"A1 {a1}/41 weak decks within +-1.0 bit (need >= 39): {verdict(a1 >= 39)}")
    print(f"A2 {a2}/41 below re-measured ChaCha20 median {fmt(chm)} (need >= 35): {verdict(a2 >= 35)}")
    print(f"A3 ChaCha20 seeds within 141.5 +- 1.5: {verdict(a3)}")
    print(f"A4 {a4}/10 controls within +-2.0 bits (need >= 9): {verdict(a4 >= 9)}")
    return chm


def part_b(d):
    p = os.path.join(d, "pnbrepeat-r7.txt")
    if not os.path.exists(p):
        return
    r = costs(p)
    print(f"== Part B ({len(r)} instances in file)")
    for k, (c, _) in r.items():
        print(f"  {k:14s} {fmt(c)}")
    if len(r) < 13:
        print("Part B incomplete: not scored.")
        return
    meas = {k: c for k, (c, _) in r.items() if k.startswith("kci") and c != CENS}
    print(f"B1 measurable decks at 7 rounds: {len(meas)} (need >= 1): {verdict(len(meas) >= 1)}")
    print(f"B2 ChaCha20 unmeasurable at 7 rounds: {verdict(r['chacha_s1'][0] == CENS)}")
    print(f"B3 every measurable deck > 2^200: {verdict(all(c > 200 for c in meas.values()))}"
          + ("" if meas else " (vacuous: none measurable)"))
    if meas:
        print("  D-051: B1 met -> report as a D-045 trigger before any doc wording")


def part_c(d):
    res = {}
    for tag in ("624", "505"):
        p = os.path.join(d, f"pnbback-r6-{tag}.txt")
        if not os.path.exists(p):
            continue
        r = costs(p)
        tup = [r.get(f"back{t}", (None, None)) for t in range(512)]
        done = sum(1 for c, _ in tup if c is not None)
        print(f"== Part C prefix {tag}: {done}/512 triples")
        if done < 512:
            print("  incomplete: not scored.")
            continue
        cs = [c for c, _ in tup]
        meas = [c for c in cs if c != CENS]
        spread = (256.0 if len(meas) < 512 else max(meas)) - min(meas)
        five = [c for c, pk in tup if pk[5] == 5]
        rest = [c for c, pk in tup if pk[5] != 5]
        print(f"  measured {len(meas)}/512, min {min(meas):.1f}, median {fmt(statistics.median(cs))}, spread {spread:.1f}")
        print(f"  C1 spread > 30 bits: {verdict(spread > 30)}")
        m5, mr = statistics.median(five), statistics.median(rest)
        gap = mr - m5 if CENS not in (m5, mr) else (float('inf') if m5 != CENS else float('-inf'))
        print(f"  C2 median round-5 pick 5: {fmt(m5)}, rest: {fmt(mr)}, gap {gap:.1f} (need >= 3): {verdict(gap >= 3)}")
        res[tag] = cs
    if len(res) == 2:
        rho = spearman(res["624"], res["505"])
        print(f"C3 Spearman between prefixes: {rho:.3f} (need >= 0.5): {verdict(rho >= 0.5)}")
    return res


def e022(d, res):
    p = os.path.join(d, "backproxy-r6-r3.txt")
    if not os.path.exists(p) or len(res) < 2:
        return
    rows, chacha = {}, None
    for line in open(p):
        f = line.split()
        if len(f) < 2 or f[0] != "backproxy" or f[1].startswith("params"):
            continue
        v = {"nmax": int(f[f.index("nmax") + 1]), "nmean": float(f[f.index("nmean") + 1]), "diff": float(f[f.index("diff") + 1])}
        i = f.index("n_od")
        v["n_od"] = [int(x) for x in f[i + 1:]]
        if f[1] == "chacha":
            chacha = v
        else:
            rows[int(f[1][4:])] = v
    print(f"== E-022 proxies: {len(rows)}/512 triples")
    if len(rows) < 512:
        print("  incomplete: not scored.")
        return
    sign = {"nmax": -1, "nmean": -1, "diff": +1}
    best = None
    for name in ("nmax", "nmean", "diff"):
        xs = [rows[t][name] for t in range(512)]
        r = {tag: spearman(xs, res[tag]) for tag in ("624", "505")}
        good = min(sign[name] * r[t] for t in r)
        print(f"  {name:5s} rho 624 {r['624']:+.3f}  505 {r['505']:+.3f}  min expected-sign {good:+.3f}"
              f"  chacha {chacha[name]}  KCI range {min(xs)}..{max(xs)}")
        if good >= 0.5 and (best is None or good > best[1]):
            best = (name, good)
    nod = [spearman([rows[t]["n_od"][k] for t in range(512)], res[tag]) for k, tag in enumerate(("624", "505"))]
    print(f"E22-1 n_od rho 624 {nod[0]:+.3f}, 505 {nod[1]:+.3f} (need |rho| >= 0.5 both): {verdict(min(abs(x) for x in nod) >= 0.5)}")
    print(f"E22-2 a prefix-independent proxy with expected-sign |rho| >= 0.5 for both: {verdict(best is not None)}"
          + (f" -> selected proxy: {best[0]}" if best else ""))
    inside = all(min(rows[t][n] for t in range(512)) < chacha[n] < max(rows[t][n] for t in range(512)) for n in ("nmax", "nmean", "diff"))
    print(f"E22-3 ChaCha20 inside the KCI range for every proxy: {verdict(inside)}")


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    d = argv[0]
    e013 = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "data",
                                                      "2026-12-08-x86_64", "pnbtail-r6-f3.txt")
    part_a(d, e013)
    part_b(d)
    res = part_c(d)
    e022(d, res or {})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
