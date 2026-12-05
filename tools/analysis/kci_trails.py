#!/usr/bin/env python3
"""SAT search for optimal XOR-differential trails of the KCI-20 permutation (spec §12 item 1, D-026, D-032).

Model (standard for ARX, as in Mouha-Preneel for Salsa20):
  * modular addition z = x + y with XOR differences (a, b, g): Lipmaa-Moriai.
      valid  <=> bit 0: a0^b0^g0 = 0, and for i >= 1: if a[i-1] = b[i-1] = g[i-1] then a[i]^b[i]^g[i] = b[i-1]
      weight  =  #{ i in 0..n-2 : not (a[i] = b[i] = g[i]) },   DP = 2^-weight
  * XOR: linear; rotation: renaming bits. Round constants are XORed in, so they do not change differences.
  * Additions are treated as independent (the usual Markov assumption), so a trail weight is a model bound,
    which the `check` command tests against the real rounds by sampling.

The trail covers the permutation only (no feed-forward). Rounds alternate column/diagonal starting with a column round,
exactly as in `tools/kci_ref.py`. A "deck" is a list of loops played on rounds 0, 1, 2, ...

Usage (from the repo root, with the project venv: `.venv/bin/python -I tools/analysis/kci_trails.py ...`):
  selftest                         exhaustive Lipmaa-Moriai check on small words + sampled trail checks
  best ROUNDS DECK [--input full|nonce] [--max W] [--timeout S] [--start W] [--check]
                                   minimum trail weight; DECK = chacha | v03:LOOPS | LOOPS (e.g. 3 or 3,3,7; cycled)
  table ROUNDS [DECK ...] [--input ...] [--timeout S] [--jobs N] [--check]
                                   the same for several decks in parallel (default: ChaCha and each v0.4 loop on every round)
  --input nonce limits the input difference to the counter and nonce words (S12-S15), all an attacker controls.
"""
import argparse, os, random, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import kci_ref  # noqa: E402

from pysat.card import ITotalizer  # noqa: E402
from pysat.formula import IDPool  # noqa: E402
from pysat.solvers import Solver  # noqa: E402

SOLVER = 'cadical195'
CHACHA_ROT = (16, 12, 8, 7)
COLUMN = [(0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15)]
DIAGONAL = [(0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)]


class Model:
    def __init__(self, n=32):
        self.n = n
        self.pool = IDPool()
        self.clauses = []
        self.weights = []          # all weight variables
        self.round_weights = []    # weight variables per round
        self.adds = []             # (x, y, z) words of each addition, for trail extraction

    def word(self):
        return [self.pool.id() for _ in range(self.n)]

    def rotl(self, w, r):
        r %= self.n
        return [w[(i - r) % self.n] for i in range(self.n)]

    def xor(self, x, y):
        z = self.word()
        for a, b, c in zip(x, y, z):
            self.clauses += [[-a, -b, -c], [a, b, -c], [a, -b, c], [-a, b, c]]
        return z

    def add(self, x, y):
        z, n = self.word(), self.n
        # bit 0: x0 ^ y0 ^ z0 = 0
        a, b, c = x[0], y[0], z[0]
        self.clauses += [[-a, -b, -c], [a, b, -c], [a, -b, c], [-a, b, c]]
        ws = []
        for i in range(n - 1):
            w = self.pool.id()
            a, b, c = x[i], y[i], z[i]
            # w <-> not (a = b = c)
            self.clauses += [[w, -a, b], [w, a, -b], [w, -b, c], [w, b, -c],
                             [-w, a, b, c], [-w, -a, -b, -c]]
            # not w -> x[i+1] ^ y[i+1] ^ z[i+1] ^ y[i] = 0
            v = (x[i + 1], y[i + 1], z[i + 1], y[i])
            for m in range(16):
                bits = [(m >> k) & 1 for k in range(4)]
                if sum(bits) % 2 == 1:   # forbid odd-parity assignments
                    self.clauses.append([w] + [(-v[k] if bits[k] else v[k]) for k in range(4)])
            ws.append(w)
        self.weights += ws
        self.adds.append((x, y, z))
        return z, ws

    def quarter(self, S, idx, rho):
        ia, ib, ic, id_ = idx
        a, b, c, d = S[ia], S[ib], S[ic], S[id_]
        ws = []
        a, w = self.add(a, b); ws += w; d = self.rotl(self.xor(d, a), rho[0])
        c, w = self.add(c, d); ws += w; b = self.rotl(self.xor(b, c), rho[1])
        a, w = self.add(a, b); ws += w; d = self.rotl(self.xor(d, a), rho[2])
        c, w = self.add(c, d); ws += w; b = self.rotl(self.xor(b, c), rho[3])
        S[ia], S[ib], S[ic], S[id_] = a, b, c, d
        return ws

    def rounds(self, S, rots):
        states = [list(S)]
        for r, rho in enumerate(rots):
            ws = []
            for idx in (COLUMN if r % 2 == 0 else DIAGONAL):
                ws += self.quarter(S, idx, rho)
            self.round_weights.append(ws)
            states.append(list(S))
        return states


