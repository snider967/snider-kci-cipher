#!/usr/bin/env python3
"""SAT search for optimal differential and linear trails of the KCI-20 permutation (spec §12 item 1, D-026, D-032).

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
  selftest                         exhaustive Lipmaa-Moriai and Wallen checks on small words + sampled trail checks
  --kind lin                       linear trails (Wallen) instead of differential; weight w means |correlation| 2^-w
  best ROUNDS DECK [--input full|nonce] [--max W] [--timeout S] [--start W] [--check]
                                   minimum trail weight; DECK = chacha | LOOPS (v0.6 table, e.g. 3 or 3,3,7; cycled)
                                   | v03:LOOPS | v04:LOOPS | d034:LOOPS | v05:LOOPS (older tables) | v06c:LOOPS (failed candidate) | v06d:LOOPS (= v0.6)
  table ROUNDS [DECK ...] [--input ...] [--timeout S] [--jobs N] [--check]
                                   the same for several decks in parallel (default: ChaCha and each loop of the v0.6 table,
                                   or of the --table one, on every round)
  --table TABLE                    the table a bare LOOPS deck is played on: one of the names above (v05, v06c, ...) or an explicit
                                   "a,b,c,d;..." (8 loops of 4 rotations, each 1..31; no rule of spec 4.3 is applied), for
                                   candidate tables. A deck with its own prefix (v05:LOOPS) keeps that table. `table` then names
                                   the table in its first line and each bare deck as "given deck ..."; `best` prints the deck's
                                   rotations. Keep one output file per table: the result lines carry the picks, not the table.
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

    def rounds(self, S, rots, first_round=0):
        states = [list(S)]
        for r, rho in enumerate(rots):
            ws = []
            for idx in (COLUMN if (first_round + r) % 2 == 0 else DIAGONAL):
                ws += self.quarter(S, idx, rho)
            self.round_weights.append(ws)
            states.append(list(S))
        return states


class LinModel(Model):
    """Linear trails: each state word carries a linear mask, propagated forward through the rounds.
    Addition z = x + y with output mask u and input masks v (on x), w (on y), u.z = v.x ^ w.y: Wallen's rule
        z*[n-1] = 0,  z*[i] = z*[i+1] ^ u[i+1] ^ v[i+1] ^ w[i+1]
        correlation != 0  <=>  for every i: z*[i] = 0 implies u[i] = v[i] = w[i];   |cor| = 2^-HW(z*)
    A word used twice (fork) splits its mask; XOR copies it; rotation rotates it. Trail correlation = 2^-(sum of weights)."""

    def add_lin(self, u, v, w):
        n, ws = self.n, []
        zs = [None] * n
        zs[n - 1] = None                                  # constant 0
        for i in range(n - 2, -1, -1):
            z = self.pool.id()
            prev = zs[i + 1]
            terms = [u[i + 1], v[i + 1], w[i + 1]] + ([prev] if prev is not None else [])
            # z = XOR(terms): forbid every assignment of (terms, z) with odd total parity
            vars_ = terms + [z]
            for m in range(1 << len(vars_)):
                bits = [(m >> k) & 1 for k in range(len(vars_))]
                if sum(bits) % 2 == 1:
                    self.clauses.append([(-vars_[k] if bits[k] else vars_[k]) for k in range(len(vars_))])
            zs[i] = z
            ws.append(z)
        for i in range(n):
            a, b, c = u[i], v[i], w[i]
            if zs[i] is None:      # z*[n-1] = 0: u = v = w at the top bit
                self.clauses += [[-a, b], [a, -b], [-a, c], [a, -c]]
            else:
                z = zs[i]
                self.clauses += [[z, -a, b], [z, a, -b], [z, -a, c], [z, a, -c]]
        self.weights += ws
        return ws

    def quarter(self, S, idx, rho):
        ia, ib, ic, id_ = idx
        a, b, c, d = S[ia], S[ib], S[ic], S[id_]
        ws = []

        def addstep(x, y):          # x = x + y; y is used again afterwards (fork)
            x2, wy = self.word(), self.word()
            ws.extend(self.add_lin(x2, x, wy))
            return x2, self.xor(y, wy)
        # x ^= y; x <<<= r   (masks: y's mask gains x's; x's mask is rotated)
        a, b = addstep(a, b); a = self.xor(a, d); d = self.rotl(d, rho[0])
        c, d = addstep(c, d); c = self.xor(c, b); b = self.rotl(b, rho[1])
        a, b = addstep(a, b); a = self.xor(a, d); d = self.rotl(d, rho[2])
        c, d = addstep(c, d); c = self.xor(c, b); b = self.rotl(b, rho[3])
        S[ia], S[ib], S[ic], S[id_] = a, b, c, d
        return ws


# Other rotation tables, for comparison: v0.3, v0.4, the intermediate D-034 table of Session 03, and v0.5 (the D-035 table, D-036;
# also under its old name d035). kci_ref.FROZEN is the current table (v0.6 = v06d).
OTHER_TABLES = {
    'v03': kci_ref.FROZEN_V03,
    'v04': kci_ref.FROZEN_V04,
    'd034': [(16, 3, 24, 27), (8, 11, 16, 25), (8, 5, 16, 10), (8, 13, 16, 2), (8, 10, 16, 1), (8, 3, 16, 30), (8, 4, 16, 25), (8, 12, 16, 1)],
    'd035': kci_ref.FROZEN_V05,
    'v05': kci_ref.FROZEN_V05,
    # v0.6 candidates: v06c from `kci_rotsearch retune3` (D-061, failed E-023); v06d from the v06d search (D-070), adopted as v0.6 (D-076).
    # Both stay as literals: tests/analysis/test_pnb_ci.py checks them against the frozen records.
    'v06c': [(8, 11, 16, 3), (8, 11, 16, 25), (8, 13, 16, 25), (8, 11, 16, 14), (8, 5, 16, 21), (8, 13, 16, 17), (8, 13, 16, 23), (8, 13, 16, 12)],
    'v06d': [(8, 11, 16, 3), (8, 25, 16, 25), (8, 13, 16, 10), (8, 11, 16, 14), (8, 5, 16, 21), (8, 13, 16, 17), (8, 13, 16, 23), (8, 13, 16, 31)],
}


class DeckError(ValueError):
    pass


def parse_table(spec):
    """--table: a name in OTHER_TABLES, or an explicit "a,b,c,d;..." of exactly 8 loops of 4 rotations, each 1..31 (the format of
    `kci_compare --table` and `kci_rotsearch verify-table`). Returns (table, label for the output); ValueError if it is neither."""
    if spec in OTHER_TABLES:
        return [tuple(q) for q in OTHER_TABLES[spec]], spec
    loops = spec.split(';')
    table = []
    for loop in loops:
        parts = loop.split(',')
        if len(parts) != 4 or not all(p.isascii() and p.isdigit() and 1 <= int(p) <= 31 for p in parts):
            table = None
            break
        table.append(tuple(int(p) for p in parts))
    if table is None or len(table) != 8:
        raise ValueError(f'table {spec!r}: expected one of {", ".join(sorted(OTHER_TABLES))} or a,b,c,d;... (8 loops of 4, each 1..31)')
    return table, 'given'


def parse_deck(spec, rounds, given=None):
    """chacha | LOOPS | v03:LOOPS | v04:LOOPS | d034:LOOPS | d035:LOOPS ... (LOOPS comma-separated, cycled over the rounds).
    A bare LOOPS deck is played on the current table (kci_ref.FROZEN = v0.6), or on `given` = (table, label) from --table."""
    if spec == 'chacha':
        return [CHACHA_ROT] * rounds, 'ChaCha'
    table, prefix = kci_ref.FROZEN, ''
    if ':' in spec:
        prefix, spec = spec.split(':', 1)
        table = OTHER_TABLES[prefix]
        prefix += ' '
    elif given is not None:
        table, prefix = given[0], given[1] + ' '
    loops = [int(t) for t in spec.split(',')]
    if not all(0 <= t <= 7 for t in loops):      # -1 used to play loop 7 under the name "deck -1"
        raise DeckError(f'deck {spec!r}: a loop is 0..7')
    deck = [loops[r % len(loops)] for r in range(rounds)]
    return [tuple(table[s]) for s in deck], prefix + 'deck ' + ','.join(map(str, deck))


def table_note(args):
    """', table ...' for the first output line of `table` when --table is given, so the file names the table measured."""
    if args.given is None:
        return ''
    return ', table ' + ';'.join(','.join(map(str, q)) for q in args.given[0])


def build(rots, input_mode, n=32, kind="diff", first_round=0):
    m = (LinModel if kind == "lin" else Model)(n)
    S0 = [m.word() for _ in range(16)]
    if input_mode == 'nonce':      # attacker controls only counter + nonce (row 3)
        for w in S0[:12]:
            m.clauses += [[-v] for v in w]
        m.clauses.append([v for w in S0[12:] for v in w])
    else:
        m.clauses.append([v for w in S0 for v in w])
    states = m.rounds(list(S0), rots, first_round)
    return m, states


_SPLIT_CACHE = {}


def split_bounds(rots, input_mode, kind, first_round=0, log=False):
    """Matsui-style bounds for an R-round search: for each split j, a proven lower bound on rounds [0, j) (same input
    setting) and on rounds [j, R) (any nonzero input: the difference/mask is nonzero after every round).
    Sub-searches use the same bounds recursively and are cached for the life of the process."""
    R = len(rots)
    pre, suf = {}, {}
    for j in range(1, R):
        pre[j] = _cached_best(tuple(rots[:j]), input_mode, kind, first_round, log)
        suf[j] = _cached_best(tuple(rots[j:]), 'full', kind, (first_round + j) % 2, log)
    return pre, suf


def _cached_best(rots, input_mode, kind, first_round, log):
    key = (rots, input_mode, kind, first_round % 2)
    if key not in _SPLIT_CACHE:
        w, _, _, sec = best_trail(list(rots), input_mode, log=False, kind=kind, first_round=first_round, matsui=True)
        if log:
            print(f'    sub-bound: {len(rots)} round(s) from {"column" if first_round % 2 == 0 else "diagonal"}, input {input_mode}: {w} ({sec:.1f} s)', flush=True)
        _SPLIT_CACHE[key] = w
    return _SPLIT_CACHE[key]


def best_trail(rots, input_mode='full', max_w=None, start_w=0, log=True, progress=None, search='up', kind='diff',
               first_round=0, matsui=False):
    """Minimum trail weight. search='up' tests W = start, start+1, ... (each UNSAT proves a lower bound; the first SAT
    is optimal); search='bisect' first finds any trail and bisects between the bounds. 'up' is much faster when the
    unbounded first trail is very heavy (the nonce-only input), 'bisect' gives an upper bound early.
    Returns (weight or None, proven lower bound, best trail found or None, seconds); weight is None only if max_w stopped it.
    progress(kind, value) is called with ('lb', bound) after each UNSAT and ('ub', (weight, trail)) after each SAT.
    CaDiCaL cannot be interrupted, so time limits are applied by running this in a child process (run_cases)."""
    t0 = time.time()
    m, states = build(rots, input_mode, kind=kind, first_round=first_round)
    pre = suf = {}
    if matsui and search == 'up' and len(rots) > 1:
        pre, suf = split_bounds(rots, input_mode, kind, first_round, log)
        start_w = max([start_w] + [pre[j] + suf[j] for j in pre])
        if progress:
            progress('lb', start_w)
    # The counter only needs to count up to the bound being tested + 1; a small counter keeps the UNSAT proofs fast.
    tot = ITotalizer(lits=m.weights, ubound=start_w + 1, top_id=m.pool.top)
    # Per-split counters: rounds [j, R) may use at most W - pre[j], rounds [0, j) at most W - suf[j].
    split = []      # (totalizer, bound to subtract)
    top = tot.top_id
    for j in pre:
        for lits, b in (([v for ws in m.round_weights[j:] for v in ws], pre[j]),
                        ([v for ws in m.round_weights[:j] for v in ws], suf[j])):
            t = ITotalizer(lits=lits, ubound=max(1, start_w - b + 1), top_id=top)
            top = t.top_id
            split.append((t, b))
    split_clauses = [c for t, _ in split for c in t.cnf.clauses]

    def split_assumptions(s, W):
        nonlocal top
        out = []
        for t, b in split:
            lim = W - b
            if lim < 0:
                return None              # this W is already impossible
            if lim + 1 > t.ubound:
                n_old = len(t.cnf.clauses)
                t.increase(ubound=lim + 1, top_id=top)
                top = max(top, t.top_id)
                s.append_formula(t.cnf.clauses[n_old:])
            if lim < len(t.rhs):
                out.append(-t.rhs[lim])
        return out

    def extract(model):
        model = set(l for l in model if l > 0)
        val = lambda w: sum(1 << i for i, v in enumerate(w) if v in model)
        return {'states': [[val(w) for w in st] for st in states],
                'round_weights': [sum(1 for v in ws if v in model) for ws in m.round_weights]}

    def at_most(s, W):
        nonlocal top
        if W + 1 > tot.ubound:
            n_old = len(tot.cnf.clauses)
            tot.increase(ubound=W + 1, top_id=top)
            top = max(top, tot.top_id)
            s.append_formula(tot.cnf.clauses[n_old:])
        extra = split_assumptions(s, W)
        t1 = time.time()
        r = False if extra is None else s.solve(assumptions=[-tot.rhs[W]] + extra)
        if log:
            print(f'    W <= {W:3d}: {"SAT" if r else "UNSAT"} ({time.time() - t1:.1f} s)', flush=True)
        return r

    if search == 'up':
        with Solver(name=SOLVER, bootstrap_with=m.clauses + tot.cnf.clauses + split_clauses) as s:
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

    with Solver(name=SOLVER, bootstrap_with=m.clauses + tot.cnf.clauses + split_clauses) as s:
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


def _worker(key, rots, input_mode, max_w, start_w, search, kind, matsui, conn):
    res = best_trail(rots, input_mode, max_w, start_w, log=False, progress=lambda k, v: conn.send((key, k, v)), search=search, kind=kind, matsui=matsui)
    conn.send((key, 'done', res))
    conn.close()


def run_cases(cases, input_mode, max_w=None, timeout=None, jobs=None, start_w=0, on_event=None, search="up", kind="diff", matsui=False):
    """Solve cases [(key, rots)] in parallel child processes, each with its own time limit (seconds).
    Returns {key: (weight or None, proven lower bound, best trail found or None, seconds, timed_out)}.
    When a case times out, its best trail's weight is an upper bound and the lower bound is proven.
    Each child reports on its own pipe: killing a child that shares a Queue can leave the Queue's lock held, which silenced every
    later case in the 4-round tables of 2026-12-05 (they showed a lower bound of 0)."""
    import multiprocessing as mp
    from multiprocessing.connection import wait as _wait
    ctx = mp.get_context('fork')
    jobs = jobs or os.cpu_count() or 1
    pending, running, results, lbs, bests = list(cases), {}, {}, {}, {}
    while pending or running:
        while pending and len(running) < jobs:
            key, rots = pending.pop(0)
            r, w = ctx.Pipe(duplex=False)
            p = ctx.Process(target=_worker, args=(key, rots, input_mode, max_w, start_w, search, kind, matsui, w), daemon=True)
            p.start()
            w.close()
            running[key] = (p, time.time(), r)
            lbs[key], bests[key] = start_w, None
        dead = []
        for conn in _wait([v[2] for v in running.values()], timeout=0.5):
            try:
                key, ev, val = conn.recv()
            except EOFError:      # child exited without 'done' (crash): report it like a timeout below
                dead.append(conn)
                continue
            if ev == 'lb':
                lbs[key] = val
            elif ev == 'ub':
                bests[key] = val[1]
            elif key in running:
                p, _, r = running.pop(key)
                p.join(); r.close()
                results[key] = (*val, False)
            if on_event:
                on_event(key, ev, results[key] if ev == 'done' else val)
        now = time.time()
        for key, (p, t0, r) in list(running.items()):
            if (timeout and now - t0 > timeout) or r in dead:
                p.kill(); p.join(); r.close()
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


def parity(x):
    return bin(x).count('1') & 1


def sample_lin(rots, trail, samples, seed=1):
    """Correlation of (input mask . x) ^ (output mask . P(x)) over random x; the trail predicts |cor| ~ 2^-weight."""
    rng = random.Random(seed)
    min_, mout = trail['states'][0], trail['states'][-1]
    rcs = [kci_ref.rc(r, 0) for r in range(len(rots))]   # constants only flip the sign
    s = 0
    for _ in range(samples):
        x = [rng.getrandbits(32) for _ in range(16)]
        px = kci_ref.perm(x, rots, rcs)
        b = 0
        for a, m in zip(x, min_):
            b ^= parity(a & m)
        for a, m in zip(px, mout):
            b ^= parity(a & m)
        s += 1 - 2 * b
    return s / samples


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
    # 2. Wallen encoding against exhaustive correlations on n-bit words
    for n in (3, 4):
        mask, bad = (1 << n) - 1, 0
        sums = [((x + y) & mask, x, y) for x in range(1 << n) for y in range(1 << n)]
        for u in range(1 << n):
            for v in range(1 << n):
                for w_ in range(1 << n):
                    c = sum(1 - 2 * (parity(u & s) ^ parity(v & x) ^ parity(w_ & y)) for s, x, y in sums) / (1 << (2 * n))
                    m = LinModel(n)
                    U, V, Wd = m.word(), m.word(), m.word()
                    ws = m.add_lin(U, V, Wd)
                    for wd, val in ((U, u), (V, v), (Wd, w_)):
                        m.clauses += [[x if (val >> i) & 1 else -x] for i, x in enumerate(wd)]
                    with Solver(name=SOLVER, bootstrap_with=m.clauses) as s:
                        sat = s.solve()
                        weight = sum(1 for x in ws if x in set(s.get_model())) if sat else None
                    if sat != (c != 0) or (sat and 2.0 ** -weight != abs(c)):
                        bad += 1
        print(f'Wallen encoding, n = {n}: {bad} mismatches out of {1 << (3 * n)}')
        if bad:
            return 1
    # 3. sampled trails on the real rounds (ChaCha and every loop of the current table)
    fails = 0
    for kind, round_list in (('diff', (1, 2)), ('lin', (1,))):
        for rounds in round_list:
            for spec in ['chacha'] + [str(s) for s in range(8)]:
                rots, name = parse_deck(spec, rounds)
                w, _, trail, _ = best_trail(rots, 'full', log=False, kind=kind)
                print(f'{kind} {rounds} round(s), {name}: ', end='')
                fails += not check_line(rots, w, trail, kind, indent='')
    print('selftest', 'FAILED' if fails else 'OK')
    return 1 if fails else 0


def check_line(rots, w, trail, kind='diff', indent='    '):
    """Sample a trail on the real rounds. Differential: pair frequency vs 2^-w. Linear: |correlation| vs 2^-w."""
    if kind == 'lin':
        if w > 6:
            print(f'{indent}(weight {w}: too heavy to sample)', flush=True)
            return True
        N = 1 << (2 * w + 8)
        c = abs(sample_lin(rots, trail, N))
        ok = c >= 0.5 * 2.0 ** -w
        print(f'{indent}model weight {w}: sampled |cor| {c:.3g} over {N} (model 2^-{w} = {2.0 ** -w:.3g})  {"ok" if ok else "FAIL"}', flush=True)
        return ok
    if w > 11:
        print(f'{indent}(weight {w}: too heavy to sample)', flush=True)
        return True
    N = max(4096, 1 << (w + 8))
    p = sample_trail(rots, trail, N)
    ok = p >= 0.5 * 2.0 ** -w
    print(f'{indent}model weight {w}: sampled {p:.3g} over {N} (model 2^-{w} = {2.0 ** -w:.3g})  {"ok" if ok else "FAIL"}', flush=True)
    return ok


def cmd_best(args):
    rots, name = parse_deck(args.deck, args.rounds, args.given)
    print(f'{args.rounds} round(s), {name}, input {args.input}, rotations {rots}', flush=True)

    def ev(key, kind, val):
        if kind == 'lb':
            print(f'    weight >= {val} proven', flush=True)
        elif kind == 'ub':
            print(f'    trail of weight {val[0]} found', flush=True)
    w, lb, trail, sec, _ = run_cases([(0, rots)], args.input, args.max, args.timeout, 1, args.start, ev, args.search, args.kind, args.matsui)[0]
    if w is None:
        ub = sum(trail['round_weights']) if trail else None
        print(f'  stopped after {sec:.0f} s: best weight is in {lb}..{ub} (lower bound proven, upper = best trail found)')
        if not trail:
            return 0
    else:
        what = "|correlation|" if args.kind == "lin" else "probability"
        print(f"  best weight {w} ({what} 2^-{w}), per round {trail['round_weights']}, {sec:.1f} s")
    for r, st in enumerate(trail['states']):
        print(f'  in round {r}: {fmt_state(st)}' if r < args.rounds else f'  output    : {fmt_state(st)}')
    if args.check:
        check_line(rots, sum(trail['round_weights']), trail, args.kind)
    return 0


def cmd_table(args):
    specs = args.decks or ['chacha'] + [str(s) for s in range(8)]
    cases = {spec: parse_deck(spec, args.rounds, args.given) for spec in specs}
    print(f'{args.rounds} round(s), input {args.input}, time limit {args.timeout} s per case, {len(cases)} cases{table_note(args)}', flush=True)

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
            check_line(rots, ub, trail, args.kind)
    run_cases([(spec, c[0]) for spec, c in cases.items()], args.input, args.max, args.timeout, args.jobs, 0, ev, args.search, args.kind, args.matsui)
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
        p.add_argument('--kind', choices=('diff', 'lin'), default='diff', help='differential (default) or linear trails')
        p.add_argument('--matsui', action='store_true', help='use proven bounds of shorter round ranges to cut the search (up search only)')
        p.add_argument('--timeout', type=float, default=None, help='seconds per case')
        p.add_argument('--check', action='store_true', help='sample each trail found (weight <= 11) on the real rounds')
        p.add_argument('--table', default=None, help='table for bare LOOPS decks: a named table or an explicit a,b,c,d;... (8 loops of 4, each 1..31)')
    args = ap.parse_args()
    if getattr(args, 'table', None) is not None:
        try:
            args.given = parse_table(args.table)
        except ValueError as e:
            ap.error(str(e))
    else:
        args.given = None
    try:
        return {'selftest': cmd_selftest, 'best': cmd_best, 'table': cmd_table}[args.cmd](args)
    except DeckError as e:
        ap.error(str(e))


if __name__ == '__main__':
    sys.exit(main())
