"""Analysis for the before/after study written by ab_poly1305.sh (standard library only).

    python3 -I bench/perf/ab_analyze.py bench/perf/results/2026-12-06-poly1305-avx2

Writes summary.md in that directory. "old" and "new" are separate processes, so old/new is unpaired: ratio of medians
with a conservative interval (lo_old / hi_new, hi_old / lo_new) from distribution-free 95 % order-statistic CIs.
KCI vs OpenSSL inside the same process is paired by (run, round): median of per-round ratios with its order-statistic CI.
The pre-registered criteria are checked mechanically at the end: E-001 (P1-P8, AVX2 Poly1305), E-002 (Q1-Q7, gcc spills), E-003 (T1-T7, AVX2 tail path), E-004 (S1-S8, short messages)
E-005 (V1-V9, NEON keystream on ARM64)
or E-006 (W1-W8, NEON byte-table rotations, 8 blocks per pass, NEON Poly1305),
chosen by the `experiment` line of meta.csv (default E-001). Only the compilers present in the data are analysed.
"""
import csv, glob, gzip, math, os, re, statistics, sys
from collections import defaultdict

D = sys.argv[1]
OUT = []
def w(s=''): OUT.append(s)

def med_ci(xs, z=1.96):
    xs = sorted(xs); n = len(xs)
    if n < 6: return xs[0], xs[-1]
    j = max(0, int(math.floor(n / 2 - z * math.sqrt(n) / 2)) - 1)
    k = min(n - 1, int(math.ceil(n / 2 + z * math.sqrt(n) / 2)))
    return xs[j], xs[k]
def human(n):
    return f'{n >> 20} MiB' if n >= 1 << 20 else (f'{n >> 10} KiB' if n >= 1024 and n % 1024 == 0 else f'{n} B')

S = defaultdict(list)          # (build, lib, fam, op, size) -> [(run, round, ns, ghz)]
env = defaultdict(dict)
for path in sorted(glob.glob(os.path.join(D, 'speed-*.csv*'))):
    build = re.search(r'speed-(.+?)-run\d+', path).group(1)
    with (gzip.open if path.endswith('.gz') else open)(path, 'rt') as f:
        for row in csv.reader(f):
            if row[0] == 'env': env[build][row[1]] = ','.join(row[2:])
            elif row[0] == 'sample':
                run, rnd, impl, lib, fam, op, size, iters, ns, tk, g = row[1:]
                S[(build, lib, fam, op, int(size))].append((int(run), int(rnd), float(ns), float(g)))
sizes = sorted({k[4] for k in S})
CCS = [cc for cc in ['gcc', 'clang'] if any(k[0] == f'{cc}-new' for k in S)]

def stat(key):
    ns = [s[2] for s in S[key]]
    lo, hi = med_ci(ns)
    g = statistics.median(s[3] for s in S[key])
    return dict(n=len(ns), med=statistics.median(ns), lo=lo, hi=hi, ghz=g)
def speedup(cc, lib, fam, op, size):
    o, n = stat((f'{cc}-old', lib, fam, op, size)), stat((f'{cc}-new', lib, fam, op, size))
    return o['med'] / n['med'], o['lo'] / n['hi'], o['hi'] / n['lo'], o, n
def paired(build, a, b, size):
    A = {(s[0], s[1]): s[2] for s in S[(build,) + a + (size,)]}
    B = {(s[0], s[1]): s[2] for s in S[(build,) + b + (size,)]}
    r = [A[k] / B[k] for k in A if k in B]
    lo, hi = med_ci(r)
    return statistics.median(r), lo, hi, len(r)

meta = {}
if os.path.exists(os.path.join(D, 'meta.csv')):
    for row in csv.reader(open(os.path.join(D, 'meta.csv'))): meta[row[0]] = ','.join(row[1:])
EXP = meta.get('experiment', 'E-001')
w(f'# Before/after: {meta.get("title", "AVX2 Poly1305")} ({os.path.basename(D.rstrip("/"))})')
w()
for k in ['date', 'date_end', 'git_new', 'git_old', 'runs', 'rounds', 'batch_ms', 'loadavg_start', 'loadavg_end']:
    if k in meta: w(f'- {k}: `{meta[k]}`')