def parse_deck(spec, rounds):
    if spec == 'chacha':
        return [CHACHA_ROT] * rounds, 'ChaCha'
    table = kci_ref.FROZEN
    if spec.startswith('v03:'):
        table, spec = kci_ref.FROZEN_V03, spec[4:]
    loops = [int(t) for t in spec.split(',')]
    deck = [loops[r % len(loops)] for r in range(rounds)]
    return [table[s] for s in deck], 'deck ' + ','.join(map(str, deck))


def build(rots, input_mode, n=32):
    m = Model(n)
    S0 = [m.word() for _ in range(16)]
    if input_mode == 'nonce':      # attacker controls only counter + nonce (row 3)
        for w in S0[:12]:
            m.clauses += [[-v] for v in w]
        m.clauses.append([v for w in S0[12:] for v in w])
    else:
        m.clauses.append([v for w in S0 for v in w])
    states = m.rounds(list(S0), rots)
    return m, states


def best_trail(rots, input_mode='full', max_w=None, start_w=0, log=True, progress=None, search='up'):
    """Minimum trail weight. search='up' tests W = start, start+1, ... (each UNSAT proves a lower bound; the first SAT
    is optimal); search='bisect' first finds any trail and bisects between the bounds. 'up' is much faster when the
    unbounded first trail is very heavy (the nonce-only input), 'bisect' gives an upper bound early.
    Returns (weight or None, proven lower bound, best trail found or None, seconds); weight is None only if max_w stopped it.
    progress(kind, value) is called with ('lb', bound) after each UNSAT and ('ub', (weight, trail)) after each SAT.
    CaDiCaL cannot be interrupted, so time limits are applied by running this in a child process (run_cases)."""
    t0 = time.time()
    m, states = build(rots, input_mode)
    # The counter only needs to count up to the bound being tested + 1; a small counter keeps the UNSAT proofs fast.
    tot = ITotalizer(lits=m.weights, ubound=start_w + 1, top_id=m.pool.top)

    def extract(model):
        model = set(l for l in model if l > 0)
        val = lambda w: sum(1 << i for i, v in enumerate(w) if v in model)
        return {'states': [[val(w) for w in st] for st in states],
                'round_weights': [sum(1 for v in ws if v in model) for ws in m.round_weights]}

    def at_most(s, W):
        if W + 1 > tot.ubound:
            n_old = len(tot.cnf.clauses)
            tot.increase(ubound=W + 1)
            s.append_formula(tot.cnf.clauses[n_old:])
        t1 = time.time()
        r = s.solve(assumptions=[-tot.rhs[W]])
        if log:
            print(f'    W <= {W:3d}: {"SAT" if r else "UNSAT"} ({time.time() - t1:.1f} s)', flush=True)
        return r

    if search == 'up':
        with Solver(name=SOLVER, bootstrap_with=m.clauses + tot.cnf.clauses) as s:
            W = start_w
            while max_w is None or W <= max_w:
                if at_most(s, W):
                    best = extract(s.get_model())
                    w = sum(best['round_weights'])
                    if progress:
                        progress('ub', (w, best))
                    return w, w, best, time.time() - t0
                W += 1
                if progress:
                    progress('lb', W)
            return None, W, None, time.time() - t0

    with Solver(name=SOLVER, bootstrap_with=m.clauses + tot.cnf.clauses) as s:
        lo, best = start_w, None
        r = s.solve()                        # any trail: first upper bound
        assert r, 'a nonzero input difference always has a trail'
        best = extract(s.get_model())
        ub = sum(best['round_weights'])
        if progress:
            progress('ub', (ub, best))
        while lo < ub:
            mid = (lo + ub - 1) // 2         # test: weight <= mid
            if max_w is not None and mid > max_w:
                return None, lo, best, time.time() - t0
            if at_most(s, mid):
                best = extract(s.get_model())
                ub = sum(best['round_weights'])
                if progress:
                    progress('ub', (ub, best))
            else:
                lo = mid + 1
                if progress:
                    progress('lb', lo)
        return ub, ub, best, time.time() - t0


