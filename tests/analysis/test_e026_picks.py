"""Tests for tools/analysis/e026_picks.py (E-026). Every block file here is synthetic, written in kci_compare's output format;
no held-out block is read. Expected numbers are worked out by hand from the fixtures and the pre-registration
(docs/data/2026-12-18-x86_64/E-026-preregistration.md).

run: python3 -I -m unittest discover -s tests/analysis
"""
import importlib.util
import os
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "tools", "analysis", "e026_picks.py")
_spec = importlib.util.spec_from_file_location("e026_picks", SCRIPT)
e026 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e026)

REF = (-0.20026, 140, -0.002864)   # the reference candidate: eps_d, neutral bits, confirm_eps


def write_block(d, name, seedx, table, rows):
    """rows: {instance: (cost, picks or None, eps_d, pnbs, confirm_eps)}; one candidate (c0) per instance."""
    lines = [f"# {name}: synthetic", "pnb.self_check ok",
             f"pnbtopk.params R 6 r 3 logn 24 neutrality_samples 4096 k 8 search_samples 262144 instances {len(rows)}",
             f"pnbtopk.table {table}", f"pnbtopk.seedx {seedx}"]
    for inst, (cost, picks, eps_d, pnbs, ce) in rows.items():
        if picks is not None:
            lines.append(f"deck {inst} picks {' '.join(str(x) for x in picks)}")
        lines += [f"sweep {inst}_c0 R 6 r 3 id 1 od 2 eps_d {eps_d:.5f} bits_gamma_ge_0.5 147 bits_gamma_1 74",
                  f"sweep {inst}_c0 R 6 r 3 pnbs {pnbs} min_gamma 0.500 eps {ce:.6f} noise 0.000732",
                  f"sweep {inst}_c0 best pnbs {pnbs} log2_time {cost:.1f} confirm_eps {ce:.6f} confirm_log2_time {cost:.1f}",
                  f"topk {inst} min {cost:.1f} cand 0 id 1 od 2"]
    lines.append("# done 2026-12-19T00:00Z")
    with open(os.path.join(d, name + ".txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


class Fixture:
    """Both experiments' config A blocks. Reference 141.1 in each. The registered weak decks cost 140.5; six more v06c decks and
    three more v06d decks cost 141.5 (near sets of 9 and 7); every other deck costs 150.0. The second search is 1 bit dearer.
    Weak deck number k (0..6) picks loop (k + p) % 8 at position p: no two weak decks share a pick at any position, no deck
    repeats a loop, and only weak deck 1 has loop 5 in round 5. Every other deck's picks are random with a fixed seed.
    Weak decks: forward bias 0.10 (below the reference's 0.20026) and 145 neutral bits (above its 140)."""
    SETS = (("v06c", "e023", (1, 2), 5000, (5060, 5017, 5014), (5001, 5002, 5003, 5004, 5005, 5006)),
            ("v06d", "e025", (2, 3), 7000, (7033, 7054, 7031, 7002), (7056, 7030, 7028)))

    def __init__(self, root):
        rng = random.Random(1)
        self.dirs, self.rows = {}, {}
        k = 0
        for table, prefix, seeds, lo, weak, near in self.SETS:
            self.dirs[table] = os.path.join(root, table)
            os.mkdir(self.dirs[table])
            rows = {}
            for i in range(lo, lo + 64):
                picks = tuple(rng.randrange(8) for _ in range(6))
                rows[f"kci_deck{i}"] = [150.0, picks, 0.05, 120, 0.001]
            for i in near:
                rows[f"kci_deck{i}"][0] = 141.5
            for i in weak:
                rows[f"kci_deck{i}"] = [140.5, tuple((k + p) % 8 for p in range(6)), 0.10, 145, -0.003]
                k += 1
            self.rows[table] = rows
        self.write()

    def write(self, second_search_picks=None):
        for table, prefix, seeds, *_ in self.SETS:
            d = self.dirs[table]
            for s, c in enumerate((141.1, 141.1, 141.2, 141.2, 141.1), 1):
                write_block(d, f"{prefix}-a-chacha-s{s}", s, table, {"chacha": (c, None, *REF)})
            first = {k: tuple(v) for k, v in self.rows[table].items()}
            second = {k: (v[0] + 1, *v[1:]) for k, v in first.items()}
            for k, p in (second_search_picks or {}).items():
                if k in second:
                    second[k] = (second[k][0], p, *second[k][2:])
            write_block(d, f"{prefix}-a-s{seeds[0]}", seeds[0], table, first)
            write_block(d, f"{prefix}-a-s{seeds[1]}", seeds[1], table, second)

    def weak(self):
        return [(t, f"kci_deck{i}") for t, _, _, _, weak, _ in self.SETS for i in weak]


def run(fx, trials=300, perms=300):
    r = subprocess.run([sys.executable, "-I", SCRIPT, "--trials", str(trials), "--perms", str(perms),
                        "--v06c", fx.dirs["v06c"], "--v06d", fx.dirs["v06d"]], capture_output=True, text=True)
    verdicts = {}
    for line in r.stdout.splitlines():
        if line.startswith("E26-"):
            pid, rest = line.split(" ", 1)
            verdicts[pid] = rest.split(":")[0]
    return r, verdicts


class Statistics(unittest.TestCase):
    DECKS = [(0, 1, 2, 3, 4, 5), (0, 1, 7, 7, 7, 7), (0, 2, 2, 3, 6, 6), (5, 1, 2, 6, 0, 1)]

    def test_shared_single_pick(self):
        self.assertEqual(e026.t1(self.DECKS), (3, [(0, 0), (1, 1), (2, 2)]))

    def test_shared_adjacent_pair(self):
        self.assertEqual(e026.t2(self.DECKS), (2, [(0, 0, 1), (1, 1, 2), (2, 2, 3)]))

    def test_repeated_picks(self):
        self.assertEqual(e026.t3(self.DECKS), (0 + 3 + 2 + 1, [0, 3, 2, 1]))

    def test_commonest_loop(self):
        self.assertEqual(e026.t4(self.DECKS), (4, [0, 1, 2, 7]))

    def test_tail_and_critical(self):
        c = {1: 90, 2: 6, 3: 3, 4: 1}
        self.assertAlmostEqual(e026.tail(c, 3), 0.04)
        self.assertEqual(e026.critical(c), (3, 0.04))
        self.assertIsNone(e026.critical({1: 50, 2: 50}))

    def test_chance_levels_match_the_registration(self):
        h = e026.null(7, 20000, e026.NULL_SEED)
        self.assertAlmostEqual(e026.tail(h["T1"], 5), 0.024, delta=0.006)   # registered: 5 of 7, p 0.024
        self.assertAlmostEqual(e026.tail(h["T1"], 4), 0.26, delta=0.02)
        self.assertAlmostEqual(e026.tail(h["T2"], 3), 0.039, delta=0.008)
        self.assertAlmostEqual(e026.tail(h["T3"], 16), 0.021, delta=0.006)
        self.assertAlmostEqual(e026.tail(h["T4"], 12), 0.033, delta=0.008)

    def test_ranks_share_ties_and_put_unmeasurable_last(self):
        self.assertEqual(e026.ranks([3.0, 1.0, 3.0, float("inf")]), [2.5, 1.0, 2.5, 4.0])

    def test_kruskal_wallis_h(self):
        r = e026.ranks([1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.assertAlmostEqual(e026.kw_h(r, [0, 0, 0, 1, 1, 1, 2, 2, 2]), 7.2)   # rank sums 6, 15, 24
        h, p = e026.kw_perm([1, 2, 3, 4, 5, 6, 7, 8, 9], [0, 0, 0, 1, 1, 1, 2, 2, 2], 2000, random.Random(3))
        self.assertAlmostEqual(h, 7.2)
        self.assertLess(p, 0.02)   # exact: 6 of the 1680 groupings reach 7.2, p 0.0036


class Scoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def verdicts(self, **kw):
        r, v = run(self.fx, **kw)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout, v

    def test_nothing_shared(self):
        out, v = self.verdicts()
        self.assertEqual((v["E26-1"], v["E26-2"], v["E26-3"]), ("PASS", "PASS", "PASS"))
        self.assertIn("v06c.reference 141.1 decks 64 below 3 near 9", out)
        self.assertIn("v06d.reference 141.1 decks 64 below 4 near 7", out)
        self.assertIn("weak.n 7", out)
        self.assertIn("weak_without_5014.n 6", out)
        self.assertIn("near.n 16", out)
        self.assertIn("weak.T1 1 p 1.0000", out)
        self.assertIn("weak.T3 0 p 1.0000", out)
        self.assertIn("weak.loop5_round5 1 of 7", out)
        self.assertIn("weak.backward_side 7 of 7", out)
        self.assertIn("weak kci_deck5060 table v06c cost 140.5 picks 0 1 2 3 4 5 search 1 cand 0 eps_d 0.10000 pnbs 145", out)
        self.assertEqual(sum(l.startswith("T6 ") for l in out.splitlines()), 12)

    def test_five_weak_decks_sharing_a_pick_fails_e26_1(self):
        for t, k in self.fx.weak()[:5]:
            p = list(self.fx.rows[t][k][1])
            p[3] = 6
            self.fx.rows[t][k][1] = tuple(p)
        self.fx.write()
        out, v = self.verdicts()
        self.assertEqual(v["E26-1"], "FAIL")
        self.assertIn("weak.T1 5 p ", out)
        self.assertIn("(round 4 loop 6)", out)

    def test_four_sharing_a_pick_still_passes_e26_1(self):
        for t, k in self.fx.weak()[:4]:
            p = list(self.fx.rows[t][k][1])
            p[3] = 6
            self.fx.rows[t][k][1] = tuple(p)
        self.fx.write()
        self.assertEqual(self.verdicts()[1]["E26-1"], "PASS")

    def test_loop_5_in_round_5_three_times_fails_e26_2(self):
        for t, k in self.fx.weak()[4:6]:   # weak deck 1 has it already
            p = list(self.fx.rows[t][k][1])
            p[4] = 5
            self.fx.rows[t][k][1] = tuple(p)
        self.fx.write()
        out, v = self.verdicts()
        self.assertIn("weak.loop5_round5 3 of 7", out)
        self.assertEqual(v["E26-2"], "FAIL")

    def test_backward_side_needs_six_of_seven(self):
        t, k = self.fx.weak()[0]
        self.fx.rows[t][k][3] = 140            # as many neutral bits as the reference, not more
        self.fx.write()
        out, v = self.verdicts()
        self.assertIn("weak.backward_side 6 of 7", out)
        self.assertEqual(v["E26-3"], "PASS")
        t, k = self.fx.weak()[1]
        self.fx.rows[t][k][2] = -0.20027       # forward bias larger than the reference's 0.20026
        self.fx.write()
        out, v = self.verdicts()
        self.assertIn("weak.backward_side 5 of 7", out)
        self.assertEqual(v["E26-3"], "FAIL")

    def test_cost_set_by_a_backward_pick_passes_e26_4(self):
        for k, row in self.fx.rows["v06d"].items():
            if row[0] == 150.0:
                row[0] = 150.0 + 5 * row[1][4]   # round 5 decides the cost
        self.fx.write()
        out, v = self.verdicts(perms=2000)
        self.assertEqual(v["E26-4"], "PASS")
        self.assertIn("v06d round 5", [l for l in out.splitlines() if l.startswith("E26-4")][0])

    def test_cost_set_by_a_forward_pick_fails_e26_4(self):
        for k, row in self.fx.rows["v06d"].items():
            if row[0] == 150.0:
                row[0] = 150.0 + 5 * row[1][1]   # round 2 decides the cost
        self.fx.write()
        out, v = self.verdicts(perms=2000)
        self.assertEqual(v["E26-4"], "FAIL")
        self.assertIn("v06d round 2", [l for l in out.splitlines() if l.startswith("E26-4")][0])


class Refuses(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def assertRefused(self, needle):
        r, _ = run(self.fx)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(needle, r.stderr)

    def test_picks_differ_between_searches(self):
        self.fx.write(second_search_picks={"kci_deck7010": (0, 0, 0, 0, 0, 0)})
        self.assertRefused("differ between the searches")

    def test_another_deck_below_the_reference(self):
        self.fx.rows["v06c"]["kci_deck5040"][0] = 140.9
        self.fx.write()
        self.assertRefused("registered [5014, 5017, 5060]")

    def test_near_set_of_another_size(self):
        self.fx.rows["v06d"]["kci_deck7040"][0] = 142.0
        self.fx.write()
        self.assertRefused("registered 7")

    def test_missing_picks_line(self):
        self.fx.rows["v06d"]["kci_deck7040"][1] = None
        self.fx.write()
        self.assertRefused("no picks line")

    def test_wrong_table(self):
        d = self.fx.dirs["v06d"]
        rows = {k: tuple(v) for k, v in self.fx.rows["v06d"].items()}
        write_block(d, "e025-a-s2", 2, "v06c", rows)
        self.assertRefused("v06d")


if __name__ == "__main__":
    unittest.main()
