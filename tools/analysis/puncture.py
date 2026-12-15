#!/usr/bin/env python3
"""Bit-puncturing engine for E-024 (reference implementation, Stage 1 calibration).

Follows Flórez-Gutiérrez & Todo, ePrint 2025/437, sec. 4: trail-enumeration puncturing. A key-recovery map is written as
a straight-line program of modular additions/subtractions, XORs and rotations from the inputs (keystream words z̄, key
words k) to one target bit. The engine walks it backwards from the target's mask, one operation at a time. Each modular
addition or subtraction is expanded with its exact Walsh coefficients (Lemma 2 [Sch13]). Only input masks inside the
allowed bit sets are kept, and coefficients that reach the same masks are summed (the linear hull). At the inputs, the
kept coefficients are the punctured Walsh spectrum. Their squared sum is the puncturing correlation ρ² (Prop. 1).

Every mask set here is the paper's "active bits". A map's kept domain is chosen by the caller, never by this module.

usage: python3 -I tools/analysis/puncture.py   (prints the calibration targets; see CALIBRATION)
"""
import math
import sys

MASK32 = 0xFFFFFFFF


def add_corr(u, v, w, n=32):
    """Walsh coefficient E[(-1)^(u.x ^ v.y ^ w.(x+y))] of n-bit modular addition: Lemma 2 of the paper ([Sch13])."""
    g = u ^ v ^ w
    weight = 0
    s = 0                                   # sigma_{n-1} = 0; sigma_{i-1} = sigma_i ^ gamma_i
    for i in range(n - 1, -1, -1):
        if i < n - 1:
            s ^= (g >> (i + 1)) & 1
        if s:
            weight += 1
        else:
            bits = ((u >> i) & 1, (v >> i) & 1, (w >> i) & 1)
            if bits[0] != bits[1] or bits[1] != bits[2]:
                return 0.0
    sign = -1.0 if bin((u ^ w) & (v ^ w)).count("1") & 1 else 1.0
    return sign * 2.0 ** -weight


def sub_corr(w, u, v, n=32):
    """Coefficient E[(-1)^(w.x ^ u.y ^ v.z)] for x = y - z: since y = x + z, it is add_corr(w, v, u)."""
    return add_corr(w, v, u, n)


def rotl(x, r):
    r %= 32
    return ((x << r) | (x >> (32 - r))) & MASK32 if r else x


def rotr(x, r):
    return rotl(x, 32 - r % 32)


def bits(*spec):
    """Bit set from positions and inclusive (hi, lo) ranges: bits(12, (11, 0)) is the paper's [12,11-0]."""
    m = 0
    for s in spec:
        if isinstance(s, tuple):
            hi, lo = s
            for i in range(lo, hi + 1):
                m |= 1 << i
        else:
            m |= 1 << s
    return m


def subsets(mask):
    """Every sub-mask of mask, 0 included."""
    out = []
    s = mask
    while True:
        out.append(s)
        if s == 0:
            return out
        s = (s - 1) & mask


