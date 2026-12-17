"""Tests for tools/analysis/v06d_search.py and kci_compare's explicit --table."""
import math, os, random, subprocess, sys, tempfile, unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "analysis"))
import v06d_search as vs  # noqa: E402
import v06d_confirm as vc  # noqa: E402

BINARY = os.path.join(ROOT, "build", "kci_compare")


def fake_cost(table, deck):
    """A deterministic stand-in for the attack: some decks unmeasurable, ties common (1-bit grid, 7 levels)."""
    r = random.Random(f"{vs.spec(table)}|{deck}").random()
    return math.inf if r > 0.97 else 140 + round(r * 6)   # coarse grid: ties at the worst deck are common


def brute_climb(start, decks, max_candidates):
    """The same search with every deck of every candidate scored: what the pruned search must equal."""
    inc, inc_costs = start, {d: fake_cost(start, d) for d in decks}
    chain, tried = [inc], 0
    while True:
        order = vs.neighbours(inc)
        random.Random(f"{vs.ORDER_SEED}:{vs.spec(inc)}").shuffle(order)
        for cand in order:
            if tried >= max_candidates:
                return chain
            tried += 1
            costs = {d: fake_cost(cand, d) for d in decks}
            if vs.beats(costs, inc_costs):
                inc, inc_costs = cand, costs
                chain.append(inc)
                break
        else:
            return chain


class Space(unittest.TestCase):
    def setUp(self):
        self.v06c = vs.parse(vs.V06C)

    def test_round_trip(self):
        self.assertEqual(vs.spec(self.v06c), vs.V06C)

    def test_matches_frozen_record(self):
        with open(os.path.join(ROOT, "docs", "data", "v06c-frozen.txt")) as f:
            line = next(l for l in f if l.startswith("table "))
        self.assertEqual(line.split()[1], vs.V06C)

    def test_neighbour_count(self):
        self.assertEqual(len(vs.neighbours(self.v06c)), 8 * (2 + 30 + 2 + 30))

    def test_neighbours_differ_in_one_rotation_within_the_space(self):
        ns = vs.neighbours(self.v06c)
        self.assertEqual(len(set(ns)), len(ns))
        for n in ns:
            diffs = [(l, j) for l in range(8) for j in range(4) if n[l][j] != self.v06c[l][j]]
            self.assertEqual(len(diffs), 1)
            l, j = diffs[0]
            if j in (0, 2):
                self.assertIn(n[l][j], (8, 16, 24))
            else:
                self.assertTrue(1 <= n[l][j] <= 31)

    def test_bad_spec(self):
        with self.assertRaises(ValueError):
            vs.parse("8,11,16,3")


class Ranking(unittest.TestCase):
    def test_worst_deck_decides(self):
        self.assertTrue(vs.beats({1: 141, 2: 200}, {1: 140, 2: 300}))

    def test_tie_broken_by_next_worst(self):
        self.assertTrue(vs.beats({1: 140, 2: 150}, {1: 140, 2: 145}))
        self.assertFalse(vs.beats({1: 140, 2: 145}, {1: 140, 2: 145}))

    def test_unmeasurable_counts_as_strongest(self):
        self.assertTrue(vs.beats({1: 141, 2: math.inf}, {1: 141, 2: 190}))


class Pruning(unittest.TestCase):
    DECKS = tuple(range(8))

    def test_pruned_search_takes_the_same_steps(self):
        for budget in (50, 300, 1500):
            chain, _ = vs.climb(vs.Scorer(None, fake_cost), vs.parse(vs.V06C), self.DECKS, budget, report=lambda s: None)
            self.assertEqual([t for t, _ in chain], brute_climb(vs.parse(vs.V06C), self.DECKS, budget))

    def test_tie_at_the_worst_deck_is_not_pruned(self):
        inc = {1: 140.0, 2: 145.0}
        costs = {1: 140.0, 2: 150.0}
        got = vs.try_candidate(vs.Scorer(None, lambda t, d: costs[d]), vs.parse(vs.V06C), inc)
        self.assertEqual(got, costs)

    def test_deck_below_the_worst_stops_scoring(self):
        seen = []
        costs = {1: 139.0, 2: 200.0}
        scorer = vs.Scorer(None, lambda t, d: seen.append(d) or costs[d])
        self.assertIsNone(vs.try_candidate(scorer, vs.parse(vs.V06C), {1: 140.0, 2: 150.0}))
        self.assertEqual(seen, [1])

    def test_pruning_saves_runs(self):
        scorer = vs.Scorer(None, fake_cost)
        vs.climb(scorer, vs.parse(vs.V06C), self.DECKS, 300, report=lambda s: None)
        self.assertLess(scorer.runs, 300 * len(self.DECKS) / 2)

    def test_resume_from_log_repeats_no_run(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "log.jsonl")
            one, _ = vs.climb(vs.Scorer(log, fake_cost), vs.parse(vs.V06C), self.DECKS, 400, report=lambda s: None)
            resumed = vs.Scorer(log, lambda t, k: self.fail("a logged deck was run again"))
            two, _ = vs.climb(resumed, vs.parse(vs.V06C), self.DECKS, 400, report=lambda s: None)
            self.assertEqual([t for t, _ in one], [t for t, _ in two])
            self.assertEqual(resumed.runs, 0)
            with open(log) as f:
                accepts = [l for l in f if '"accept"' in l]
            self.assertEqual(len(accepts), len(one) - 1)


