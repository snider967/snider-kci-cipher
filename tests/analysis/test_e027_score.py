"""Tests for tools/analysis/e027_instances.py and e027_score.py (E-027). Every replay block here is synthetic, written in
kci_compare's output format; no replay result is read. Expected numbers are worked out by hand from the fixtures and the
pre-registration (docs/data/2026-12-18-x86_64/E-027-preregistration.md).

run: python3 -I -m unittest discover -s tests/analysis
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

from test_e026_picks import REF, write_block

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "tools", "analysis", "e027_score.py")
_spec = importlib.util.spec_from_file_location("e027_score", SCRIPT)
e027 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e027)
inst = e027.inst
KB, KF = e027.KB, e027.KF


class Instances(unittest.TestCase):
    def test_counts(self):
        rows = inst.instances()
        self.assertEqual(len(rows), 7 * 17)
        for table, deck, picks in inst.WEAK:
            mine = [r for r in rows if r[1] == deck]
            self.assertEqual([r[2] for r in mine], ["control"] + [KB] * 8 + [KF] * 8)
            self.assertEqual(mine[0], (table, deck, "control", picks))

    def test_each_arm_keeps_its_half_and_changes_the_other(self):
        own = {deck: picks for _, deck, picks in inst.WEAK}
        for table, deck, arm, picks in inst.instances():
            if arm == KB:
                self.assertEqual(picks[3:], own[deck][3:])
                self.assertNotEqual(picks[:3], own[deck][:3])
            elif arm == KF:
                self.assertEqual(picks[:3], own[deck][:3])
                self.assertNotEqual(picks[3:], own[deck][3:])
            self.assertRegex(picks, r"^[0-7]{6}$")

    def test_no_instance_twice_in_a_table(self):
        seen = [(t, p) for t, _, _, p in inst.instances()]
        self.assertEqual(len(seen), len(set(seen)))

    def test_committed_list_is_the_generators(self):
        path = os.path.join(ROOT, "docs", "data", "2026-12-18-x86_64", "e027-instances.txt")
        with open(path, "rb") as f:
            self.assertEqual(f.read(), ("\n".join(inst.lines()) + "\n").encode())

    def test_splitmix_reference_value(self):
        self.assertEqual(inst.SplitMix(0).next(), 0xE220A8397B1DCDAF)   # splitmix64's first output for seed 0


class Fixture:
    """A full E-027 data set. Reference 141.1. Every control costs its recorded value. Keep-backward replays cost 143.0 and
    keep-forward replays 150.0 unless a test changes them: theta 1.0, 0 of 56 below the reference + 1 (142.1) in either arm."""

    def __init__(self, d):
        self.d = d
        with open(os.path.join(d, "e027-instances.txt"), "wb") as f:
            f.write(("\n".join(inst.lines()) + "\n").encode())
        self.cost = {}
        for table, deck, arm, picks in inst.instances():
            self.cost[deck, arm, picks] = e027.RECORDED[deck] if arm == "control" else 143.0 if arm == KB else 150.0
        self.write()

    def write(self, skip=()):
        for s, c in enumerate((141.1, 141.1, 141.2, 141.2, 141.1), 1):
            write_block(self.d, f"e027-chacha-s{s}", s, "v06d", {"chacha": (c, None, *REF)})
        for table, deck, _ in inst.WEAK:
            if deck in skip:
                continue
            rows = {f"kci_picks{p}": (self.cost[deck, arm, p], tuple(int(x) for x in p), 0.05, 120, 0.001)
                    for t, d, arm, p in inst.instances() if d == deck}
            write_block(self.d, f"e027-d{deck}", 6, table, rows)

    def set_arm(self, arm, costs, decks=None):
        """Give each deck's replays of one arm these 8 costs, in list order."""
        for table, deck, _ in inst.WEAK:
            if decks is not None and deck not in decks:
                continue
            keys = [k for k in self.cost if k[0] == deck and k[1] == arm]
            for k, c in zip(keys, costs):
                self.cost[k] = c
        self.write()


def run(d):
    r = subprocess.run([sys.executable, "-I", SCRIPT, d], capture_output=True, text=True)
    verdicts = {}
    for line in r.stdout.splitlines():
        if line.startswith("E27-"):
            pid, rest = line.split(" ", 1)
            verdicts[pid] = rest.split(":")[0]
    return r, verdicts


