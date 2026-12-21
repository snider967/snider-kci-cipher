"""`kci_trails.py --table`: trail bounds for a table given on the command line.

Three layers. The parsers and the command line run under the standard library alone: pysat is replaced by empty modules
while the tool is loaded and the solver by a stand-in, so CI (no pysat) pins the printed format against the committed E-028
record and checks that the table given is the one handed to the solver. The tests that solve anything need pysat with
cadical195 and are skipped without it. The check against E-028's committed weights is opt-in (KCI_SLOW_TESTS=1, about
2 minutes on 8 threads):
    KCI_SLOW_TESTS=1 .venv/bin/python -I -m unittest discover -s tests/analysis -k TrailsTable
"""
import contextlib
import importlib.util
import io
import os
import re
import subprocess
import sys
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "tools", "analysis", "kci_trails.py")
DATA = os.path.join(ROOT, "docs", "data", "2026-12-19-x86_64")
E028_LIN = os.path.join(DATA, "e028-b2-trails-3r-v06d-all512-lin.txt")
SLOW = os.environ.get("KCI_SLOW_TESTS") == "1"
ALL512 = [f"{a},{b},{c}" for a in range(8) for b in range(8) for c in range(8)]


def frozen(name):
    """The table line of a frozen record (docs/data/<name>-frozen.txt)."""
    with open(os.path.join(ROOT, "docs", "data", f"{name}-frozen.txt"), encoding="utf-8") as f:
        return next(line.split(None, 1)[1].strip() for line in f if line.startswith("table "))


V06C, V06D = frozen("v06c"), frozen("v06d")
CHANGED = V06D.replace(";8,25,16,25;", ";8,7,16,19;")     # loop 1 replaced by a set no table carries


def load_tool():
    """Import kci_trails.py. Without pysat the three names it imports are stand-ins: nothing loaded this way solves."""
    stubs = {}
    try:
        import pysat.solvers  # noqa: F401
    except ImportError:
        for name, attr in (("pysat", None), ("pysat.card", "ITotalizer"), ("pysat.formula", "IDPool"), ("pysat.solvers", "Solver")):
            stubs[name] = types.ModuleType(name)
            if attr:
                setattr(stubs[name], attr, None)
    with mock.patch.dict(sys.modules, stubs), mock.patch.object(sys, "path", list(sys.path)):
        spec = importlib.util.spec_from_file_location("kci_trails_under_test", TOOL)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class TrailsTableParsing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = load_tool()

    def test_frozen_records_use_the_tool_format(self):
        for spec in (V06C, V06D):
            self.assertRegex(spec, r"^\d+(,\d+){3}(;\d+(,\d+){3}){7}$")
        self.assertNotEqual(CHANGED, V06D)

    def test_explicit_table(self):
        table, label = self.t.parse_table(V06D)
        self.assertEqual(label, "given")
        self.assertEqual(table, [tuple(q) for q in self.t.kci_ref.FROZEN])
        self.assertEqual(";".join(",".join(map(str, q)) for q in table), V06D)

    def test_named_tables(self):
        for name, want in self.t.OTHER_TABLES.items():
            table, label = self.t.parse_table(name)
            self.assertEqual((table, label), ([tuple(q) for q in want], name))
        self.assertEqual(self.t.parse_table("v06c")[0], self.t.parse_table(V06C)[0])

    def test_a_bare_deck_is_played_on_the_given_table(self):
        given = self.t.parse_table(V06C)
        rots, name = self.t.parse_deck("1,2,7", 3, given)
        self.assertEqual(name, "given deck 1,2,7")
        self.assertEqual(rots, self.t.parse_deck("v06c:1,2,7", 3)[0])
        self.assertNotEqual(rots, self.t.parse_deck("1,2,7", 3)[0])       # v06c and v06d differ in loops 1, 2 and 7
        named = self.t.parse_deck("1,2,7", 3, self.t.parse_table("v06c"))
        self.assertEqual(named, self.t.parse_deck("v06c:1,2,7", 3))        # a named --table prints like the prefix

    def test_a_changed_loop_reaches_the_rotations(self):
        rots, _ = self.t.parse_deck("0,1,2", 3, self.t.parse_table(CHANGED))
        self.assertEqual(rots, [(8, 11, 16, 3), (8, 7, 16, 19), (8, 13, 16, 10)])

    def test_prefixed_and_chacha_decks_keep_their_own_table(self):
        given = self.t.parse_table(V06C)
        self.assertEqual(self.t.parse_deck("v05:1,2,7", 3, given), self.t.parse_deck("v05:1,2,7", 3))
        self.assertEqual(self.t.parse_deck("chacha", 3, given), self.t.parse_deck("chacha", 3))

    def test_without_a_table_nothing_changes(self):
        rots, name = self.t.parse_deck("3,3,7", 4)
        f = self.t.kci_ref.FROZEN
        self.assertEqual((rots, name), ([tuple(f[3]), tuple(f[3]), tuple(f[7]), tuple(f[3])], "deck 3,3,7,3"))
        self.assertEqual(self.t.parse_deck("3,3,7", 4, None), (rots, name))

    def test_a_loop_outside_0_to_7_is_refused(self):
        for spec in ("8", "0,8,1", "-1", "1,-1"):
            for given in (None, self.t.parse_table(V06C)):
                with self.subTest(spec=spec, given=given is not None):
                    with self.assertRaises(self.t.DeckError):
                        self.t.parse_deck(spec, 3, given)

    def test_malformed_tables_are_refused(self):
        loops = V06D.split(";")
        bad = ["", "v07", "given", "chacha", "v05:", ";".join(loops[:7]), ";".join(loops + loops[:1]), V06D + ";", ";" + V06D,
               V06D + ",1", V06D + "\n",
               V06D.replace("8,11,16,3", "8,11,16"), V06D.replace("8,11,16,3", "8,11,16,3,3"),
               V06D.replace("8,11,16,3", "0,11,16,3"), V06D.replace("8,11,16,3", "32,11,16,3"),
               V06D.replace("8,11,16,3", "-8,11,16,3"), V06D.replace("8,11,16,3", "+8,11,16,3"),
               V06D.replace("8,11,16,3", " 8,11,16,3"), V06D.replace("8,11,16,3", "8,,16,3"),
               V06D.replace("8,11,16,3", "8,1_1,16,3"), V06D.replace("8,11,16,3", "\u0668,11,16,3"),
               V06D.replace("8,11,16,3", "8.0,11,16,3"), V06D.replace("8,11,16,3", "0x8,11,16,3"),
               V06D.replace(";", ":"), V06D.replace(";", " ")]
        for spec in bad:
            with self.subTest(spec=spec):
                with self.assertRaises(ValueError):
                    self.t.parse_table(spec)


