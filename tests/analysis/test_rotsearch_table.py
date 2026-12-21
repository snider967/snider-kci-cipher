"""Tests for kci_rotsearch verify-table: the verify-v06d checks on any table, named or explicit."""
import functools, os, re, subprocess, unittest

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
BINARY = os.path.join(ROOT, "build", "kci_rotsearch")
E028_A = os.path.join(ROOT, "docs", "data", "2026-12-19-x86_64", "e028-a-verify14.txt")
V05_VERIFY14 = os.path.join(ROOT, "docs", "data", "2026-12-05-design", "v05-rotsearch-verify-14.txt")
V05 = "8,13,16,14;8,11,16,25;8,5,16,10;8,13,16,2;8,10,16,1;8,3,16,30;8,4,16,25;8,12,16,1"
LOGN = "8"   # 2^8 samples: the values are noise, but they are deterministic, which is all the equalities below need
START = re.compile(r"^  start \((\d),(\d),(\d)\) 3-round max\|eps\| = (\d\.\d{4})")


def frozen(name):
    with open(os.path.join(ROOT, "docs", "data", f"{name}-frozen.txt"), encoding="utf-8") as f:
        return next(l for l in f if l.startswith("table ")).split()[1]


@functools.lru_cache(maxsize=None)
def run(*args, timeout=120):
    """One run of the binary (the output is deterministic, so a repeat is served from the cache). The time limit is far above a
    2^8 run and far below a run that fell back to the default 2^14 sample count on a CI runner."""
    return subprocess.run([BINARY, *args], capture_output=True, text=True, timeout=timeout)


def body(out):
    """The measured lines: everything but the '#' mode line and the '##' section titles, which name the mode and the table."""
    return [l for l in out.splitlines() if l and not l.startswith("#")]


def frame(out):
    """The lines body() drops: the mode line, the section titles and the blank lines, in order. Start lines and values are left out."""
    return [l for l in out.splitlines() if not l or l.startswith("#")]


def starts(out):
    return {m.group(1, 2, 3): m.group(4) for m in map(START.match, out.splitlines()) if m}


