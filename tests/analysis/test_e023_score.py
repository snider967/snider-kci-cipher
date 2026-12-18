"""Tests for tools/analysis/e023_score.py (E-023). Every block file here is synthetic, written in kci_compare's output format;
none of the held-out results is read. Expected verdicts and numbers are worked out by hand from the fixtures and the
pre-registration (docs/data/2026-12-14-x86_64/E-023-preregistration.md).

run: python3 -I -m unittest discover -s tests/analysis
"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "tools", "analysis", "e023_score.py")

# (pnbs, confirm_eps) pairs whose printed cost kci_compare reported (pnbrepeat-r6.txt): 141.5 and 136.4.
CHACHA_SWEEP = (140, -0.002864)
WEAK_SWEEP = (136, -0.105522)
FAR_SWEEP = (100, 0.010000)   # only used for decks far from the reference, where no interval is computed
UNMEAS = None


def write_block(d, name, R, seedx, costs, done=True, table="v06c", k=8):
    """costs: {instance: printed cost or UNMEAS}; a cost of 136.4 or 141.5 gets the matching real sweep line."""
    lines = [f"# E-023 {name}: synthetic", "pnb.self_check ok",
             f"pnbtopk.params R {R} r 3 logn 24 neutrality_samples 4096 k {k} search_samples 262144 instances {len(costs)}",
             f"pnbtopk.table {table}", f"pnbtopk.seedx {seedx}"]
    for inst, c in costs.items():
        if c is UNMEAS:
            lines += [f"sweep {inst}_c0 best none", f"topk {inst} min unmeasurable"]
            continue
        pnbs, eps = {136.4: WEAK_SWEEP, 141.5: CHACHA_SWEEP}.get(c, FAR_SWEEP)
        lines += [f"sweep {inst}_c0 best pnbs {pnbs} log2_time {c:.1f} confirm_eps {eps:.6f} confirm_log2_time {c:.1f}",
                  f"topk {inst} min {c:.1f} cand 0 id 1 od 2"]
    if done:
        lines.append("# done 2026-12-15T00:00Z")
    with open(os.path.join(d, name + ".txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def decks(lo, hi, cost):
    return {f"kci_deck{i}": cost(i) for i in range(lo, hi + 1)}


class Fixture:
    """A full, passing E-023 data set; tests change one part of it."""
    CHACHA_A = [141.5, 141.1, 141.3, 142.0, 140.9]   # median 141.3, spread 1.1
    CHACHA_B = [136.0, 136.2, 135.9, 136.1, 136.3]   # median 136.1

    def __init__(self, d):
        self.d = d
        for s, c in enumerate(self.CHACHA_A, 1):
            write_block(d, f"e023-a-chacha-s{s}", 6, s, {"chacha": c})
        for s, c in enumerate(self.CHACHA_B, 1):
            write_block(d, f"e023-b-chacha-s{s}", 5, s, {"chacha": c})
        self.a1 = decks(5000, 5063, lambda i: 150.0 + i % 10)
        self.a2 = {k: c + (5 if int(k[8:]) < 5007 else 1) for k, c in self.a1.items()}   # 7 of 64 decks move 5 bits
        self.b1 = decks(5000, 5031, lambda i: 160.0)
        self.write()

    def write(self):
        write_block(self.d, "e023-a-s1", 6, 1, self.a1)
        write_block(self.d, "e023-a-s2", 6, 2, self.a2)
        write_block(self.d, "e023-b-s1", 5, 1, self.b1)


def run(d):
    r = subprocess.run([sys.executable, "-I", SCRIPT, d], capture_output=True, text=True)
    verdicts = {}
    for line in r.stdout.splitlines():
        if line.startswith("E23-"):
            pid, rest = line.split(" ", 1)
            verdicts[pid] = rest.split(":")[0]
    return r, verdicts


class Scoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_pass(self):
        r, v = run(self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(v, dict.fromkeys(["E23-1", "E23-2", "E23-3", "E23-4", "E23-5"], "PASS"))
        self.assertIn("a.reference median 141.3 min 140.9 max 142.0 spread 1.1", r.stdout)
        self.assertIn("E23-1 PASS: 0 of 64 below 141.3", r.stdout)
        self.assertIn("a.upper95_fraction_below 0.0457", r.stdout)   # 1 - 0.05^(1/64), the registered 4.6 %
        self.assertIn("b.upper95_fraction_below 0.0894", r.stdout)   # 1 - 0.05^(1/32)
        self.assertIn("7 of 64 moved > 3 bits", r.stdout)

    def test_a_deck_cheap_only_in_search_two_fails(self):
        self.fx.a2["kci_deck5010"] = 136.4
        self.fx.write()
        r, v = run(self.tmp.name)
        self.assertEqual((v["E23-1"], v["E23-4"]), ("FAIL", "FAIL"))
        self.assertIn("E23-1 FAIL: 1 of 64 below 141.3", r.stdout)
        self.assertIn("a.cheapest 136.4 margin -4.9", r.stdout)
        near = [l for l in r.stdout.splitlines() if l.startswith("a.near kci_deck5010")]
        self.assertEqual(len(near), 1)
        self.assertIn("cost 136.4 search 2", near[0])
        self.assertIn("ci95", near[0])
        self.assertIn("holm", near[0])

    def test_within_one_bit_is_reported_but_not_below(self):
        self.fx.a1["kci_deck5020"] = 141.5   # 0.2 above the reference
        self.fx.write()
        r, v = run(self.tmp.name)
        self.assertEqual(v["E23-1"], "PASS")
        self.assertEqual(v["E23-4"], "FAIL")   # needs >= 143.3
        self.assertIn("a.near_reference 1", r.stdout)

    def test_equal_to_reference_is_not_below(self):
        self.fx.a1["kci_deck5020"] = 141.3
        self.fx.write()
        _, v = run(self.tmp.name)
        self.assertEqual(v["E23-1"], "PASS")

    def test_unmeasurable_decks(self):
        self.fx.a1["kci_deck5001"] = UNMEAS
        self.fx.a2["kci_deck5001"] = UNMEAS     # unmeasurable in both: counted apart, not below
        self.fx.a1["kci_deck5002"] = UNMEAS     # one search only: the other search's cost is used
        self.fx.write()
        r, v = run(self.tmp.name)
        self.assertEqual(v["E23-1"], "PASS")
        self.assertIn("a.decks 64 measurable 63 unmeasurable 1", r.stdout)
        self.assertIn("a.searches_measurable_both 62 only_one 1", r.stdout)

    def test_search_move_threshold(self):
        self.fx.a2["kci_deck5006"] = self.fx.a1["kci_deck5006"] + 3.0   # exactly 3 bits is not "more than 3"
        self.fx.write()
        r, v = run(self.tmp.name)
        self.assertEqual(v["E23-3"], "FAIL")   # 6 of 64 = 9.4 %
        self.assertIn("6 of 64 moved > 3 bits", r.stdout)

    def test_chacha_spread_threshold(self):
        write_block(self.tmp.name, "e023-a-chacha-s4", 6, 4, {"chacha": 142.9})   # spread 142.9 - 140.9 = 2.0
        self.assertEqual(run(self.tmp.name)[1]["E23-2"], "PASS")
        write_block(self.tmp.name, "e023-a-chacha-s4", 6, 4, {"chacha": 143.0})   # 2.1
        self.assertEqual(run(self.tmp.name)[1]["E23-2"], "FAIL")

    def test_config_b_below(self):
        self.fx.b1["kci_deck5031"] = 136.0   # below the config B median 136.1
        self.fx.write()
        r, v = run(self.tmp.name)
        self.assertEqual(v["E23-5"], "FAIL")
        self.assertIn("E23-5 FAIL: 1 of 32 below 136.1", r.stdout)

    def test_missing_second_search(self):
        os.remove(os.path.join(self.tmp.name, "e023-a-s2.txt"))
        r, v = run(self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(v, {"E23-1": "NOT SCORED", "E23-2": "PASS", "E23-3": "NOT SCORED", "E23-4": "NOT SCORED",
                             "E23-5": "PASS"})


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

    def test_incomplete_block(self):
        write_block(self.tmp.name, "e023-a-s2", 6, 2, self.fx.a2, done=False)
        self.assertRefused("incomplete")

    def test_wrong_seed(self):
        write_block(self.tmp.name, "e023-a-s2", 6, 1, self.fx.a2)
        self.assertRefused("seedx")

    def test_wrong_rounds(self):
        write_block(self.tmp.name, "e023-b-s1", 6, 1, self.fx.b1)
        self.assertRefused("parameters")

    def test_wrong_table(self):
        write_block(self.tmp.name, "e023-a-s1", 6, 1, self.fx.a1, table="v05")
        self.assertRefused("v06c")

    def test_deck_missing_or_extra(self):
        del self.fx.a1["kci_deck5063"]
        self.fx.a1["kci_deck4096"] = 183.9   # seen before registration, so excluded
        self.fx.write()
        self.assertRefused("instances differ")


if __name__ == "__main__":
    unittest.main()