class TrailsTableCommandLine(unittest.TestCase):
    """main() with the solver replaced by a stand-in that answers weight 6, per round [2, 0, 4], in 13.8 s for every case:
    what is printed, and which rotations reach the solver."""

    @classmethod
    def setUpClass(cls):
        cls.t = load_tool()
        with open(E028_LIN, encoding="utf-8") as f:
            cls.committed = f.read().split("\n")

    def call(self, *argv):
        """(exit status, stdout, stderr, [(key, rots)] handed to the solver)."""
        seen = []

        def fake(cases, input_mode, max_w=None, timeout=None, jobs=None, start_w=0, on_event=None, search="up", kind="diff", matsui=False):
            out = {}
            for key, rots in cases:
                seen.append((key, rots))
                out[key] = (6, 6, {"round_weights": [2, 0, 4], "states": [[0] * 16] * (len(rots) + 1)}, 13.8, False)
                if on_event:
                    on_event(key, "done", out[key])
            return out

        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(self.t, "run_cases", fake), mock.patch.object(sys, "argv", ["kci_trails.py", *argv]), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                rc = self.t.main()
            except SystemExit as e:
                rc = e.code
        return rc, stdout.getvalue(), stderr.getvalue(), seen

    def test_without_a_table_the_e028_format_is_unchanged(self):
        """The registered E-028 command line, byte for byte: the header and the result lines of the committed record."""
        rc, out, _, seen = self.call("table", "3", *ALL512, "--kind", "lin", "--max", "6", "--jobs", "8")
        lines = out.split("\n")
        self.assertEqual(rc, 0)
        self.assertEqual(lines[0], self.committed[2])
        self.assertEqual(lines[0], "3 round(s), input full, time limit None s per case, 512 cases")
        # the stand-in answers one trail shape and one time for every case; the committed record has two shapes and 512 times
        retimed = {re.sub(r"per round \[[^\]]*\]\s+[0-9.]+ s$", "per round [2, 0, 4]   13.8 s", l) for l in self.committed[3:515]}
        self.assertEqual(len(retimed), 512)
        self.assertEqual(len(lines), 514)                       # header, 512 results, the empty string after the last newline
        self.assertEqual(set(lines[1:513]), retimed)
        self.assertIn("  deck 0,0,7                 mixed              6       per round [2, 0, 4]   13.8 s", self.committed)
        f = [tuple(q) for q in self.t.kci_ref.FROZEN]
        self.assertEqual(dict(seen)["1,2,7"], [f[1], f[2], f[7]])

    def test_the_table_given_is_named_and_reaches_the_solver(self):
        rc, out, _, seen = self.call("table", "3", "1,1,1", "0,1,2", "v05:1,1,1", "chacha", "--table", CHANGED)
        lines = out.split("\n")
        self.assertEqual(rc, 0)
        self.assertEqual(lines[0], f"3 round(s), input full, time limit None s per case, 4 cases, table {CHANGED}")
        self.assertEqual(lines[1], "  given deck 1,1,1           (8, 7, 16, 19)     6       per round [2, 0, 4]   13.8 s")
        self.assertEqual(lines[2], "  given deck 0,1,2           mixed              6       per round [2, 0, 4]   13.8 s")
        self.assertTrue(lines[3].startswith("  v05 deck 1,1,1             (8, 11, 16, 25) "), lines[3])
        self.assertTrue(lines[4].startswith("  ChaCha                     (16, 12, 8, 7) "), lines[4])
        got = dict(seen)
        self.assertEqual(got["1,1,1"], [(8, 7, 16, 19)] * 3)
        self.assertEqual(got["0,1,2"], [(8, 11, 16, 3), (8, 7, 16, 19), (8, 13, 16, 10)])
        self.assertEqual(got["v05:1,1,1"], [(8, 11, 16, 25)] * 3)
        self.assertEqual(got["chacha"], [(16, 12, 8, 7)] * 3)

    def test_the_default_deck_list_plays_the_given_table(self):
        rc, out, _, seen = self.call("table", "1", "--table", CHANGED)
        self.assertEqual(rc, 0)
        self.assertEqual(dict(seen)["1"], [(8, 7, 16, 19)])
        self.assertEqual(len(seen), 9)
        self.assertEqual(out.split("\n")[0], f"1 round(s), input full, time limit None s per case, 9 cases, table {CHANGED}")

    def test_best_plays_the_given_table(self):
        rc, out, _, seen = self.call("best", "2", "1", "--kind", "lin", "--table", CHANGED)
        self.assertEqual(rc, 0)
        self.assertEqual(out.split("\n")[0], "2 round(s), given deck 1,1, input full, rotations [(8, 7, 16, 19), (8, 7, 16, 19)]")
        self.assertEqual(seen, [(0, [(8, 7, 16, 19)] * 2)])
        rc, out, _, seen = self.call("best", "2", "1", "--kind", "lin")
        self.assertEqual(out.split("\n")[0], "2 round(s), deck 1,1, input full, rotations [(8, 25, 16, 25), (8, 25, 16, 25)]")
        self.assertEqual(seen, [(0, [(8, 25, 16, 25)] * 2)])

    def test_a_named_table_prints_like_its_prefix(self):
        _, named, _, seen_named = self.call("table", "3", "1,2,7", "--table", "v05")
        _, prefixed, _, seen_prefixed = self.call("table", "3", "v05:1,2,7")
        self.assertEqual(named.split("\n")[1], prefixed.split("\n")[1])
        self.assertEqual(seen_named[0][1], seen_prefixed[0][1])
        self.assertTrue(named.split("\n")[0].endswith(", 1 cases, table " + ";".join(
            ",".join(map(str, q)) for q in self.t.OTHER_TABLES["v05"])))

    def test_a_malformed_table_or_deck_stops_before_any_search(self):
        for argv in (("table", "1", "0", "--table", V06D + ";"), ("best", "1", "0", "--table", "v07"),
                     ("table", "1", "0", "8"), ("best", "1", "-1", "--table", V06D)):
            with self.subTest(argv=argv):
                rc, out, err, seen = self.call(*argv)
                self.assertEqual((rc, out, seen), (2, "", []))
                self.assertRegex(err, r"8 loops of 4, each 1\.\.31|a loop is 0\.\.7")