@unittest.skipUnless(os.path.exists(BINARY), "build/kci_rotsearch not built (make analysis)")
class VerifyTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v06d = frozen("v06d")
        cls.explicit_v06d = run("verify-table", cls.v06d, LOGN)

    def test_explicit_v06d_equals_the_library_mode(self):
        lib = run("verify-v06d", LOGN)
        self.assertEqual(lib.returncode, 0)
        self.assertEqual(self.explicit_v06d.returncode, 0)
        self.assertEqual(body(self.explicit_v06d.stdout), body(lib.stdout))
        self.assertEqual(len(starts(lib.stdout)), 512)

    def test_names_equal_their_explicit_tables(self):
        for name, spec in (("v05", V05), ("v06c", frozen("v06c")), ("v06d", self.v06d)):
            named = run("verify-table", name, LOGN)
            self.assertEqual(named.returncode, 0, name)
            self.assertIn(f"## given ({spec}) table, all 512 starts", named.stdout)
            self.assertEqual(named.stdout, run("verify-table", spec, LOGN).stdout, name)

    def test_v05_equals_verify_without_the_start_lines(self):
        given = [l for l in body(run("verify-table", "v05", LOGN).stdout) if not START.match(l)]
        self.assertEqual(given, body(run("verify", LOGN).stdout))

    def changed_loop7(self, loop):
        """Start values of the v0.5 table and of the same table with loop 7 replaced. (A v0.5 variant on purpose: no experiment
        measures one, so these tests print nothing a registered run is waiting for.)"""
        loops = V05.split(";")
        self.assertEqual(loops[7], "8,12,16,1")
        loops[7] = loop
        before, after = starts(run("verify-table", V05, LOGN).stdout), starts(run("verify-table", ";".join(loops), LOGN).stdout)
        self.assertEqual((len(before), len(after)), (512, 512))
        return before, after

    def test_a_changed_loop_moves_only_the_starts_that_play_it(self):
        before, after = self.changed_loop7("8,9,16,1")
        moved = [s for s in before if before[s] != after[s]]
        self.assertTrue(all("7" in s for s in moved), moved)
        self.assertGreater(len(moved), 84)   # more than half of the 169 starts that play loop 7

    def test_the_round_3_loop_keeps_its_starts_when_only_rho4_changes(self):
        """The last step of round 3 is b <<<= rho4, which moves bits inside the b words and nothing else, and the figure is a
        maximum over all 512 output bits. So a start that plays the changed loop in round 3 only keeps its value exactly; in
        rounds 1 and 2 the rotation feeds the next round and the value moves."""
        before, after = self.changed_loop7("8,12,16,5")
        moved = [s for s in before if before[s] != after[s]]
        self.assertTrue(all("7" in s[:2] for s in moved), moved)
        self.assertGreater(len(moved), 30)   # of the 120 starts that play loop 7 in round 1 or 2

    def test_sample_count_and_tolerance_follow_the_table(self):
        # an explicit table whose first rotation (8) is not the sample count asked for, so a count read from the table position shows
        for table in (V05, "v05"):
            out = run("verify-table", table, "7", "1.5").stdout
            self.assertRegex(out.splitlines()[0], r"^# KCI-20 rotation search, mode verify-table, N = 2\^7; bar = 1\.50 x ", table)
            self.assertIn("\n## worst start (", out)
            self.assertRegex(out, r"\) at 4 rounds, N = 2\^13\n")

    def test_malformed_counts_refused(self):
        for bad in (["abc"], ["2^14"], ["6x"], ["1.5"], ["0"], ["41"], ["-3"], ["+8"], [" 8"], [""], ["8", "1,5"], ["8", "1.5x"],
                    ["8", "0"], ["8", "0.0"], ["8", "-1"], ["8", "1.0.0"], ["8", "nan"], ["8", "1e0"], ["8", ""], ["8", "1.0", "junk"]):
            r = run("verify-table", "v05", *bad)
            self.assertEqual(r.returncode, 2, bad)
            self.assertEqual(r.stdout, "", bad)
            self.assertIn("verify-table TABLE [log2_samples 1..40 [tolerance > 0]]", r.stderr, bad)

    def test_the_older_modes_keep_their_titles(self):
        """body() drops the mode line, the titles and the blank lines, so they are checked here: verify, verify-v04 and verify-v06d
        print the frame of their committed records (docs/data), apart from the sample count and the worst start."""
        for mode, name in (("verify", "v0.5"), ("verify-v04", "v0.4"), ("verify-v06d", "v0.6 (v06d, the library's kci_loop_rot)")):
            got = frame(run(mode, LOGN).stdout)
            self.assertRegex(got[0], rf"^# KCI-20 rotation search, mode {mode}, N = 2\^8; bar = 1\.00 x ChaCha's 3-round max\|eps\| = 0\.\d{{4}}$")
            self.assertRegex(got[4], r"^## worst start \(\d,\d,\d\) at 4 rounds, N = 2\^14$")
            got[0] = got[4] = "*"
            self.assertEqual(got, ["*", "", f"## {name} table, all 512 starts", "", "*", "",
                                   f"## {name} constant decks, 4 rounds (N = 2^8)"], mode)
        with open(V05_VERIFY14, encoding="utf-8") as f:
            committed = frame(f.read())
        self.assertEqual(frame(run("verify", LOGN).stdout)[1:4], committed[1:4])
        self.assertEqual(frame(run("verify", LOGN).stdout)[5:], [l.replace("2^14", "2^8") for l in committed[5:]])

    def test_malformed_tables_refused(self):
        for bad in ([], ["14"], ["v07"], ["8,11"], [V05 + ";1,1,1,1"], [V05 + ";"], ["0" + V05[1:]], [V05.replace("25", "32", 1)],
                    [" " + V05], [V05.replace(";", " ; ", 1)], [V05.replace(",", ";", 1)]):
            r = run("verify-table", *bad, LOGN)
            self.assertEqual(r.returncode, 2, bad)
            self.assertEqual(r.stdout, "", bad)
            self.assertIn("verify-table v05 | v06c | v06d | a,b,c,d;...", r.stderr, bad)


@unittest.skipUnless(os.path.exists(BINARY) and os.environ.get("KCI_SLOW_TESTS") == "1",
                     "set KCI_SLOW_TESTS=1 (about 6 min on 8 threads) and build kci_rotsearch")
class ReproducesE028(unittest.TestCase):
    """verify-table at N = 2^14 prints the committed E-028 arm A record for v06d, and the v0.5 tool check beside it."""

    @classmethod
    def setUpClass(cls):
        with open(E028_A, encoding="utf-8") as f:
            cls.v06d_part, cls.v05_part = re.split(r"## tool check[^\n]*\n", f.read())

    def test_the_older_modes_print_their_committed_records(self):
        """verify 14 and verify-v06d 14 themselves, whole output: the refactor into verify_table() left every byte where it was."""
        with open(V05_VERIFY14, encoding="utf-8") as f:
            self.assertEqual(run("verify", "14", timeout=900).stdout, f.read())
        wrapper = re.compile(r"^# (E-028 A|started|done)[^\n]*\n", re.M)
        self.assertEqual(run("verify-v06d", "14", timeout=900).stdout, wrapper.sub("", self.v06d_part).rstrip("\n") + "\n")
        self.assertEqual(run("verify", "14", timeout=900).stdout, wrapper.sub("", self.v05_part))

    def test_v06d_every_start(self):
        out = run("verify-table", frozen("v06d"), "14", timeout=900).stdout
        self.assertEqual(body(out), body(self.v06d_part))
        self.assertIn("starts above the bar (0.2072): 6 of 512; worst start (1,1,1) = 0.3414", out)

    def test_v05_summary(self):
        given = [l for l in body(run("verify-table", "v05", "14", timeout=900).stdout) if not START.match(l)]
        self.assertEqual(given, body(self.v05_part))
        self.assertIn("  starts above the bar (0.2072): 0 of 512; worst start (5,0,5) = 0.2009", given)


if __name__ == "__main__":
    unittest.main()