class Program:
    """A straight-line map in forward order. ops: (op, X, Y, Z_or_r), op in add, sub, xor, rotl, rotr.

    allowed[V] is the set of bits the final mask on V may use. It is required for every operand of an addition or
    subtraction (the only enumerated steps). checkpoints[i] names the state reached after walking back through op i.
    """

    def __init__(self, ops, allowed, checkpoints=None):
        self.ops = ops
        self.allowed = allowed
        self.checkpoints = checkpoints or {}

    def walk(self, target, mask, threshold=0.0):
        """Walk back from <mask, target>; returns (spectrum, [(checkpoint, count, rho2), ...])."""
        state = {((target, mask),): 1.0}
        report = []
        for i in range(len(self.ops) - 1, -1, -1):
            state = self._step(state, self.ops[i], threshold)
            if i in self.checkpoints:
                report.append((self.checkpoints[i], len(state), sum(c * c for c in state.values())))
        return state, report

    def _step(self, state, op, threshold):
        kind, x, y, z = op
        out = {}
        for key, c in state.items():
            masks = dict(key)
            w = masks.pop(x, 0)
            if w == 0:
                _add(out, masks, c)
                continue
            if kind == "xor":
                masks[y] = masks.get(y, 0) ^ w
                masks[z] = masks.get(z, 0) ^ w
                _add(out, masks, c)
            elif kind == "rotr":                    # <w, y >>> r> = <w <<< r, y>
                masks[y] = masks.get(y, 0) ^ rotl(w, z)
                _add(out, masks, c)
            elif kind == "rotl":
                masks[y] = masks.get(y, 0) ^ rotr(w, z)
                _add(out, masks, c)
            else:
                my, mz = masks.get(y, 0), masks.get(z, 0)
                for fy in subsets(self.allowed[y]):
                    p = fy ^ my
                    for fz in subsets(self.allowed[z]):
                        q = fz ^ mz
                        k = add_corr(p, q, w) if kind == "add" else sub_corr(w, p, q)
                        if k == 0.0 or abs(c * k) < threshold:
                            continue
                        m = dict(masks)
                        m[y], m[z] = fy, fz
                        _add(out, m, c * k)
        return {k: v for k, v in out.items() if v != 0.0}


def _add(out, masks, c):
    key = tuple(sorted((v, m) for v, m in masks.items() if m))
    out[key] = out.get(key, 0.0) + c


def example1():
    """Example 1 / Table 2 (l. 761-835): a''[12] of one ChaCha quarter round, inverted from the keystream.

    ChaCha's QR second half is a += b; d ^= a; d <<<= 8; c += d; b ^= c; b <<<= 7, the first half uses 16 and 12.
    Names: za, zb, zc, zd = z̄ branches; zcp = z̄c' = z̄c - z̄d (sec. 2.1); kb, kc = key words.
    """
    ops = [
        ("sub", "b2", "zb", "kb"),        # b = z̄b - kb
        ("sub", "c2", "zc", "kc"),        # c = z̄c - kc
        ("sub", "cp", "zcp", "kc"),       # c' = z̄c' - kc
        ("rotr", "t", "b2", 7),
        ("xor", "b1", "t", "c2"),         # b' = (b >>> 7) ^ c
        ("sub", "a1", "za", "b1"),        # a' = a - b'
        ("rotr", "r", "b1", 12),
        ("xor", "x", "r", "cp"),
        ("sub", "a0", "a1", "x"),         # a'' = a' - ((b' >>> 12) ^ c')
    ]
    allowed = {
        "a1": bits(12, (11, 0)), "x": bits(12, 11),                              # (a', b', c') of Table 2
        "za": bits(12, 11), "b1": bits(24, 23, 12, 11),                          # (a, b, c, d, c')
        "zb": bits(31, 30, 19, 18), "kb": bits(31, 30, 19, 18),
        "zc": bits(24, 23, 12, 11), "kc": bits(24, 23, 12, 11), "zcp": bits(12, 11),
    }
    checkpoints = {6: "(a',b',c',d')", 3: "(a,b,c,d,c')", 0: "(Z,kb,kc)"}
    return Program(ops, allowed, checkpoints), "a0", bits(12)


CALIBRATION = {"C1": (example1, [("(a',b',c',d')", 26, -0.58), ("(a,b,c,d,c')", 8, -1.17), ("(Z,kb,kc)", 768, -6.17)])}


def main(argv):
    names = argv[1:] or sorted(CALIBRATION)
    for name in names:
        build, expected = CALIBRATION[name]
        prog, target, mask = build()
        _, report = prog.walk(target, mask)
        for (label, count, rho2), (_, pcount, plog) in zip(report, expected):
            print(f"{name} {label} coeffs {count} (paper {pcount}) log2_rho2 {math.log2(rho2):.3f} (paper {plog})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