for b in sorted(env): w(f'- {b}: {env[b].get("cflags", "")}; core clock median {statistics.median(s[3] for k, v in S.items() if k[0] == b for s in v):.3f} GHz')
checks = {}
for p in glob.glob(os.path.join(D, 'check-*.csv')):
    checks[os.path.basename(p)] = 'check,total_failures,0' in open(p).read().splitlines()
w(f'- correctness gate (`kci_perf check`): ' + ', '.join(f'{k}: {"pass" if v else "FAIL"}' for k, v in sorted(checks.items())))
w()

OPS = [('kci', 'KCI-20-Poly1305', 'aead-enc'), ('kci', 'KCI-20-Poly1305', 'aead-dec'),
       ('kci-engine', 'ChaCha20-Poly1305', 'aead-enc'), ('kci-engine', 'ChaCha20-Poly1305', 'aead-dec'),
       ('kci', 'KCI-20', 'stream'), ('openssl', 'ChaCha20-Poly1305', 'aead-enc'), ('libsodium', 'ChaCha20-Poly1305', 'aead-enc'),
       ('openssl', 'AES-256-GCM', 'aead-enc')]
R = {}
OPS = [o for o in OPS if all(S.get((f'{cc}-{v}',) + o + (sz,)) for cc in CCS for v in ('old', 'new') for sz in sizes)]  # what this machine has
for cc in CCS:
    w(f'## {cc}: speed-up old/new (time ratio; > 1 = new is faster), 95 % conservative interval')
    w()
    w('| Op | ' + ' | '.join(human(s) for s in sizes) + ' |')
    w('|---|' + '---|' * len(sizes))
    for o in OPS:
        cells = []
        for s in sizes:
            r, lo, hi, _, _ = speedup(cc, *o, s); R[(cc,) + o + (s,)] = (r, lo, hi)
            cells.append(f'{r:.3f} [{lo:.3f}, {hi:.3f}]')
        w(f'| {o[0]} {o[1]} {o[2]} | ' + ' | '.join(cells) + ' |')
    w()
    w(f'### {cc}: throughput, MB/s and core cycles/byte (median)')
    w()
    w('| Op | build | 64 B | 1500 B | 16 KiB | 1 MiB | cpb at 1 MiB |')
    w('|---|---|---|---|---|---|---|')
    for o in [o for o in OPS[:4] + [('openssl', 'ChaCha20-Poly1305', 'aead-enc')] if o in OPS]:
        for v in ['old', 'new']:
            st = {s: stat((f'{cc}-{v}',) + o + (s,)) for s in [64, 1500, 16384, 1 << 20]}
            m = st[1 << 20]
            w(f'| {o[0]} {o[1]} {o[2]} | {v} | ' + ' | '.join(f'{s / st[s]["med"] * 1e3:.0f}' for s in st) +
              f' | {m["med"] * m["ghz"] / (1 << 20):.2f} |')
    w()
    if ('openssl', 'ChaCha20-Poly1305', 'aead-enc') not in OPS: continue
    w(f'### {cc}: KCI AEAD / OpenSSL ChaCha20-Poly1305 time, paired per round (same process)')
    w()
    w('| build | ' + ' | '.join(human(s) for s in sizes) + ' |')
    w('|---|' + '---|' * len(sizes))
    for v in ['old', 'new']:
        cells = []
        for s in sizes:
            m, lo, hi, n = paired(f'{cc}-{v}', ('kci', 'KCI-20-Poly1305', 'aead-enc'), ('openssl', 'ChaCha20-Poly1305', 'aead-enc'), s)
            R[(cc, v, 'vs-openssl', s)] = (m, lo, hi)
            cells.append(f'{m:.3f} [{lo:.3f}, {hi:.3f}]')
        w(f'| {v} | ' + ' | '.join(cells) + ' |')
    w()