class Statistics(unittest.TestCase):
    def test_u_counts_pairs_with_ties_half(self):
        self.assertEqual(e027.u_stat([1, 2, 5], [2, 3]), 2 + 1.5 + 0)

    def test_theta_and_its_two_sided_p(self):
        costs = {1: {KB: [1, 2, 3, 4], KF: [5, 6, 7, 8]}, 2: {KB: [1, 2, 3, 4], KF: [5, 6, 7, 8]}}
        theta, p = e027.theta_test(costs, 4000, 1)
        self.assertEqual(theta, 1.0)
        self.assertAlmostEqual(p, 4 / 4900, delta=0.004)   # 2 of 70 splits per deck are this extreme; both decks the same way
        theta, p = e027.theta_test({1: {KB: [5, 6, 7, 8], KF: [1, 2, 3, 4]}}, 4000, 1)
        self.assertEqual(theta, 0.0)
        self.assertAlmostEqual(p, 2 / 70, delta=0.01)
        theta, p = e027.theta_test({1: {KB: [1, 4, 5, 8], KF: [2, 3, 6, 7]}}, 2000, 1)
        self.assertEqual((theta, p), (0.5, 1.0))

    def test_rank_formula_agrees_with_counting_pairs(self):
        kb, kf = [3.0, 1.0, 4.0, float("inf")], [1.0, 5.0, 9.0, 2.0, 6.0]
        r = e027.e026.ranks(kb + kf)
        self.assertEqual(len(kb) * len(kf) + len(kb) * (len(kb) + 1) / 2 - sum(r[:len(kb)]), e027.u_stat(kb, kf))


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

    def test_backward_half_carries_it(self):
        out, v = self.verdicts()
        self.assertIn("reference median 141.1", out)
        self.assertIn("theta 1.0000 p 0.0000", out)
        self.assertIn("keep_backward.replays 56 below_reference_plus_1 0 below_reference 0 median 143.0 min 143.0", out)
        self.assertIn("decks_with_keep_backward_lower 7 of 7", out)
        self.assertIn("control 7033 cost 140.3 recorded 140.3 within_1_bit yes", out)
        self.assertEqual(v, {"E27-1": "PASS", "E27-2": "PASS", "E27-3": "FAIL", "E27-4": "PASS"})   # 0 is not more than 0

    def test_forward_half_carries_it(self):
        self.fx.set_arm(KB, [150.0] * 8)
        self.fx.set_arm(KF, [142.0] * 8)
        out, v = self.verdicts()
        self.assertIn("theta 0.0000", out)
        self.assertEqual(v["E27-1"], "FAIL")   # significant, but the other way

    def test_no_difference(self):
        self.fx.set_arm(KB, [142.0, 150.0] * 4)
        self.fx.set_arm(KF, [142.0, 150.0] * 4)
        out, v = self.verdicts()
        self.assertIn("theta 0.5000 p 1.0000", out)
        self.assertEqual(v["E27-1"], "FAIL")

    def test_near_counts_and_the_half_boundary(self):
        self.fx.set_arm(KB, [142.0] * 4 + [150.0] * 4)   # 142.0 is below 141.1 + 1: 28 of 56, not fewer than half
        out, v = self.verdicts()
        self.assertIn("keep_backward.replays 56 below_reference_plus_1 28 below_reference 0", out)
        self.assertEqual((v["E27-2"], v["E27-3"]), ("FAIL", "PASS"))
        self.fx.set_arm(KB, [142.0] * 3 + [150.0] * 5, decks={5060})   # one fewer: 27 of 56
        out, v = self.verdicts()
        self.assertIn("below_reference_plus_1 27 ", out)
        self.assertEqual((v["E27-2"], v["E27-3"]), ("PASS", "PASS"))

    def test_reference_plus_one_is_strict(self):
        self.fx.set_arm(KF, [142.1] * 8)   # exactly the reference + 1: not below it
        out, _ = self.verdicts()
        self.assertIn("keep_forward.replays 56 below_reference_plus_1 0 ", out)
        self.fx.set_arm(KF, [141.0] * 8)
        out, _ = self.verdicts()
        self.assertIn("keep_forward.replays 56 below_reference_plus_1 56 below_reference 56", out)

    def test_controls_need_six_within_one_bit(self):
        self.fx.cost[5014, "control", "337064"] = 142.0      # recorded 141.0: exactly 1 bit away, still within
        self.fx.cost[7002, "control", "333770"] = 141.8      # recorded 140.7: 1.1 away
        self.fx.write()
        out, v = self.verdicts()
        self.assertIn("control 5014 cost 142.0 recorded 141.0 within_1_bit yes", out)
        self.assertIn("control 7002 cost 141.8 recorded 140.7 within_1_bit no", out)
        self.assertEqual(v["E27-4"], "PASS")
        self.fx.cost[7031, "control", "030776"] = 150.0
        self.fx.write()
        self.assertEqual(self.verdicts()[1]["E27-4"], "FAIL")

    def test_missing_deck_block_scores_nothing(self):
        os.remove(os.path.join(self.tmp.name, "e027-d7054.txt"))
        out, v = self.verdicts()
        self.assertIn("missing e027-d7054", out)
        self.assertEqual(set(v.values()), {"NOT SCORED"})


class Refuses(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def assertRefused(self, needle):
        r, _ = run(self.tmp.name)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(needle, r.stderr)

    def test_changed_instance_list(self):
        with open(os.path.join(self.tmp.name, "e027-instances.txt"), "ab") as f:
            f.write(b"v06d 7002 keep_forward 333000\n")
        self.assertRefused("not the list")

    def test_block_under_the_wrong_table(self):
        rows = {f"kci_picks{p}": (150.0, tuple(int(x) for x in p), 0.05, 120, 0.001)
                for t, d, arm, p in inst.instances() if d == 5060}
        write_block(self.tmp.name, "e027-d5060", 6, "v06d", rows)
        self.assertRefused("v06c")

    def test_block_with_another_seed(self):
        rows = {f"kci_picks{p}": (150.0, tuple(int(x) for x in p), 0.05, 120, 0.001)
                for t, d, arm, p in inst.instances() if d == 7033}
        write_block(self.tmp.name, "e027-d7033", 2, "v06d", rows)
        self.assertRefused("seedx")

    def test_picks_line_that_disagrees_with_its_name(self):
        rows = {f"kci_picks{p}": (150.0, (0, 0, 0, 0, 0, 0), 0.05, 120, 0.001)
                for t, d, arm, p in inst.instances() if d == 7033}
        write_block(self.tmp.name, "e027-d7033", 6, "v06d", rows)
        self.assertRefused("picks line")


if __name__ == "__main__":
    unittest.main()
