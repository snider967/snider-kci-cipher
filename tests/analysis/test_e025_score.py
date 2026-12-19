"""Tests for tools/analysis/e025_score.py (E-025). Every block file here is synthetic, written in kci_compare's output format
(test_e023_score.write_block); none of the held-out results is read. Expected verdicts are worked out by hand from the
fixtures and the pre-registration (docs/data/2026-12-16-x86_64/E-025-preregistration.md).

run: python3 -I -m unittest discover -s tests/analysis
"""
import os
import subprocess
import sys
import tempfile
import unittest

from test_e023_score import decks, write_block

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "tools", "analysis", "e025_score.py")


class Fixture:
    """A full E-025 data set where every prediction passes; tests change one part of it.
    Config A reference 141.3 (median of the five). Deck costs 143.0 + i % 10: cheapest 143.0 (>= 142.3, < 144.8), and the
    decks below 144.3 are those with i % 10 in {0, 1}: 14 of 64 (< 15)."""
    CHACHA_A = [141.5, 141.1, 141.3, 142.0, 140.9]
    CHACHA_B = [136.0, 136.2, 135.9, 136.1, 136.3]

    def __init__(self, d):
        self.d = d
        for s, c in enumerate(self.CHACHA_A, 1):
            write_block(d, f"e025-a-chacha-s{s}", 6, s, {"chacha": c}, table="v06d")
        for s, c in enumerate(self.CHACHA_B, 1):
            write_block(d, f"e025-b-chacha-s{s}", 5, s, {"chacha": c}, table="v06d")
        for s, c in enumerate(self.CHACHA_A, 1):
            write_block(d, f"e025-c-chacha-s{s}", 6, s, {"chacha": c}, table="v06d", k=16)
        self.a1 = decks(7000, 7063, lambda i: 143.0 + i % 10)
        self.a2 = {k: c + 1 for k, c in self.a1.items()}
        self.b1 = decks(7000, 7031, lambda i: 160.0)
        self.c1 = decks(7000, 7031, lambda i: 150.0)
        self.write()

    def write(self):
        write_block(self.d, "e025-a-s2", 6, 2, self.a1, table="v06d")
        write_block(self.d, "e025-a-s3", 6, 3, self.a2, table="v06d")
        write_block(self.d, "e025-b-s2", 5, 2, self.b1, table="v06d")
        write_block(self.d, "e025-c-s4", 6, 4, self.c1, table="v06d", k=16)


def run(d):
    r = subprocess.run([sys.executable, "-I", SCRIPT, d], capture_output=True, text=True)
    verdicts = {}
    for line in r.stdout.splitlines():
        if line.startswith("E25-"):
            pid, rest = line.split(" ", 1)
            verdicts[pid] = rest.split(":")[0]
    return r, verdicts


class Scoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def verdicts(self):
        r, v = run(self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout, v

    def test_all_pass(self):
        out, v = self.verdicts()
        self.assertEqual(v, {f"E25-{i}": "PASS" for i in range(1, 8)})
        self.assertIn("a.within3_of_reference 14 of 64", out)
        self.assertIn("a.reference median 141.3", out)

    def test_a_deck_below_fails_e25_1(self):
        self.fx.a2["kci_deck7040"] = 141.2   # cheap only in search 2
        self.fx.write()
        _, v = self.verdicts()
        self.assertEqual((v["E25-1"], v["E25-4"]), ("FAIL", "FAIL"))

    def test_winners_curse_prediction_is_strict(self):
        for k in self.fx.a1:   # a deck's cost is the lower of its two searches, so raise both
            self.fx.a1[k] = max(self.fx.a1[k], 144.8)
            self.fx.a2[k] = max(self.fx.a2[k], 144.8)
        self.fx.write()
        self.assertEqual(self.verdicts()[1]["E25-3"], "FAIL")   # 144.8 is not below 144.8
        self.fx.a1["kci_deck7005"] = 144.7
        self.fx.write()
        self.assertEqual(self.verdicts()[1]["E25-3"], "PASS")

    def test_one_bit_margin_boundary(self):
        self.fx.a1["kci_deck7005"] = 142.3   # reference 141.3 + 1
        self.fx.write()
        self.assertEqual(self.verdicts()[1]["E25-4"], "PASS")
        self.fx.a1["kci_deck7005"] = 142.2
        self.fx.write()
        _, v = self.verdicts()
        self.assertEqual((v["E25-4"], v["E25-1"]), ("FAIL", "PASS"))

    def test_fifteen_within_three_bits_fails_e25_6(self):
        self.fx.a1["kci_deck7002"] = 144.2   # 15th deck below 144.3
        self.fx.write()
        out, v = self.verdicts()
        self.assertIn("a.within3_of_reference 15 of 64", out)
        self.assertEqual(v["E25-6"], "FAIL")

    def test_config_b_below(self):
        self.fx.b1["kci_deck7031"] = 136.0
        self.fx.write()
        self.assertEqual(self.verdicts()[1]["E25-5"], "FAIL")

    def test_each_search_reported_on_its_own(self):
        self.fx.a2["kci_deck7040"] = 141.2   # below only in the second search (seed 3)
        self.fx.write()
        out, _ = self.verdicts()
        self.assertIn("a.search_s2_only below_reference 0 of 64 cheapest 143.0", out)
        self.assertIn("a.search_s3_only below_reference 1 of 64 cheapest 141.2", out)

    def test_config_c_below_fails_e25_7(self):
        self.fx.c1["kci_deck7003"] = 141.2
        self.fx.write()
        _, v = self.verdicts()
        self.assertEqual((v["E25-7"], v["E25-1"]), ("FAIL", "PASS"))

    def test_config_c_needs_k16_blocks(self):
        write_block(self.tmp.name, "e025-c-s4", 6, 4, self.fx.c1, table="v06d")   # K 8: the tuning attack
        r, _ = run(self.tmp.name)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("parameters", r.stderr)

    def test_missing_second_search(self):
        os.remove(os.path.join(self.tmp.name, "e025-a-s3.txt"))
        _, v = self.verdicts()
        self.assertEqual({k: v[k] for k in ("E25-1", "E25-3", "E25-4", "E25-6")}, dict.fromkeys(("E25-1", "E25-3", "E25-4", "E25-6"), "NOT SCORED"))
        self.assertEqual((v["E25-2"], v["E25-5"]), ("PASS", "PASS"))


class RefusesWrongBlocks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def assertRefused(self, needle):
        r, _ = run(self.tmp.name)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(needle, r.stderr)

    def test_v06c_block_refused(self):
        write_block(self.tmp.name, "e025-a-s2", 6, 2, self.fx.a1, table="v06c")
        self.assertRefused("v06d")

    def test_tuning_or_old_decks_refused(self):
        del self.fx.a1["kci_deck7063"]
        self.fx.a1["kci_deck6013"] = 144.8   # a tuning deck, not held out
        self.fx.write()
        self.assertRefused("instances differ")

    def test_wrong_seed(self):
        write_block(self.tmp.name, "e025-a-s3", 6, 1, self.fx.a2, table="v06d")   # the tuning seed under a held-out name
        self.assertRefused("seedx")


if __name__ == "__main__":
    unittest.main()