CT = {}
for p in sorted(glob.glob(os.path.join(D, 'ct-*.csv'))):
    for row in csv.reader(open(p)):
        if row[0] == 'ct': CT.setdefault(row[1], []).append((float(row[3]), float(row[4]) + float(row[5]), float(row[8])))
if CT:
    w('## Constant time (dudect, Welch t by crop percentile)')
    w()
    w('| target | n | ' + ' | '.join(f'crop {c:.3f}' for c, _, _ in next(iter(CT.values()))) + ' | max abs t |')
    w('|---|---|' + '---|' * (len(next(iter(CT.values()))) + 1))
    for t, rows in CT.items():
        w(f'| {t} | {rows[0][1]:.0f} | ' + ' | '.join(f'{x[2]:.2f}' for x in rows) + f' | {max(abs(x[2]) for x in rows):.2f} |')
    w()

# ---- pre-registered criteria
M = 1 << 20
def verdict(ok): return '**pass**' if ok else '**FAIL**'
def ct_checks(tag):
    if not CT: return
    for t in [t for t in CT if t != 'memcmp']:
        if True:
            m = max(abs(x[2]) for x in CT[t]); w(f'- {tag} {t}: max |t| = {m:.2f}; needs < 4.5: {verdict(m < 4.5)}')
    if 'memcmp' in CT:
        m = max(abs(x[2]) for x in CT['memcmp']); w(f'- {tag} control memcmp: max |t| = {m:.1f}; must be > 10: {verdict(m > 10)}')
def unchanged(r): return (r[1] <= 1 <= r[2]) or (0.97 <= r[1] and r[2] <= 1.03)
def controls(tag, cc, stream_is_control=True):
    for o in [o for o in ([('kci', 'KCI-20', 'stream')] if stream_is_control else []) + [('openssl', 'ChaCha20-Poly1305', 'aead-enc'), ('libsodium', 'ChaCha20-Poly1305', 'aead-enc')] if o in OPS]:
        bad = [(s, R[(cc,) + o + (s,)][0]) for s in sizes if not 0.97 <= R[(cc,) + o + (s,)][0] <= 1.03]
        w(f'- {tag} {cc}: control {o[0]} {o[1]} {o[2]}: ratios outside 0.97-1.03 at {len(bad)} of {len(sizes)} sizes '
          + (', '.join(f'{human(s)} {x:.3f}' for s, x in bad) if bad else '') + f': {verdict(not bad)}')
if EXP != 'none':
    w(f'## Pre-registered criteria ({EXP})')
    w()
if EXP == 'E-001':
  for cc in CCS:
      r = R[(cc, 'kci', 'KCI-20-Poly1305', 'aead-enc', M)]
      w(f'- P1 {cc}: enc 1 MiB speed-up {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; needs >= 1.5 and lower bound > 1.4: {verdict(r[0] >= 1.5 and r[1] > 1.4)}')
      r = R[(cc, 'kci', 'KCI-20-Poly1305', 'aead-dec', M)]
      w(f'- P2 {cc}: dec 1 MiB speed-up {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]: {verdict(r[0] >= 1.5 and r[1] > 1.4)}')
      r = R[(cc, 'kci-engine', 'ChaCha20-Poly1305', 'aead-enc', M)]
      w(f'- P3 {cc}: ChaCha20-Poly1305 on KCI engine 1 MiB speed-up {r[0]:.3f}: {verdict(r[0] >= 1.5)}')
      r = R[(cc, 'kci', 'KCI-20-Poly1305', 'aead-enc', 1500)]
      w(f'- P4 {cc}: enc 1500 B speed-up {r[0]:.3f}; predicted 1.2-1.7: {verdict(1.2 <= r[0] <= 1.7)}')
      for s in [16, 64]:
          r = R[(cc, 'kci', 'KCI-20-Poly1305', 'aead-enc', s)]
          w(f'- P5 {cc}: enc {s} B ratio {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]: {verdict((r[1] <= 1 <= r[2]) or (0.97 <= r[1] and r[2] <= 1.03))}')
      for o in [('kci', 'KCI-20', 'stream'), ('openssl', 'ChaCha20-Poly1305', 'aead-enc'), ('libsodium', 'ChaCha20-Poly1305', 'aead-enc')]:
          bad = [(s, R[(cc,) + o + (s,)][0]) for s in sizes if not 0.97 <= R[(cc,) + o + (s,)][0] <= 1.03]
          w(f'- P6 {cc}: control {o[0]} {o[1]} {o[2]}: ratios outside 0.97-1.03 at {len(bad)} of {len(sizes)} sizes '
            + (', '.join(f'{human(s)} {x:.3f}' for s, x in bad) if bad else '') + f': {verdict(not bad)}')
      r = R[(cc, 'new', 'vs-openssl', M)]; r0 = R[(cc, 'old', 'vs-openssl', M)]
      w(f'- P7 {cc}: KCI/OpenSSL time at 1 MiB {r0[0]:.3f} -> {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; predicted 1.0-1.3: {verdict(1.0 <= r[0] <= 1.3)}')
  ct_checks('P8')