def _worker(key, rots, input_mode, max_w, start_w, search, q):
    res = best_trail(rots, input_mode, max_w, start_w, log=False, progress=lambda kind, v: q.put((key, kind, v)), search=search)
    q.put((key, 'done', res))


def run_cases(cases, input_mode, max_w=None, timeout=None, jobs=None, start_w=0, on_event=None, search="up"):
    """Solve cases [(key, rots)] in parallel child processes, each with its own time limit (seconds).
    Returns {key: (weight or None, proven lower bound, best trail found or None, seconds, timed_out)}.
    When a case times out, its best trail's weight is an upper bound and the lower bound is proven."""
    import multiprocessing as mp
    import queue as _queue
    ctx = mp.get_context('fork')
    q = ctx.Queue()
    jobs = jobs or os.cpu_count() or 1
    pending, running, results, lbs, bests = list(cases), {}, {}, {}, {}
    while pending or running:
        while pending and len(running) < jobs:
            key, rots = pending.pop(0)
            p = ctx.Process(target=_worker, args=(key, rots, input_mode, max_w, start_w, search, q), daemon=True)
            p.start()
            running[key] = (p, time.time())
            lbs[key], bests[key] = start_w, None
        try:
            key, kind, val = q.get(timeout=0.5)
            if kind == 'lb':
                lbs[key] = val
            elif kind == 'ub':
                bests[key] = val[1]
            elif key in running:
                p, _ = running.pop(key)
                p.join()
                results[key] = (*val, False)
            if on_event:
                on_event(key, kind, results[key] if kind == 'done' else val)
        except _queue.Empty:
            pass
        now = time.time()
        for key, (p, t0) in list(running.items()):
            if timeout and now - t0 > timeout:
                p.kill(); p.join()
                running.pop(key)
                results[key] = (None, lbs[key], bests[key], now - t0, True)
                if on_event:
                    on_event(key, 'timeout', results[key])
    return results


def sample_trail(rots, trail, samples, seed=1):
    """Fraction of random states whose pair follows the trail's input -> output difference over len(rots) rounds."""
    rng = random.Random(seed)
    din, dout = trail['states'][0], trail['states'][-1]
    rcs = [kci_ref.rc(r, 0) for r in range(len(rots))]   # constants do not affect XOR differences
    hits = 0
    for _ in range(samples):
        x = [rng.getrandbits(32) for _ in range(16)]
        y = [a ^ b for a, b in zip(x, din)]
        px, py = kci_ref.perm(x, rots, rcs), kci_ref.perm(y, rots, rcs)
        hits += all((a ^ b) == d for a, b, d in zip(px, py, dout))
    return hits / samples


def fmt_state(st):
    return ' '.join(f'{w:08x}' for w in st)


def cmd_selftest(_):
    # 1. Lipmaa-Moriai encoding against exhaustive DP on n-bit words
    for n in (3, 4, 5):
        mask, bad = (1 << n) - 1, 0
        for a in range(1 << n):
            for b in range(1 << n):
                counts = [0] * (1 << n)
                for x in range(1 << n):
                    for y in range(1 << n):
                        counts[(((x ^ a) + (y ^ b)) & mask) ^ ((x + y) & mask)] += 1
                for g in range(1 << n):
                    m = Model(n)
                    X, Y = m.word(), m.word()
                    Z, ws = m.add(X, Y)
                    for w, val in ((X, a), (Y, b), (Z, g)):
                        m.clauses += [[v if (val >> i) & 1 else -v] for i, v in enumerate(w)]
                    with Solver(name=SOLVER, bootstrap_with=m.clauses) as s:
                        sat = s.solve()
                        weight = sum(1 for v in ws if v in set(s.get_model())) if sat else None
                    dp = counts[g] / (1 << (2 * n))
                    exp_ok = dp > 0
                    if sat != exp_ok or (sat and 2.0 ** -weight != dp):
                        bad += 1
        print(f'LM encoding, n = {n}: {bad} mismatches out of {1 << (3 * n)}')
        if bad:
            return 1
    # 2. sampled trails on the real rounds (1 and 2 rounds, ChaCha and every v0.4 loop)
    fails = 0
    for rounds in (1, 2):
        for spec in ['chacha'] + [str(s) for s in range(8)]:
            rots, name = parse_deck(spec, rounds)
            w, _, trail, _ = best_trail(rots, 'full', log=False)
            if w is None or w > 11:
                print(f'{rounds} round(s), {name}: weight {w}, too heavy to sample, skipped')
                continue
            N = max(4096, 1 << (w + 8))
            p = sample_trail(rots, trail, N)
            ok = p >= 0.5 * 2.0 ** -w
            fails += not ok
            print(f'{rounds} round(s), {name}: model weight {w} (2^-{w} = {2.0 ** -w:.3g}), sampled {p:.3g} over {N}  {"ok" if ok else "FAIL"}')
    print('selftest', 'FAILED' if fails else 'OK')
    return 1 if fails else 0