class WithSolver:
    """Mixin for the tests that solve: finds an interpreter with pysat and cadical195 (the project venv, else this one)."""

    @classmethod
    def setUpClass(cls):
        cls.py = None
        for exe in (os.path.join(ROOT, ".venv", "bin", "python"), sys.executable):
            if not os.path.exists(exe):
                continue
            try:
                r = subprocess.run([exe, "-I", "-c", "from pysat.solvers import Solver; Solver(name='cadical195').delete()"],
                                   capture_output=True, timeout=60)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if r.returncode == 0:
                cls.py = exe
                break
        if cls.py is None:
            raise unittest.SkipTest("needs pysat with cadical195 (the project venv)")

    def run_tool(self, *args, timeout=120):
        return subprocess.run([self.py, "-I", TOOL, *args], capture_output=True, text=True, timeout=timeout)


def weights(text, name="given deck"):
    """{picks: weight} from the result lines of a `table` run."""
    return {m.group(1): int(m.group(2)) for m in
            (re.match(rf"  {name} (\S+)\s+(?:mixed|\([^)]*\))\s+(\d+)\s+per round ", l) for l in text.splitlines()) if m}


class TrailsTableRuns(WithSolver, unittest.TestCase):
    def test_explicit_v06d_equals_the_default(self):
        plain = self.run_tool("table", "1", "0", "1", "7", "chacha", "--kind", "lin", "--jobs", "2")
        given = self.run_tool("table", "1", "0", "1", "7", "chacha", "--kind", "lin", "--jobs", "2", "--table", V06D)
        self.assertEqual((plain.returncode, given.returncode), (0, 0), plain.stderr + given.stderr)
        self.assertEqual(plain.stdout.splitlines()[0] + ", table " + V06D, given.stdout.splitlines()[0])
        self.assertEqual(weights(plain.stdout, "deck"), weights(given.stdout))
        self.assertEqual(sum("given deck" in line for line in given.stdout.splitlines()), 3)   # ChaCha keeps its name

    def test_the_answer_follows_the_table(self):
        """A case whose minimum weight depends on the rotations: one round, nonce-only input, differential. Loop 1 of v06d
        gives 3; with loop 1 = (16,16,16,16) it is 2. So a --table that was ignored would show."""
        soft = V06D.replace(";8,25,16,25;", ";16,16,16,16;")
        args = ("table", "1", "1", "--input", "nonce", "--kind", "diff", "--jobs", "1")
        plain, given = self.run_tool(*args), self.run_tool(*args, "--table", soft)
        self.assertEqual((plain.returncode, given.returncode), (0, 0), plain.stderr + given.stderr)
        self.assertEqual(weights(plain.stdout, "deck"), {"1": 3})
        self.assertEqual(weights(given.stdout), {"1": 2})

    def test_a_malformed_table_stops_before_any_search(self):
        r = self.run_tool("table", "1", "0", "--table", V06D + ";")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")
        self.assertIn("8 loops of 4, each 1..31", r.stderr)