elif EXP == 'E-002':
  # registered 2026-12-07 before the run (vault: Performance-Notes, E-002)
  for cc in CCS:
    if cc == 'gcc':
      for op, q in [('aead-enc', 'Q1'), ('aead-dec', 'Q2')]:
        r = R[(cc, 'kci', 'KCI-20-Poly1305', op, M)]
        w(f'- {q} gcc: {op} 1 MiB speed-up {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; needs lower bound > 1.00 (predicted 1.04-1.15): '
          f'{verdict(r[1] > 1.0)} (prediction {"met" if 1.04 <= r[0] <= 1.15 else "missed"})')
      r = R[(cc, 'kci', 'KCI-20-Poly1305', 'aead-enc', 256)]
      w(f'- Q3 gcc: enc 256 B speed-up {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; needs lower bound >= 0.99: {verdict(r[1] >= 0.99)}')
      for s in [16, 64]:
        r = R[(cc, 'kci', 'KCI-20-Poly1305', 'aead-enc', s)]
        w(f'- Q4 gcc: enc {s} B ratio {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]: {verdict(unchanged(r))}')
    else:
      r = R[(cc, 'kci', 'KCI-20-Poly1305', 'aead-enc', M)]
      w(f'- Q7 {cc}: enc 1 MiB ratio {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; needs 0.97-1.03: {verdict(0.97 <= r[0] <= 1.03)}')
    controls('Q5', cc)
  ct_checks('Q6')
elif EXP == 'E-003':
  # registered 2026-12-07 before the run, after a pilot microbenchmark of kci_stream_xor (vault: Performance-Notes, E-003)
  def at_least(tag, cc, o, size, lo_min, pred):
    r = R[(cc,) + o + (size,)]
    w(f'- {tag} {cc}: {o[1]} {o[2]} {human(size)} speed-up {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; needs lower bound >= {lo_min} '
      f'(predicted {pred[0]}-{pred[1]}): {verdict(r[1] >= lo_min)} (prediction {"met" if pred[0] <= r[0] <= pred[1] else "missed"})')
  ST, AE = ('kci', 'KCI-20', 'stream'), ('kci', 'KCI-20-Poly1305', 'aead-enc')
  for cc in CCS:
    at_least('T1', cc, ST, 1500, 3.0, (3.5, 5.5))
    at_least('T2', cc, ST, 256, 2.0, (2.0, 3.0))
    at_least('T2', cc, ST, 1024, 2.0, (2.5, 3.5))
    at_least('T3', cc, AE, 1500, 1.5, (1.8, 3.0))
    at_least('T3', cc, AE, 256, 1.2, (1.3, 2.0))
    for o in [ST, AE]:
      for s in [16, 64]:
        r = R[(cc,) + o + (s,)]
        w(f'- T4 {cc}: {o[1]} {o[2]} {s} B ratio {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]: {verdict(unchanged(r))}')
    for o in [ST, AE]:
      bad = [(s, R[(cc,) + o + (s,)][1]) for s in sizes if s >= 65536 and R[(cc,) + o + (s,)][1] < 0.97]
      w(f'- T5 {cc}: {o[1]} {o[2]} >= 64 KiB, lower bound >= 0.97 (no regression): ' +
        (', '.join(f'{human(s)} {x:.3f}' for s, x in bad) if bad else 'all') + f': {verdict(not bad)}')
    # Corrected after the run: E-003 changes the KCI stream itself, so it is not a control here. The first analysis reused the
    # E-002 control set and reported T6 FAIL on the stream's own speed-ups; OpenSSL and libsodium were within 0.97-1.03 either way.
    controls('T6', cc, stream_is_control=False)
    w(f'- T6 note: corrected after the run; the first analysis also counted the KCI stream (the treatment) as a control and failed on it')
  ct_checks('T7')