def check_line(rots, w, trail):
    if w > 11:
        print(f'    (weight {w}: too heavy to sample)')
        return True
    N = max(4096, 1 << (w + 8))
    p = sample_trail(rots, trail, N)
    ok = p >= 0.5 * 2.0 ** -w
    print(f'    sampled on the real rounds: {p:.3g} over {N} (model 2^-{w} = {2.0 ** -w:.3g})  {"ok" if ok else "FAIL"}', flush=True)
    return ok


def cmd_best(args):
    rots, name = parse_deck(args.deck, args.rounds)
    print(f'{args.rounds} round(s), {name}, input {args.input}, rotations {rots}', flush=True)

    def ev(key, kind, val):
        if kind == 'lb':
            print(f'    weight >= {val} proven', flush=True)
        elif kind == 'ub':
            print(f'    trail of weight {val[0]} found', flush=True)
    w, lb, trail, sec, _ = run_cases([(0, rots)], args.input, args.max, args.timeout, 1, args.start, ev, args.search)[0]
    if w is None:
        ub = sum(trail['round_weights']) if trail else None
        print(f'  stopped after {sec:.0f} s: best weight is in {lb}..{ub} (lower bound proven, upper = best trail found)')
        if not trail:
            return 0
    else:
        print(f'  best weight {w} (probability 2^-{w}), per round {trail["round_weights"]}, {sec:.1f} s')
    for r, st in enumerate(trail['states']):
        print(f'  in round {r}: {fmt_state(st)}' if r < args.rounds else f'  output    : {fmt_state(st)}')
    if args.check:
        check_line(rots, sum(trail['round_weights']), trail)
    return 0


def cmd_table(args):
    specs = args.decks or ['chacha'] + [str(s) for s in range(8)]
    cases = {spec: parse_deck(spec, args.rounds) for spec in specs}
    print(f'{args.rounds} round(s), input {args.input}, time limit {args.timeout} s per case, {len(cases)} cases', flush=True)

    def ev(spec, kind, res):
        if kind not in ('done', 'timeout'):
            return
        rots, name = cases[spec]
        w, lb, trail, sec, _ = res
        ub = sum(trail['round_weights']) if trail else None
        if w is not None:
            out = f'{w:3d}       per round {trail["round_weights"]}'
        else:
            out = f'{lb:3d}..{ub!s:<4} (time limit; best trail per round {trail["round_weights"] if trail else "-"})'
        rot = str(rots[0]) if len(set(rots)) == 1 else 'mixed'
        print(f'  {name:<26} {rot:<16} {out}   {sec:.1f} s', flush=True)
        if args.check and trail:
            check_line(rots, ub, trail)
    run_cases([(spec, c[0]) for spec, c in cases.items()], args.input, args.max, args.timeout, args.jobs, 0, ev, args.search)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('selftest')
    for name in ('best', 'table'):
        p = sub.add_parser(name)
        p.add_argument('rounds', type=int)
        if name == 'best':
            p.add_argument('deck')
            p.add_argument('--start', type=int, default=0, help='first weight to try (a proven lower bound)')
        else:
            p.add_argument('decks', nargs='*', help='decks (default: chacha and each loop on every round)')
            p.add_argument('--jobs', type=int, default=None)
        p.add_argument('--input', choices=('full', 'nonce'), default='full')
        p.add_argument('--max', type=int, default=None, help='give up above this weight')
        p.add_argument('--search', choices=('up', 'bisect'), default='up', help='up: prove bounds W = 0, 1, ... (default); bisect: find a trail first')
        p.add_argument('--timeout', type=float, default=None, help='seconds per case')
        p.add_argument('--check', action='store_true', help='sample each trail found (weight <= 11) on the real rounds')
    args = ap.parse_args()
    return {'selftest': cmd_selftest, 'best': cmd_best, 'table': cmd_table}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())
