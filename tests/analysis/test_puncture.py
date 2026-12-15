"""Tests for tools/analysis/puncture.py (E-024 calibration engine)."""
import importlib.util
import pathlib
import random
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("puncture", ROOT / "tools" / "analysis" / "puncture.py")
pu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pu)


def parity(x):
    return bin(x).count("1") & 1


def brute_add(u, v, w, n):
    """E[(-1)^(u.x + v.y + w.(x+y mod 2^n))] by exhaustion: the definition in Lemma 2."""
    mod = 1 << n
    s = 0
    for x in range(mod):
        for y in range(mod):
            s += -1 if parity(u & x) ^ parity(v & y) ^ parity(w & ((x + y) % mod)) else 1
    return s / mod / mod


def brute_sub(w, u, v, n):
    """E[(-1)^(w.(y-z) + u.y + v.z)]: the correlation of output mask w on x = y - z with input masks u, v."""
    mod = 1 << n
    s = 0
    for y in range(mod):
        for z in range(mod):
            s += -1 if parity(w & ((y - z) % mod)) ^ parity(u & y) ^ parity(v & z) else 1
    return s / mod / mod


class AdditionCorrelation(unittest.TestCase):
    def test_every_mask_triple_at_4_bits(self):
        n = 4
        for u in range(16):
            for v in range(16):
                for w in range(16):
                    self.assertEqual(pu.add_corr(u, v, w, n), brute_add(u, v, w, n), (u, v, w))

    def test_random_mask_triples_at_6_bits(self):
        rng = random.Random(24)
        n = 6
        for _ in range(60):
            u, v, w = (rng.randrange(64) for _ in range(3))
            self.assertEqual(pu.add_corr(u, v, w, n), brute_add(u, v, w, n), (u, v, w))

    def test_subtraction_at_4_bits(self):
        n = 4
        for w in range(16):
            for u in range(16):
                for v in range(16):
                    self.assertEqual(pu.sub_corr(w, u, v, n), brute_sub(w, u, v, n), (w, u, v))


class Example1(unittest.TestCase):
    """The paper's Example 1 / Table 2 (calibration target C1). The engine was developed against it, so C1 is not a blind check."""

    @classmethod
    def setUpClass(cls):
        prog, target, mask = pu.example1()
        cls.spectrum, cls.report = prog.walk(target, mask)

    def test_first_two_states_match_table_2_exactly(self):
        import math
        (l1, n1, r1), (l2, n2, r2), _ = self.report
        self.assertEqual((n1, n2), (26, 8))
        self.assertAlmostEqual(math.log2(r1), -0.58, delta=0.006)
        self.assertAlmostEqual(math.log2(r2), -1.17, delta=0.006)

    def test_final_puncturing_correlation_matches_table_2(self):
        import math
        self.assertAlmostEqual(math.log2(self.report[2][2]), -6.17, delta=0.006)

    def test_spectrum_has_the_papers_always_active_bits(self):
        # Table 2's red bits: a[12], b[31,19], c[24,12], c'[12] and kb[31,19], kc[24] are in every heavy coefficient.
        red = {"za": 1 << 12, "zb": pu.bits(31, 19), "zc": pu.bits(24, 12), "zcp": 1 << 12,
               "kb": pu.bits(31, 19), "kc": 1 << 24}
        heavy = [dict(k) for k, c in self.spectrum.items() if abs(c) > 2 ** -10]
        self.assertTrue(heavy)
        for masks in heavy:
            for var, must in red.items():
                self.assertEqual(masks.get(var, 0) & must, must, (var, masks))
            self.assertEqual(masks.get("kc", 0) & (1 << 12), 0)   # kc[12] cancels between c and c'


if __name__ == "__main__":
    unittest.main()