elif EXP == 'E-004':
  # registered 2026-12-07 before the run, after a pilot cycle count of the 16/64-byte AEAD (vault: Performance-Notes, E-004)
  def at_least(tag, cc, o, size, lo_min, pred):
    r = R[(cc,) + o + (size,)]
    w(f'- {tag} {cc}: {o[1]} {o[2]} {human(size)} speed-up {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; needs lower bound >= {lo_min} '
      f'(predicted {pred[0]}-{pred[1]}): {verdict(r[1] >= lo_min)} (prediction {"met" if pred[0] <= r[0] <= pred[1] else "missed"})')
  ST, AE, AD = ('kci', 'KCI-20', 'stream'), ('kci', 'KCI-20-Poly1305', 'aead-enc'), ('kci', 'KCI-20-Poly1305', 'aead-dec')
  for cc in CCS:
    at_least('S1', cc, AE, 16, 1.4, (1.6, 2.2))
    at_least('S1', cc, AE, 64, 1.4, (1.6, 2.2))
    at_least('S2', cc, AD, 16, 1.3, (1.5, 2.2))
    at_least('S3', cc, AE, 256, 1.15, (1.3, 1.6))
    at_least('S4', cc, ST, 16, 1.1, (1.2, 1.35))
    at_least('S4', cc, ST, 64, 1.1, (1.2, 1.35))
    at_least('S5', cc, AE, 1024, 1.0, (1.02, 1.10))
    for o in [ST, AE]:
      bad = [(s, R[(cc,) + o + (s,)][1]) for s in sizes if s >= 65536 and R[(cc,) + o + (s,)][1] < 0.97]
      w(f'- S6 {cc}: {o[1]} {o[2]} >= 64 KiB, lower bound >= 0.97 (no regression): ' +
        (', '.join(f'{human(s)} {x:.3f}' for s, x in bad) if bad else 'all') + f': {verdict(not bad)}')
    controls('S7', cc, stream_is_control=False)
  ct_checks('S8')