@unittest.skipUnless(os.path.exists(BINARY), "build/kci_compare not built (make analysis)")
class ExplicitTable(unittest.TestCase):
    ARGS = ["--seedx", "1", "pnbtopk", "6", "3", "16", "8", "2", "5017"]

    def run_table(self, table):
        return subprocess.run([BINARY, "--table", table, *self.ARGS], capture_output=True, text=True, check=True).stdout

    def test_explicit_v06c_equals_named_v06c(self):
        named = self.run_table("v06c").replace("pnbtopk.table v06c", "")
        explicit = self.run_table(vs.V06C).replace(f"pnbtopk.table {vs.V06C}", "")
        self.assertEqual(named, explicit)
        self.assertRegex(named, r"topk kci_deck5017 min \d")

    def test_named_v06d_equals_its_frozen_record(self):
        rec = dict(l.split(None, 1) for l in open(os.path.join(ROOT, "docs", "data", "v06d-frozen.txt"), encoding="utf-8")
                   if l.strip() and not l.startswith("#"))
        spec = rec["table"].strip()
        named = self.run_table("v06d").replace("pnbtopk.table v06d", "")
        self.assertEqual(named, self.run_table(spec).replace(f"pnbtopk.table {spec}", ""))
        self.assertNotEqual(named, self.run_table("v06c").replace("pnbtopk.table v06c", ""))

    def test_explicit_table_is_used(self):
        other = vs.spec(vs.neighbours(vs.parse(vs.V06C))[5])
        self.assertNotEqual(self.run_table(other).replace(other, ""), self.run_table(vs.V06C).replace(vs.V06C, ""))

    def test_malformed_tables_refused(self):
        for bad in ("8,11", vs.V06C + ";1,1,1,1", vs.V06C + ";", "0" + vs.V06C[1:], vs.V06C.replace("25", "32", 1)):
            r = subprocess.run([BINARY, "--table", bad, *self.ARGS], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, bad)


class Confirm(unittest.TestCase):
    """Stage 2: the last accepted stage-1 tables, every deck scored, best by the stage-1 rule, stop rule at 141.1."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.stage1 = os.path.join(self.dir.name, "s1.jsonl")
        self.chain = [vs.parse(vs.V06C)]
        for _ in range(4):
            self.chain.append(vs.neighbours(self.chain[-1])[64 * len(self.chain)])   # a different loop each step
        with open(self.stage1, "w") as f:
            f.write('{"table": "x", "deck": 6000, "cost": 150.0}\n')
            for i, t in enumerate(self.chain[1:], 1):
                f.write(f'{{"event": "accept", "step": {i}, "table": "{vs.spec(t)}"}}\n')
            f.write('{"event": "stop", "why": "budget", "steps": 4}\n')

    def tearDown(self):
        self.dir.cleanup()

    def test_takes_the_last_accepted_tables_best_first(self):
        self.assertEqual(vc.stage1_tables(self.stage1, 2), [self.chain[4], self.chain[3]])
        self.assertEqual(vc.stage1_tables(self.stage1, 9), self.chain[:0:-1])

    def test_scores_every_deck_and_picks_by_the_stage1_rule(self):
        tables = vc.stage1_tables(self.stage1, 4)
        full = {vs.spec(t): {d: fake_cost(t, d) for d in vc.DECKS} for t in tables}
        want = max(tables, key=lambda t: sorted(full[vs.spec(t)].values()))
        for order in (tables, tables[::-1]):   # the best is not always first
            sc = vc.vs.Scorer(None, fake_cost)
            best, costs, _ = vc.confirm(sc, order, report=lambda s: None)
            self.assertEqual(sc.runs, 4 * len(vc.DECKS))   # no pruning
            self.assertEqual(best, want)
            self.assertEqual(costs, full[vs.spec(want)])

    def test_summary_and_stop_rule_threshold(self):
        s = vc.summary({6000: 141.1, 6001: 141.0, 6002: math.inf, 6003: 140.9})
        self.assertEqual((s["worst"], s["worst_deck"], s["below_ref"]), (140.9, 6003, 2))   # 141.1 itself is not below
        self.assertEqual(vc.summary({6000: 141.1, 6001: 150.0})["below_ref"], 0)

    def test_resume_reruns_nothing(self):
        log = os.path.join(self.dir.name, "s2.jsonl")
        tables = vc.stage1_tables(self.stage1, 2)
        vc.confirm(vc.vs.Scorer(log, fake_cost), tables, report=lambda s: None)
        again = vc.vs.Scorer(log, lambda t, d: self.fail("reran a deck"))
        vc.confirm(again, tables, report=lambda s: None)
        self.assertEqual(again.runs, 0)


if __name__ == "__main__":
    unittest.main()