@unittest.skipUnless(SLOW, "opt-in (KCI_SLOW_TESTS=1)")
class TrailsTableReproducesE028(WithSolver, unittest.TestCase):
    """The explicit frozen v06d through --table proves the committed E-028 weights for the same starts. (ChaCha20 and v0.5
    have the same weights, so this shows the path still proves 12 and 6, not that --table is honoured: that is
    test_the_answer_follows_the_table and the command-line tests.)"""
    STARTS = ("1,1,1", "0,1,1", "5,0,5", "7,7,7")

    def committed(self, fname):
        with open(os.path.join(DATA, fname), encoding="utf-8") as f:
            want = weights(f.read(), "deck")
        self.assertEqual(len(want), 512)
        return want

    def measured(self, *extra):
        r = self.run_tool("table", "3", *self.STARTS, "--table", V06D, "--jobs", "4", *extra, timeout=1800)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = weights(r.stdout)
        self.assertEqual(sorted(got), sorted(self.STARTS), r.stdout)
        return got

    def test_linear_weights(self):
        want, got = self.committed("e028-b2-trails-3r-v06d-all512-lin.txt"), self.measured("--kind", "lin", "--max", "6")
        self.assertEqual(got, {s: want[s] for s in self.STARTS})
        self.assertEqual(set(got.values()), {6})

    def test_differential_weights(self):
        want, got = self.committed("e028-b-trails-3r-v06d-all512-diff.txt"), self.measured("--kind", "diff", "--max", "12")
        self.assertEqual(got, {s: want[s] for s in self.STARTS})
        self.assertEqual(set(got.values()), {12})


if __name__ == "__main__":
    unittest.main()