elif EXP == 'E-005':
  # registered 2026-12-07 before the run, after the ARM64 pilot (ci-arm64-pilot) and the per-path thresholds that followed it
  # (vault: Performance-Notes, E-005). Predictions are per compiler: (gcc, clang).
  def at_least(tag, cc, o, size, lo_min, pred):
    p = pred[0] if cc == 'gcc' else pred[1]
    r = R[(cc,) + o + (size,)]
    w(f'- {tag} {cc}: {o[1]} {o[2]} {human(size)} speed-up {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; needs lower bound >= {lo_min} '
      f'(predicted {p[0]}-{p[1]}): {verdict(r[1] >= lo_min)} (prediction {"met" if p[0] <= r[0] <= p[1] else "missed"})')
  ST, AE, AD = ('kci', 'KCI-20', 'stream'), ('kci', 'KCI-20-Poly1305', 'aead-enc'), ('kci', 'KCI-20-Poly1305', 'aead-dec')
  NOREG = ((0.98, 1.02), (0.98, 1.02))
  for cc in CCS:
    at_least('V1', cc, AE, 16, 0.97, NOREG)
    at_least('V1', cc, AE, 64, 0.97, NOREG)
    at_least('V1', cc, AD, 16, 0.97, NOREG)
    r = R[(cc,) + ST + (64,)]
    w(f'- V2 {cc}: KCI-20 stream 64 B ratio {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}] (scalar in both): {verdict(unchanged(r))}')
    at_least('V3', cc, ST, 256, 1.25, ((1.6, 1.8), (1.3, 1.45)))
    at_least('V4', cc, AE, 256, 1.05, ((1.25, 1.45), (1.10, 1.25)))
    at_least('V5', cc, AE, 1024, 1.15, ((1.4, 1.55), (1.2, 1.32)))
    at_least('V5', cc, AE, 1500, 1.15, ((1.4, 1.55), (1.2, 1.32)))
    at_least('V6', cc, AE, M, 1.2, ((1.45, 1.6), (1.22, 1.35)))
    at_least('V6', cc, ST, M, 1.25, ((1.65, 1.8), (1.3, 1.45)))
    for o in [ST, AE]:
      bad = [(s, R[(cc,) + o + (s,)][1]) for s in sizes if s >= 256 and R[(cc,) + o + (s,)][1] < 1.0]
      w(f'- V7 {cc}: {o[1]} {o[2]} >= 256 B, lower bound >= 1.0: ' +
        (', '.join(f'{human(s)} {x:.3f}' for s, x in bad) if bad else 'all') + f': {verdict(not bad)}')
    controls('V8', cc, stream_is_control=False)
  ct_checks('V9')
elif EXP == 'E-006':
  # registered 2026-12-07 before the run, after two pilots (pilot-neon8-a: 8 blocks per pass, pilot-neon8-b: 4 per pass) on the same
  # code (vault: Performance-Notes, E-006). Old = main with the first NEON kernel. Predictions are per compiler: (gcc, clang).
  def at_least(tag, cc, o, size, lo_min, pred):
    p = pred[0] if cc == 'gcc' else pred[1]
    r = R[(cc,) + o + (size,)]
    w(f'- {tag} {cc}: {o[1]} {o[2]} {human(size)} speed-up {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}]; needs lower bound >= {lo_min} '
      f'(predicted {p[0]}-{p[1]}): {verdict(r[1] >= lo_min)} (prediction {"met" if p[0] <= r[0] <= p[1] else "missed"})')
  ST, AE, AD = ('kci', 'KCI-20', 'stream'), ('kci', 'KCI-20-Poly1305', 'aead-enc'), ('kci', 'KCI-20-Poly1305', 'aead-dec')
  NOREG = ((0.98, 1.02), (0.98, 1.02))
  for cc in CCS:
    at_least('W1', cc, AE, 16, 0.97, NOREG)
    at_least('W1', cc, AE, 64, 0.97, NOREG)
    at_least('W2', cc, ST, 256, 1.08, ((1.12, 1.17), (1.17, 1.22)))
    at_least('W3', cc, ST, M, 1.15, ((1.20, 1.26), (1.22, 1.28)))
    at_least('W4', cc, AE, 1024, 1.12, ((1.19, 1.25), (1.18, 1.23)))
    at_least('W5', cc, AE, M, 1.2, ((1.26, 1.33), (1.23, 1.29)))
    at_least('W5', cc, AD, M, 1.2, ((1.26, 1.33), (1.23, 1.29)))
    for o in [ST, AE]:
      bad = [(s, R[(cc,) + o + (s,)][1]) for s in sizes if s >= 256 and R[(cc,) + o + (s,)][1] < 1.0]
      w(f'- W6 {cc}: {o[1]} {o[2]} >= 256 B, lower bound >= 1.0: ' +
        (', '.join(f'{human(s)} {x:.3f}' for s, x in bad) if bad else 'all') + f': {verdict(not bad)}')
    controls('W7', cc, stream_is_control=False)
  ct_checks('W8')
w()
open(os.path.join(D, 'summary.md'), 'w').write('\n'.join(OUT) + '\n')
print('\n'.join(OUT))
