"""Write the data files behind the white paper's figures and tables (docs/paper/data/*.dat, *.tex) from the raw evaluation outputs.
   python3 -I tools/paper/make_figs.py [DATADIR]      (default docs/data/2026-12-07-x86_64)
Every number in docs/paper/kci20.tex that comes from a measurement is read from here or quoted from docs/KCI-20-Evaluation.md,
whose 2026-12-07 baseline tools/analysis/compare_report.py generates from the same directory.
Copyright 2026 snider967. Licensed under the Apache License, Version 2.0."""
import csv
import math
import os
import re
import statistics
import sys
from collections import defaultdict

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
D = os.path.join(ROOT, sys.argv[1] if len(sys.argv) > 1 else 'docs/data/2026-12-07-x86_64')
OUT = os.path.join(ROOT, 'docs', 'paper', 'data')
os.makedirs(OUT, exist_ok=True)


def rd(name):
    with open(os.path.join(D, name)) as f:
        return f.read()


def put(name, text):
    with open(os.path.join(OUT, name), 'w') as f:
        f.write(text)


# schedule avalanche: measured share vs binomial(20, 7/8)
sched = rd('schedule.txt')
hist = [int(x) for x in re.search(r'schedule.avalanche_hist (.*)', sched).group(1).split()]
tot = sum(hist)
rows = ['k measured binomial']
for k in range(8, 21):
    rows.append(f'{k} {hist[k] / tot:.6f} {math.comb(20, k) * (7 / 8) ** k * (1 / 8) ** (20 - k):.6f}')
put('avalanche.dat', '\n'.join(rows) + '\n')

# diffusion: max |eps| per round, both ciphers, input and key flips (floored at 1e-3 for the log axis)
DIF = {}
for m in re.finditer(r'diffusion (\w+) (\w+) r (\d+) mean_flip ([\d.]+) max_eps ([\d.]+) biased_pairs (\d+)', rd('diffusion.txt')):
    DIF[(m.group(1), m.group(2), int(m.group(3)))] = float(m.group(5))
for kind in ('input', 'key'):
    rows = ['r kci chacha']
    for r in range(1, 7):
        rows.append(f'{r} {max(DIF[("kci", kind, r)], 1e-3):.5f} {max(DIF[("chacha", kind, r)], 1e-3):.5f}')
    put(f'diffusion-{kind}.dat', '\n'.join(rows) + '\n')

# speed: cycles per byte, median, AEAD encryption
def speed(name):
    S = defaultdict(list)
    p = os.path.join(D, name)
    if not os.path.exists(p):
        return {}
    for row in csv.reader(open(p)):
        if row and row[0] == 'sample':
            S[(row[4], row[5], row[6], int(row[7]))].append((float(row[9]), float(row[11])))
    return {k: statistics.median(ns * g for ns, g in v) / k[3] for k, v in S.items()}


SP, SPN = speed('speed.csv'), speed('speed-noaeshw.csv')
sizes = sorted({k[3] for k in SP})
rows = ['size kci chacha aesni aessw']
for s in sizes:
    rows.append(f'{s} {SP[("kci", "KCI-20-Poly1305", "aead-enc", s)]:.3f} {SP[("openssl", "ChaCha20-Poly1305", "aead-enc", s)]:.3f} '
                f'{SP[("openssl", "AES-256-GCM", "aead-enc", s)]:.3f} {SPN[("openssl", "AES-256-GCM", "aead-enc", s)]:.3f}')
put('speed.dat', '\n'.join(rows) + '\n')

# PNB sweeps (E-012): log2 time against PNB-set size, per instance; best confirmed figures
SW = {}
for f in sorted(os.listdir(D)):
    m = re.match(r'pnbsweep-r(\d)-f(\d)\.txt$', f)
    if not m:
        continue
    R, r = int(m.group(1)), int(m.group(2))
    text = rd(f)
    inst = defaultdict(list)
    best = {}
    for mm in re.finditer(r'^sweep (\S+) R \d+ r \d+ pnbs (\d+) min_gamma \S+ eps (\S+) noise \S+ log2_time (\S+)', text, re.M):
        if mm.group(4) != 'unmeasurable':
            inst[mm.group(1)].append((int(mm.group(2)), float(mm.group(4))))
    for mm in re.finditer(r'^sweep (\S+) best pnbs (\d+) log2_time (\S+) confirm_eps (\S+) confirm_log2_time (\S+)', text, re.M):
        best[mm.group(1)] = (int(mm.group(2)), float(mm.group(3)), float(mm.group(4)), mm.group(5))
    for mm in re.finditer(r'^sweep (\S+) best none', text, re.M):
        best[mm.group(1)] = None
    SW[(R, r)] = (inst, best)
    names = sorted(inst, key=lambda n: (n != 'chacha', n))
    for n in names:
        put(f'sweep-r{R}-f{r}-{n}.dat', 'pnbs log2time\n' + ''.join(f'{a} {b:.1f}\n' for a, b in inst[n]))

# summary table rows for the paper (LaTeX), one per configuration. A per-deck attack guesses all 3R picks (its differential is
# deck-specific); the universal attack only the 3(R - r) inverted ones.
def f1(v):
    return 'n/m' if v is None else f'{v:.1f}'


def conf(b):
    return None if not b or b[3] == 'unmeasurable' else float(b[3])


lines = []
for (R, r), (inst, best) in sorted(SW.items()):
    decks = [conf(b) for n, b in sorted(best.items()) if n.startswith('kci_deck')]
    meas = [v for v in decks if v is not None]
    cha, uni = conf(best.get('chacha')), conf(best.get('kci_universal'))
    rng = 'n/m' if not meas else (f'{min(meas):.1f}--{max(meas):.1f}' if len(meas) > 1 else f'{meas[0]:.1f}')
    unk = 'n/m' if not meas else f'{min(meas) + 3 * R:.1f} / {statistics.mean(meas) + 3 * R:.1f}'
    lines.append(f'{R} & {r} & {f1(cha)} & {rng} & {len(meas)}/{len(decks)} & {unk} & {f1(None if uni is None else uni + 3 * (R - r))} \\\\')
put('pnb-table.tex', '\n'.join(lines) + '\n')
print('wrote', OUT)
