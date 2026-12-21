"""Tests for tools/analysis/e029_score.py (E-029). Every variant file here is synthetic: E-028's committed v06d record with
the mode line and titles rewritten for the variant's table and the values of chosen starts replaced by made-up figures. No
loop 1 variant is measured, and nothing here prints a figure the experiment is waiting for.

run: python3 -I -m unittest discover -s tests/analysis
"""
import contextlib
import importlib.util
import io
import os
import re
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "tools", "analysis", "e029_score.py")
_spec = importlib.util.spec_from_file_location("e029_score", SCRIPT)
e029 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e029)

V06D = "8,11,16,3;8,25,16,25;8,13,16,10;8,11,16,14;8,5,16,21;8,13,16,17;8,13,16,23;8,13,16,31"
BASE, REPAIR, P11, E11 = (8, 25, 16, 25), (8, 11, 16, 25), (8, 25, 16, 11), (8, 11, 16, 11)
LOOP1 = [(a, b, c) for a in range(8) for b in range(8) for c in range(8) if 1 in (a, b, c)]
ROUND3 = [s for s in LOOP1 if s[2] == 1 and s[0] != 1 and s[1] != 1]
OPTION_A = [("v06d", BASE), ("r11", REPAIR), ("p11", P11), ("e11", E11)]


def rot_text(rot):
    return ",".join(map(str, rot))


def path(d, name):
    return os.path.join(d, name)


def bias_file(d, label, rot, n, values=None, default=None, r3="0.1100", done=True, mode="verify-table", table=None, bar=None,
              edit=None):
    """Write e029-LABEL-N.txt: E-028's record for N with the variant's mode line and titles. `default` replaces the value of
    every start that plays loop 1 in round 1 or 2, `r3` that of the 49 starts that play it in round 3 only (kept as E-028's
    when rho2 = 25, as the code requires), `values` {start: text} individual starts; the summary line is rebuilt to agree.
    `edit(text)` changes the finished text."""
    with open(e029.E028[n], encoding="utf-8") as f:
        src = f.read().split("## tool check")[0].split("\n")
    table = table or e029.table_spec(rot)
    vals = {}
    if default is not None:
        vals = {s: default for s in LOOP1 if s not in ROUND3}
        if rot[1] != 25:
            vals.update({s: r3 for s in ROUND3})
    vals.update(values or {})
    barf = float(e029.BAR[n])
    out, flagged, top = [], 0, ("", None)
    for line in src:
        if line.startswith(("# E-028", "# started", "# done")):
            continue
        m = e029.START.match(line)
        if m:
            s = tuple(int(x) for x in m.group(1, 2, 3))
            v = vals.get(s, m.group(4))
            above = float(v) > barf
            flagged += above
            if v > top[0]:
                top = (v, s)
            line = "  start (%d,%d,%d) 3-round max|eps| = %s%s" % (*s, v, "  ABOVE the bar" if above else "")
        out.append(line)
    text = "\n".join(out).rstrip("\n") + "\n"
    text = text.replace("mode verify-v06d", "mode " + mode).replace(e029.E028_NAME, f"given ({table})")
    if bar:
        text = text.replace(f"= {e029.BAR[n]}\n", f"= {bar}\n", 1)
    text = re.sub(r"  starts above the bar \((\d\.\d{4})\): \d+ of 512; worst start \(\d,\d,\d\) = \d\.\d{4}",
                  lambda m: "  starts above the bar (%s): %d of 512; worst start (%d,%d,%d) = %s" % (m.group(1), flagged, *top[1], top[0]), text)
    if edit:
        text = edit(text)
    head = f"# E-029 {label}: kci_rotsearch verify-table {table} {n}\n# started 2026-12-22T00:00Z, x86_64, 8 threads, gcc, commit abcdef0\n"
    with open(path(d, f"e029-{label}-{n}.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(head + text + ("# done 2026-12-22T00:02Z\n" if done else ""))


def trail_file(d, label, rot, kind, weights=None, cases=None, done=True, table=None, max_w=None, first=None, raw=None):
    """Write e029-LABEL-trails-KIND.txt. weights {start: int (proven), 'above' (MAX+1..None)}; raw {start: text after the name}."""
    want = e029.WANT[kind]
    cases = LOOP1 if cases is None else cases
    table = table or e029.table_spec(rot)
    lines = [f"# E-029 {label} trails: kci_trails.py table 3 <169 starts that play loop 1> --table {table} --kind {kind} "
             f"--max {want if max_w is None else max_w} --jobs 8 (3 rounds, input full)",
             "# started 2026-12-22T01:00Z, x86_64, 8 threads, gcc, commit abcdef0",
             first or f"3 round(s), input full, time limit None s per case, {len(cases)} cases, table {table}"]
    for s in cases:
        w = (weights or {}).get(s, want)
        name = "given deck %d,%d,%d" % s
        out = (raw or {}).get(s) or (f"{want + 1:3d}..None (time limit; best trail per round -)" if w == "above" else f"{w:3d}       per round [2, 0, 4]")
        lines.append(f"  {name:<26} {'mixed':<16} {out}   12.3 s")
    with open(path(d, f"e029-{label}-trails-{kind}.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n" + ("# done 2026-12-22T02:00Z\n" if done else ""))


def variants_file(d, rows, marked=()):
    with open(path(d, "e029-variants.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# label loop-1\n" + "".join(f"{l} {rot_text(r)}{' trails' if l in marked else ''}\n" for l, r in rows))


def main(*argv):
    """e029.main with its output kept off the test log: (exit status, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = e029.main(list(argv))
    return rc, out.getvalue(), err.getvalue()


def report(d):
    buf = io.StringIO()
    complete = e029.score(d, lambda s: print(s, file=buf))
    return complete, buf.getvalue()


class Helpers(unittest.TestCase):
    def test_table_and_starts(self):
        self.assertEqual(e029.table_spec(BASE), V06D)
        self.assertEqual(e029.table_spec(REPAIR), V06D.replace(";8,25,16,25;", ";8,11,16,25;"))
        starts = e029.loop1_starts()
        self.assertEqual(len(starts), 169)
        self.assertEqual(starts, LOOP1)
        self.assertEqual(len(ROUND3), 49)
        self.assertEqual([s for s in LOOP1 if e029.round3_only(s)], ROUND3)
        self.assertEqual((e029.tt("0.2072"), e029.tt("1.0000"), e029.tt("0.0009")), (2072, 10000, 9))
        for bad in ("8,11,16", "8,11,16,32", "0,11,16,25", "8, 11,16,25", "8,11,16,25,1", "a,b,c,d", ""):
            with self.assertRaises(e029.Void):
                e029.parse_rot(bad)

    def test_the_e028_records_parse_as_recorded(self):
        r14, r18 = e029.e028(14), e029.e028(18)
        self.assertEqual((r14["over"], r14["worst"]), (6, ((1, 1, 1), "0.3414")))
        self.assertEqual((r18["over"], r18["worst"]), (6, ((1, 1, 1), "0.3431")))
        self.assertEqual(r14["starts"][(2, 5, 1)], ("0.2152", True))
        self.assertEqual(r14["four"], ("0.0042", "0.0059", "0.0041"))
        pos = e029.by_position(r18)          # the grouping of E-028's results note, post hoc item 1
        self.assertEqual(pos[()], ((7, 2, 2), "0.1458", 343))    # the note names (7,2,7): four starts print 0.1458, the first is named
        self.assertEqual(r18["starts"][(7, 2, 7)][0], "0.1458")
        self.assertEqual(pos[(3,)], ((2, 5, 1), "0.2150", 49))
        self.assertEqual(pos[(2, 3)], ((5, 1, 1), "0.2567", 7))
        self.assertEqual(pos[(1, 2, 3)], ((1, 1, 1), "0.3431", 1))
        self.assertEqual(sorted(len(p) for p in pos), [0, 1, 1, 1, 2, 2, 2, 3])

    def test_the_records_the_predictions_lean_on(self):
        self.assertEqual(e029.v06c_worst(), "0.1666")            # retune3's summary of the table that became v06c
        with open(os.path.join(ROOT, "docs", "data", "v06c-frozen.txt"), encoding="utf-8") as f:
            v06c = next(line.split(None, 1)[1].strip() for line in f if line.startswith("table "))
        mine = e029.table_spec(REPAIR).split(";")                 # the named repair is v06c but for rho4 of loops 2 and 7
        self.assertEqual([i for i, (a, b) in enumerate(zip(mine, v06c.split(";"))) if a != b], [2, 7])
        self.assertEqual([m.split(",")[:3] for m in mine], [c.split(",")[:3] for c in v06c.split(";")])
        self.assertEqual(len(e029.shared_with_v06c(REPAIR)), 288)
        self.assertEqual(sum(1 in s for s in e029.shared_with_v06c(REPAIR)), 113)
        self.assertEqual(len(e029.shared_with_v06c(E11)), 200)
        self.assertEqual(e029.shared_with_v06c(P11), [])
        for s in [(1, 1, 1), (5, 1, 1), (7, 1, 1), (6, 1, 1), (1, 1, 4), (2, 5, 1)]:      # v06d's six failing starts
            self.assertTrue(e029.e028(14)["starts"][s][1] and e029.e028(18)["starts"][s][1])
        self.assertEqual(sum(above for _, above in e029.e028(14)["starts"].values()), 6)

    def test_main_subcommands(self):
        self.assertEqual(main("table", "8,11,16,25"), (0, V06D.replace(";8,25,16,25;", ";8,11,16,25;") + "\n", ""))
        rc, out, err = main("table", "8,11,16,99")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("VOID", err)
        rc, out, _ = main("starts")
        self.assertEqual((rc, len(out.split())), (0, 169))
        self.assertEqual(main("--help")[0], 2)
        self.assertEqual(main("list", "a", "b")[0], 2)


class Variants(unittest.TestCase):
    def test_what_a_list_may_hold(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertRaises(e029.Void, e029.read_variants, d)                       # no list
            for rows in ([("r11", REPAIR)], [("v06d", REPAIR)], OPTION_A + [("again", REPAIR)], OPTION_A + [("r11", (8, 3, 16, 25))],
                         OPTION_A + [("x", (16, 3, 16, 25))], OPTION_A + [("x", (8, 3, 24, 25))], OPTION_A + [("3x", (8, 3, 16, 25))]):
                variants_file(d, rows)
                self.assertRaises(e029.Void, e029.read_variants, d)
            variants_file(d, OPTION_A, marked=("v06d",))                              # the baseline has its trail record already
            self.assertRaises(e029.Void, e029.read_variants, d)
            variants_file(d, OPTION_A, marked=("r11",))
            self.assertEqual(e029.read_variants(d), (OPTION_A, ["r11"]))
            self.assertEqual(main("list", d)[1], "v06d 8,25,16,25\nr11 8,11,16,25\np11 8,25,16,11\ne11 8,11,16,11\n")
            for extra in ("Bad_Label 8,3,16,25\n", "x3 8,3,16,25 trail\n", "x3 8,3,16,25 trails more\n", "x3\n"):
                variants_file(d, OPTION_A)
                with open(path(d, "e029-variants.txt"), "a", encoding="utf-8") as f:
                    f.write(extra)
                self.assertRaises(e029.Void, e029.read_variants, d)


class Case(unittest.TestCase):
    marked = ("r11",)
    rows = OPTION_A

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        variants_file(self.d, self.rows, self.marked)

    def tearDown(self):
        self.tmp.cleanup()

    def bias(self, label, n, **kw):
        bias_file(self.d, label, dict(self.rows)[label], n, **kw)

    def both(self, label, **kw):
        for n in (14, 18):
            self.bias(label, n, **kw)

    def clear(self):
        for name in os.listdir(self.d):
            if name != "e029-variants.txt":
                os.remove(path(self.d, name))

    def text(self):
        return report(self.d)[1]

    def void(self, fragment):
        with self.assertRaises(e029.Void) as cm:
            report(self.d)
        self.assertIn(fragment, str(cm.exception))
        rc, out, err = main(self.d)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("VOID", err)
        self.assertEqual(main("check", self.d)[0], 2)


class TwoByTwo(Case):
    def full(self):
        """The 2 x 2 complete: the repair and the equal pair at 11 pass, rho2 = 25 with rho4 = 11 still fails."""
        self.bias("v06d", 14)
        self.both("r11", default="0.1200")
        self.both("e11", default="0.1300")
        self.bias("p11", 14, default="0.1500", values={(1, 1, 1): "0.3000", (5, 1, 1): "0.2500"})
        self.bias("p11", 18, default="0.1500", values={(1, 1, 1): "0.2900", (5, 1, 1): "0.2500"})

    def test_only_the_baseline_so_far(self):
        self.bias("v06d", 14)
        complete, text = report(self.d)
        self.assertFalse(complete)
        self.assertIn("v06d         8,25,16,25      6 of 512  (1,1,1) 0.3414         6 of 512  (1,1,1) 0.3431       no", text)
        self.assertIn("missing e029-r11-14 e029-p11-14 e029-e11-14\n", text)
        self.assertIn("E29-1 loop 1 = (8,11,16,25) meets the bias bar at both N: not scored yet", text)
        self.assertIn("E29-7 (8,11,16,25) proves 12 and 6 or more on all 169 starts that play loop 1: not scored yet", text)
        self.assertEqual(main("need18", self.d)[0], 1)
        self.assertEqual(main("trailsdue", self.d), (0, "", ""))
        self.assertEqual(main("check", self.d), (0, "", ""))

    def test_an_unfinished_file_is_missing_not_void(self):
        self.bias("v06d", 14)
        self.bias("r11", 14, default="0.1200", done=False)
        complete, text = report(self.d)
        self.assertFalse(complete)
        self.assertIn("e029-r11-14", text.split("missing ")[1])

    def test_the_two_by_two_complete_but_for_the_trail_arm(self):
        self.full()
        complete, text = report(self.d)
        self.assertFalse(complete)                                  # r11 meets the bias bar and is marked: its trail files are owed
        self.assertIn("missing e029-r11-trails-lin e029-r11-trails-diff\n", text)
        self.assertRegex(text, r"r11 +8,11,16,25 +0 of 512  \(5,7,0\) 0\.1488 +0 of 512  \(7,2,2\) 0\.1458 +yes\n")
        self.assertRegex(text, r"p11 +8,25,16,11 +3 of 512  \(1,1,1\) 0\.3000 +3 of 512  \(1,1,1\) 0\.2900 +no\n")
        self.assertRegex(text, r"e11 +8,11,16,11 +0 of 512 .* 0 of 512 .* yes\n")
        for line in ("E29-1 loop 1 = (8,11,16,25) meets the bias bar at both N: PASS",
                     "E29-2 (8,25,16,11): start (1,1,1) is above the bar at both N: PASS",
                     "E29-3 (8,25,16,11): start (1,1,1) is below v06d's by more than 0.022 at 2^14 and 0.006 at 2^18: PASS",
                     "E29-4 the equal pair (8,11,16,11) meets the bias bar at both N: PASS",
                     "E29-7 (8,11,16,25) proves 12 and 6 or more on all 169 starts that play loop 1: not scored yet",
                     "single-rotation repairs (8,x,16,25) meeting the bias bar at both N: r11 (8,11,16,25)\n",
                     "other variants meeting it (two rotations changed): e11 (8,11,16,11)\n",
                     "r11 (8,11,16,25): bias bar yes, trail bars pending\n",
                     "rho2 = 25:  rho4 = 11: 3 above, worst 0.3000, (1,1,1) 0.3000 / 3 above, worst 0.2900, (1,1,1) 0.2900"
                     "   |   rho4 = 25: 6 above, worst 0.3414, (1,1,1) 0.3414 / 6 above, worst 0.3431, (1,1,1) 0.3431",
                     "rho2 = 11:  rho4 = 11: 0 above, worst 0.1488, (1,1,1) 0.1300 / 0 above, worst 0.1458, (1,1,1) 0.1300"
                     "   |   rho4 = 25: 0 above, worst 0.1488, (1,1,1) 0.1200 / 0 above, worst 0.1458, (1,1,1) 0.1200",
                     "r11 lin: not finished\nr11 diff: not finished\n",
                     "r11: (5,7,0) r=4 max|eps| 0.0042, threshold 0.0059, ChaCha20 0.0041\n",
                     "r11: 0.1488 / 0.1458; no higher than v0.5's at both: yes\n",
                     "x = 11: yes; (8,11,16,25): yes\n",
                     "r11: 288 starts, largest 0.1379 at 2^14: consistent\ne11: 200 starts, largest 0.1379 at 2^14: consistent\n"):
            self.assertIn(line, text)
        for absent in ("E29-5", "E29-6", "E29-8", "## rho2 row", "## rho4 row", "over the bar at 2^14 by"):
            self.assertNotIn(absent, text)                          # no row in option A
        self.assertIn("round 3 (49): (2,5,1) 0.2152 / (2,5,1) 0.2150", text.split("\np11: ")[1].split("\n")[0])
        self.assertIn("round 3 (49): (0,0,1) 0.1100 / (0,0,1) 0.1100", text.split("\nr11: ")[1].split("\n")[0])
        self.assertEqual(main(self.d)[0], 1)
        self.assertEqual(main("need18", self.d), (0, "r11\np11\ne11\n", ""))
        self.assertEqual(main("trailsdue", self.d), (0, "r11\n", ""))

    def test_the_trail_arm(self):
        self.full()
        trail_file(self.d, "r11", REPAIR, "lin")
        self.assertIn("r11 lin: 169 of 169 prove 6, 0 prove more, 0 less\nr11 diff: not finished\n", self.text())
        self.assertIn("all 169 starts that play loop 1: not scored yet", self.text())
        trail_file(self.d, "r11", REPAIR, "diff", weights={(1, 1, 1): "above"})
        complete, text = report(self.d)
        self.assertTrue(complete, text)
        self.assertIn("r11 diff: 168 of 169 prove 12, 1 prove more, 0 less\n", text)
        self.assertIn("E29-7 (8,11,16,25) proves 12 and 6 or more on all 169 starts that play loop 1: PASS", text)
        self.assertIn("r11 (8,11,16,25): bias bar yes, trail bars yes\n", text)
        self.assertEqual(main(self.d)[0], 0)
        trail_file(self.d, "r11", REPAIR, "diff", weights={(1, 1, 1): 11, (0, 1, 1): 10})
        text = self.text()
        self.assertIn("r11 diff: 167 of 169 prove 12, 0 prove more, 2 less: (0,1,1)=10 (1,1,1)=11\n", text)
        self.assertIn("all 169 starts that play loop 1: FAIL", text)
        self.assertIn("r11 (8,11,16,25): bias bar yes, trail bars no\n", text)
        trail_file(self.d, "r11", REPAIR, "diff")
        trail_file(self.d, "r11", REPAIR, "lin", weights={(7, 7, 1): 5})          # the linear bar alone decides too
        text = self.text()
        self.assertIn("r11 lin: 168 of 169 prove 6, 0 prove more, 1 less: (7,7,1)=5\n", text)
        self.assertIn("all 169 starts that play loop 1: FAIL", text)
        trail_file(self.d, "r11", REPAIR, "lin", done=False)
        complete, text = report(self.d)
        self.assertFalse(complete)
        self.assertIn("missing e029-r11-trails-lin\n", text)

    def test_the_repair_misses_and_the_pair_passes(self):
        self.bias("v06d", 14)
        self.bias("r11", 14, default="0.1200")
        self.bias("r11", 18, default="0.1200", values={(1, 4, 6): "0.1974"})      # over at 2^18 only
        self.both("e11", default="0.1300")
        self.both("p11", default="0.1500", values={(1, 1, 1): "0.3415"})
        complete, text = report(self.d)
        self.assertTrue(complete, text)                             # the trail arm is not run for a variant that misses the bias bar
        for line in ("E29-1 loop 1 = (8,11,16,25) meets the bias bar at both N: FAIL",
                     "E29-3 (8,25,16,11): start (1,1,1) is below v06d's by more than 0.022 at 2^14 and 0.006 at 2^18: FAIL",
                     "E29-4 the equal pair (8,11,16,11) meets the bias bar at both N: PASS",
                     "E29-7 (8,11,16,25) proves 12 and 6 or more on all 169 starts that play loop 1: not run (the bias bar was missed)",
                     "r11: not run (the bias bar was missed)\n",
                     "single-rotation repairs (8,x,16,25) meeting the bias bar at both N: none\n",
                     "other variants meeting it (two rotations changed): e11 (8,11,16,11)\n",
                     "r11 (8,11,16,25): bias bar no, trail bars not run\n",
                     "x = 11: yes; (8,11,16,25): no\n"):
            self.assertIn(line, text)
        self.assertEqual(main("trailsdue", self.d), (0, "", ""))
        self.assertNotIn("r11:", text.split("## margin")[1].split("##")[0])       # the margin is given for passing variants only

    def test_the_repair_passes_and_the_pair_misses(self):
        self.bias("v06d", 14)
        self.both("r11", default="0.1200", values={(1, 2, 0): "0.2010"})          # under the bar at 2^14, over it at 2^18
        self.bias("e11", 14, default="0.1300", values={(1, 1, 1): "0.2100"})
        self.both("p11", default="0.1500", values={(1, 1, 1): "0.3000"})
        self.assertIn("E29-1 loop 1 = (8,11,16,25) meets the bias bar at both N: FAIL", self.text())
        self.bias("r11", 18, default="0.1200", values={(1, 2, 0): "0.1906"})
        text = self.text()
        self.assertIn("E29-1 loop 1 = (8,11,16,25) meets the bias bar at both N: PASS", text)
        self.assertIn("E29-4 the equal pair (8,11,16,11) meets the bias bar at both N: FAIL", text)
        self.assertIn("r11: 0.2010 / 0.1906; no higher than v0.5's at both: no\n", text)
        self.assertIn("over the bar at 2^14 by 0.016 or less (two standard errors of one estimate; a miss all the same): e11\n", text)
        self.assertIn("x = 11: no; (8,11,16,25): yes\n", text)
        self.bias("r11", 14, default="0.1200", values={(1, 2, 0): "0.2009"})
        self.bias("r11", 18, default="0.1200", values={(1, 2, 0): "0.1905"})
        self.assertIn("r11: 0.2009 / 0.1905; no higher than v0.5's at both: yes\n", self.text())
        self.bias("r11", 18, default="0.1200", values={(1, 2, 0): "0.1906"})
        self.assertIn("r11: 0.2009 / 0.1906; no higher than v0.5's at both: no\n", self.text())
        self.bias("r11", 14, default="0.1200", values={(1, 2, 0): "0.2010"})
        self.bias("r11", 18, default="0.1200", values={(1, 2, 0): "0.1905"})
        self.assertIn("r11: 0.2010 / 0.1905; no higher than v0.5's at both: no\n", self.text())

    def e29(self, v14, v18):
        """E29-2 and E29-3 verdicts when (1,1,1) of (8,25,16,11) reads v14 and v18."""
        self.clear()
        self.bias("v06d", 14)
        self.bias("p11", 14, default="0.1500", values={(1, 1, 1): v14})
        if v18:
            self.bias("p11", 18, default="0.1500", values={(1, 1, 1): v18})
        text = self.text()
        return tuple(re.search(rf"^{name} .*: (PASS|FAIL|not scored yet)$", text, re.M).group(1) for name in ("E29-2", "E29-3"))

    def test_the_predictions_on_the_equal_pair_at_25(self):
        self.assertEqual(self.e29("0.3193", "0.3370"), ("PASS", "PASS"))          # 0.3414 - 0.0221, 0.3431 - 0.0061
        self.assertEqual(self.e29("0.3194", "0.3370"), ("PASS", "FAIL"))          # lower by exactly 0.022 is not more than 0.022
        self.assertEqual(self.e29("0.3193", "0.3371"), ("PASS", "FAIL"))
        self.assertEqual(self.e29("0.3500", "0.3600"), ("PASS", "FAIL"))
        self.assertEqual(self.e29("0.2072", "0.2500"), ("FAIL", "PASS"))          # not above the bar at 2^14
        self.assertEqual(self.e29("0.2500", "0.1973"), ("FAIL", "PASS"))          # not above the bar at 2^18
        self.assertEqual(self.e29("0.1500", "0.1500"), ("FAIL", "PASS"))
        self.assertEqual(self.e29("0.3000", None), ("not scored yet", "not scored yet"))

    def test_void_bias_files(self):
        self.bias("v06d", 14, values={(1, 1, 4): "0.2165"})         # the baseline must be E-028's record everywhere
        self.void("the baseline is not E-028's record, first at output line")
        self.bias("v06d", 14, edit=lambda t: t.replace("0.0-0.1: 402", "0.0-0.1: 403"))       # not only in its start lines
        self.void("the baseline is not E-028's record, first at output line")
        self.bias("v06d", 14)
        self.bias("v06d", 18)
        self.void("v06d at 2^18 is E-028's record and is not run again")
        os.remove(path(self.d, "e029-v06d-18.txt"))
        for n in (14, 18):
            good = dict(default="0.1200")
            self.bias("r11", 14, **good)
            self.bias("r11", n, default="0.1200", values={(0, 0, 0): "0.0749"})               # a start without loop 1 moved
            self.void("1 of the 343 starts")
            flagged = lambda t: re.sub(r"(\(0,0,0\) 3-round max\|eps\| = \d\.\d{4})", r"\1  ABOVE the bar", t).replace(": 0 of 512;", ": 1 of 512;")
            self.bias("r11", n, edit=flagged, **good)                                          # or only its mark
            self.void("a start is marked on the wrong side of the bar")
            self.bias("r11", n, table=V06D, **good)                                            # the wrong table was measured
            self.void("the table measured is not v06d with loop 1 = 8,11,16,25")
            self.bias("r11", n, edit=lambda t: t.replace(";8,13,16,31) constant decks", ";8,13,16,30) constant decks"), **good)
            self.void("the table measured is not v06d with loop 1 = 8,11,16,25")
            self.bias("r11", n, mode="verify-v06d", **good)
            self.void("expected mode verify-table")
            self.bias("r11", n, edit=lambda t: t.replace("bar = 1.00 x", "bar = 1.10 x"), **good)
            self.void("expected mode verify-table")
            self.bias("r11", n, bar="0.2071", **good)
            self.void("the summary's bar is not the mode line's")
            self.bias("r11", n, edit=lambda t: t.replace(": 0 of 512;", ": 1 of 512;"), **good)
            self.void("the summary's count is not the number of starts marked")
            self.bias("r11", n, edit=lambda t: re.sub(r"worst start \(\d,\d,\d\) = ", "worst start (0,0,0) = ", t), **good)
            self.void("the summary's worst start is not the largest of the start lines")
            self.bias("r11", n, edit=lambda t: re.sub(r"(worst start \(\d,\d,\d\) = )\d\.\d{4}", r"\g<1>0.1489", t), **good)
            self.void("the summary's worst start is not the largest of the start lines")
            zero = e029.e028(n)["starts"][(0, 0, 0)][0]                                       # a start with its own value, not the largest
            self.bias("r11", n, edit=lambda t: re.sub(r"worst start \(\d,\d,\d\) = \d\.\d{4}", f"worst start (0,0,0) = {zero}", t), **good)
            self.void("the summary's worst start is not the largest of the start lines")
            self.bias("r11", n, edit=lambda t: t.replace(";8,13,16,31) table, all 512", ";8,13,16,30) table, all 512"), **good)
            self.void("the table measured is not v06d with loop 1 = 8,11,16,25")
            self.bias("r11", n, edit=lambda t: t.replace(f"N = 2^{n};", "N = 2^16;"), **good)
            self.void("expected mode verify-table")
            self.bias("r11", n, edit=lambda t: t.replace(e029.BAR[n], "0.2071"), **good)      # the mode line and the summary agree on another bar
            self.void("expected mode verify-table")
            self.bias("r11", n, edit=lambda t: re.sub(r"  start \(7,7,7\) 3-round max\|eps\| = \d\.\d{4}\n", "", t), **good)
            self.void("not one complete record")
            self.bias("r11", n, edit=lambda t: t.replace("  start (7,7,7) 3-round", "  start (7,7,7) 3-round max|eps| = 0.1331\n  start (7,7,7) 3-round"), **good)
            self.void("printed twice")
            self.bias("r11", n, edit=lambda t: t.replace("\n  r=4 max|eps| = ", "\n  r=5 max|eps| = "), **good)
            self.void("not one complete record")
            self.bias("r11", n, edit=lambda t: t.replace("start (7,7,7) 3-round", "start (8,7,7) 3-round"), **good)
            self.void("not one complete record")
            self.bias("r11", n, edit=lambda t: t + t, **good)
            self.void("printed twice")
            self.bias("r11", n, **good)
        self.bias("r11", 18, default="0.1200")
        os.replace(path(self.d, "e029-r11-18.txt"), path(self.d, "e029-r11-14.txt"))          # a 2^18 run under the 2^14 name
        self.void("N = 2^14")

    def test_the_last_rotation_of_round_3_cannot_move_a_start(self):
        self.bias("v06d", 14)
        for n in (14, 18):
            self.bias("p11", n, default="0.1500")
            run = e029.Run(self.d)                                    # 343 + 49 starts checked and equal
            self.assertEqual(run.files["p11"][n]["starts"][(2, 5, 1)], e029.e028(n)["starts"][(2, 5, 1)])
            self.bias("p11", n, default="0.1500", values={(2, 5, 1): "0.1500"})
            self.void("1 of the 392 starts")
            self.bias("p11", n, default="0.1500")
            self.bias("r11", n, default="0.1200")
            self.bias("e11", n, default="0.1300", values={(0, 0, 1): "0.0900"})               # (8,11,16,11) against (8,11,16,25)
            self.void("1 of the 49 starts that play loop 1 in round 3 only differ from e029-r11-%d.txt, first (0, 0, 1)" % n)
            self.bias("e11", n, default="0.1300")
            e029.Run(self.d)

    def test_a_start_shared_with_v06c_over_its_recorded_worst(self):
        self.bias("v06d", 14)
        self.bias("r11", 14, default="0.1200", values={(1, 0, 0): "0.1667"})
        self.assertIn("r11: 288 starts, largest 0.1667 at 2^14: NOT consistent with the record\n", self.text())
        self.bias("r11", 14, default="0.1200", values={(1, 2, 0): "0.1667", (1, 0, 0): "0.1666"})   # (1,2,0) is not shared: loop 2 in round 2
        self.assertIn("r11: 288 starts, largest 0.1666 at 2^14: consistent\n", self.text())

    def test_void_trail_files(self):
        TwoByTwo.full(self)
        good = lambda **kw: trail_file(self.d, "r11", REPAIR, "diff", **kw)
        good(table=V06D)
        self.void("on the variant's table")
        good(cases=LOOP1[:168])
        self.void("not a 3-round, full-input run of 169 cases")
        good(first=f"3 round(s), input nonce, time limit None s per case, 169 cases, table {e029.table_spec(REPAIR)}")
        self.void("not a 3-round, full-input run of 169 cases")
        good(first=f"4 round(s), input full, time limit None s per case, 169 cases, table {e029.table_spec(REPAIR)}")
        self.void("not a 3-round, full-input run of 169 cases")
        good(first=f"3 round(s), input full, time limit 600 s per case, 169 cases, table {e029.table_spec(REPAIR)}")
        self.void("without a time limit")
        good(cases=LOOP1[:168] + [(0, 0, 0)])
        self.void("the cases are not the 169 starts that play loop 1")
        good(cases=LOOP1[:168] + [(1, 1, 1)])
        self.void("printed twice")
        good(max_w=6)
        self.void("the header does not name --kind diff --max 12")
        good(raw={(0, 1, 4): "  7..None (time limit; best trail per round -)"})       # a solver that stopped early is not a result
        self.void("start (0, 1, 4) is not proven")
        good(raw={(0, 1, 4): " 10..14   (time limit; best trail per round [6, 2, 6])"})
        self.void("start (0, 1, 4) is not proven")
        good(raw={(0, 1, 4): " 14..None (time limit; best trail per round -)"})
        self.void("start (0, 1, 4) is not proven")
        good(raw={(0, 1, 4): " 13..14   (time limit; best trail per round [6, 2, 6])"})
        self.void("start (0, 1, 4) is not proven")
        good(weights={(0, 1, 4): 13})                                # with --max 12 a proven 13 cannot be printed
        self.void("start (0, 1, 4) is not proven")
        good(raw={(0, 1, 4): "twelve"})
        self.void("not a result line")
        good()
        os.replace(path(self.d, "e029-r11-trails-diff.txt"), path(self.d, "e029-r11-trails-lin.txt"))   # a diff run under the lin name
        good()
        self.void("the header does not name --kind lin --max 6")
        os.remove(path(self.d, "e029-r11-trails-lin.txt"))
        trail_file(self.d, "e11", E11, "lin")                        # passes the bias bar but is not marked
        self.void("a trail run the registration does not call for")
        os.remove(path(self.d, "e029-e11-trails-lin.txt"))
        self.bias("r11", 18, default="0.1200", values={(1, 4, 6): "0.1974"})                 # marked, but misses the bias bar
        self.void("a trail run the registration does not call for")


def row_b():
    xs = [x for x in range(1, 32) if x % 8 and x != 25]
    return OPTION_A + [(f"r{x}", (8, x, 16, 25)) for x in xs if x != 11]


class Rho2Row(Case):
    rows = row_b()
    marked = ()

    def fill(self, passing=(3, 5, 11, 13), late=(), skip18=(), skip14=()):
        """The row and the 2 x 2 from scratch: `passing` x have 0 of 512 at both N, `late` x at 2^14 only, the rest one start
        over at 2^14; skip18 / skip14 leave that file out."""
        self.clear()
        self.bias("v06d", 14)
        self.both("p11", default="0.1500", values={(1, 1, 1): "0.3000"})
        self.both("e11", default="0.1300")
        for label, rot in self.rows:
            x = rot[1]
            if rot[3] != 25 or x == 25 or x in skip14:
                continue
            ok = x in passing or x in late
            self.bias(label, 14, default="0.1200", values=None if ok else {(1, 1, 1): "0.2500"})
            if (ok or x == 11) and x not in skip18:
                self.bias(label, 18, default="0.1200", values=None if x in passing else {(1, 1, 1): "0.2000"})

    def test_the_list(self):
        self.assertEqual(len(self.rows), 30)
        self.assertEqual(sorted(r[1] for l, r in self.rows if r[3] == 25), [x for x in range(1, 32) if x % 8])

    def test_the_row(self):
        self.fill(late=(4,))
        complete, text = report(self.d)
        self.assertTrue(complete, text)
        self.assertIn("x meeting the bias bar at both N: 11 3 5 13\n", text)
        self.assertIn("x missing it: 1 2 4 6 7 9 10 12 14 15 17 18 19 20 21 22 23 26 27 28 29 30 31\nx pending: none\n", text)
        self.assertIn("of those missing it, under the bar at 2^14 and over it at 2^18: x = 4\n", text)
        self.assertIn("E29-5 no x of {1,7,9,14,15,17,22,23,30,31} has 0 of 512 at 2^14: PASS", text)
        self.assertIn("E29-6 at least one x >= 17 meets the bias bar at both N: FAIL", text)
        self.assertIn("single-rotation repairs (8,x,16,25) meeting the bias bar at both N: r11 (8,11,16,25) r3 (8,3,16,25) r5 (8,5,16,25) r13 (8,13,16,25)\n", text)
        self.assertEqual(main("need18", self.d)[1].split(), ["r11", "p11", "e11", "r3", "r4", "r5", "r13"])
        self.assertNotIn("over the bar at 2^14 by", text)           # 0.2500 is not near the bar

    def test_which_variants_are_owed_a_second_run(self):
        self.fill(passing=(3, 11), skip18=(3,))
        self.bias("r9", 14, default="0.1200", values={(1, 1, 1): "0.2232"})       # over by 0.0160: named, not rerun
        self.bias("r13", 14, default="0.1200", values={(1, 1, 1): "0.2233"})      # over by 0.0161
        self.bias("r12", 14, default="0.1200", values={(1, 1, 1): "0.2072"}, edit=lambda t: t.replace(
            "(1,1,1) 3-round max|eps| = 0.2072\n", "(1,1,1) 3-round max|eps| = 0.2072  ABOVE the bar\n").replace(": 0 of 512;", ": 1 of 512;"))  # prints the bar's digits, marked over
        self.bias("r10", 14, default="0.1200", values={(1, 1, 1): "0.2072"})      # prints the bar's digits, not marked
        run = e029.Run(self.d)
        self.assertEqual(run.owed18(), ["r11", "p11", "e11", "r3", "r10"])
        complete, text = report(self.d)
        self.assertFalse(complete)
        self.assertIn("missing e029-r3-18 e029-r10-18\n", text)
        self.assertIn("over the bar at 2^14 by 0.016 or less (two standard errors of one estimate; a miss all the same): r9 r12\n", text)
        self.assertRegex(text, r"r13 +8,13,16,25 +1 of 512  \(1,1,1\) 0\.2233 +- +- +no\n")
        self.assertRegex(text, r"r3 +8,3,16,25 +0 of 512 .* - +- +pending\n")
        self.assertIn("x pending: 3 10\n", text)
        self.assertIn("pending: r3 r10\n", text)

    def verdicts(self):
        text = self.text()
        return tuple(re.search(rf"^{name} .*: (PASS|FAIL|not scored yet)$", text, re.M).group(1) for name in ("E29-5", "E29-6"))

    def test_the_predictions_on_the_row(self):
        self.fill()
        self.assertEqual(self.verdicts(), ("PASS", "FAIL"))
        self.fill(passing=(3, 9, 11))                               # 9 failed every time the searches tried it
        self.assertEqual(self.verdicts(), ("FAIL", "FAIL"))
        self.fill(passing=(3, 11), late=(9,))                       # E29-5 is scored at 2^14, like the search records
        self.assertEqual(self.verdicts(), ("FAIL", "FAIL"))
        self.fill(passing=(11, 17))                                 # 17 is both in the failed set and the smallest "large" x
        self.assertEqual(self.verdicts(), ("FAIL", "PASS"))
        self.fill(passing=(11, 19))
        self.assertEqual(self.verdicts(), ("PASS", "PASS"))
        self.fill(passing=(11, 29), late=(19,), skip18=(29,))       # one large x undecided, none passing yet
        self.assertEqual(self.verdicts(), ("PASS", "not scored yet"))
        self.fill(passing=(11,), late=(19, 29))
        self.assertEqual(self.verdicts(), ("PASS", "FAIL"))
        self.fill(passing=(11, 13), late=(19, 29))                  # a small x does not answer for the large ones
        self.assertEqual(self.verdicts(), ("PASS", "FAIL"))
        self.fill(skip14=(31,))
        self.assertEqual(self.verdicts(), ("not scored yet", "not scored yet"))
        self.fill(passing=(3, 9, 11), skip14=(31,))                 # one counter-example settles E29-5 whatever is still owed
        self.assertEqual(self.verdicts(), ("FAIL", "not scored yet"))
        self.fill(passing=(11, 19), skip14=(31,))                   # and one large x that passes settles E29-6
        self.assertEqual(self.verdicts(), ("not scored yet", "PASS"))


class Fixes(Case):
    """`c fixes it`: the registered list's shape (the row, with the named repair marked for the trail bars)."""
    rows = row_b()
    marked = ("r11",)
    fill = Rho2Row.fill

    def trails(self, **weights):
        for kind in ("lin", "diff"):
            trail_file(self.d, "r11", REPAIR, kind, weights=weights.get(kind))

    def verdict(self):
        return re.search(r"^c fixes it: (.*)$", self.text(), re.M).group(1)

    def test_the_verdict(self):
        self.fill(passing=(11,))
        self.assertEqual(self.verdict(), "pending")                 # the trail arm is still owed
        self.assertFalse(report(self.d)[0])
        self.trails()
        self.assertEqual(self.verdict(), "yes: r11 (8,11,16,25)")
        self.assertTrue(report(self.d)[0])
        self.trails(diff={(1, 2, 3): "above"}, lin={(1, 2, 3): "above"})   # heavier than the bars
        self.assertEqual(self.verdict(), "yes: r11 (8,11,16,25)")
        self.trails(diff={(1, 2, 3): 11})                           # one start loses a weight v06d had
        self.assertEqual(self.verdict(), "no")
        self.trails(lin={(1, 2, 3): 5})
        self.assertEqual(self.verdict(), "no")

    def test_other_candidates(self):
        self.fill(passing=(3, 11))
        self.trails(diff={(1, 2, 3): 11})                           # the named repair fails; another x meets the bias bar
        self.assertEqual(self.verdict(), "not decided inside E-029: r3 meet the bias bar, trail bars not run")
        self.trails()
        self.assertEqual(self.verdict(), "yes: r11 (8,11,16,25)")   # the named repair fixing it is enough
        self.fill(passing=(3, 5))                                   # the named repair misses the bias bar
        self.assertEqual(self.verdict(), "not decided inside E-029: r3 r5 meet the bias bar, trail bars not run")
        self.assertIn("r11 (8,11,16,25): bias bar no, trail bars not run\n", self.text())
        self.fill(passing=())                                       # e11 passes in fill(), and is not a candidate
        self.assertEqual(self.verdict(), "no")
        self.assertIn("other variants meeting it (two rotations changed): e11 (8,11,16,11)\n", self.text())

    def test_pending(self):
        self.fill(passing=(3,), skip18=(3,))                        # r3 is under the bar at 2^14, its 2^18 run not there
        self.assertEqual(self.verdict(), "pending")
        self.fill(passing=(), skip14=(31,))
        self.assertEqual(self.verdict(), "pending")
        self.fill(passing=(11,), skip14=(31,))                      # a fix by the named repair stands whatever is still owed
        self.trails()
        self.assertEqual(self.verdict(), "yes: r11 (8,11,16,25)")


class Rho4Row(Case):
    rows = OPTION_A + [(f"p{y}", (8, 25, 16, y)) for y in (3, 13, 29)] + [("e13", (8, 13, 16, 13)), ("r13", (8, 13, 16, 25))]
    marked = ()

    def fill(self, **ones):
        """The rho2 = 25 tables at 2^14 from scratch: (1,1,1) of each as given (default 0.2500); None leaves the file out."""
        self.clear()
        self.bias("v06d", 14)
        for label in ("p11", "p3", "p13", "p29"):
            if ones.get(label, "") is not None:
                self.bias(label, 14, default="0.1500", values={(1, 1, 1): ones.get(label, "0.2500"), (5, 1, 1): "0.2600"})

    def verdict(self):
        return re.search(r"^E29-8 .*: (PASS|FAIL|not scored yet)$", self.text(), re.M).group(1)

    def test_the_row(self):
        self.fill(p29="0.4061")
        text = self.text()
        self.assertIn("## rho4 row (8,25,16,y) at N = 2^14", text)
        self.assertIn("y =  3       :   3 above; (1,1,1) 0.2500; (5,1,1) 0.2600; (7,1,1) 0.1500; (6,1,1) 0.1500; (1,1,4) 0.1500\n", text)
        self.assertIn("y = 25 (v06d):   6 above; (1,1,1) 0.3414; (5,1,1) 0.2657; (7,1,1) 0.2391; (6,1,1) 0.2247; (1,1,4) 0.2166\n", text)
        self.assertLess(text.index("y = 13"), text.index("y = 25"))
        self.assertLess(text.index("y = 25"), text.index("y = 29"))
        self.assertIn("E29-8 (8,25,16,y): some y other than 25 has (1,1,1) within 0.022 of v06d's or above it at 2^14: PASS", text)
        self.assertEqual(e029.Run(self.d).owed18(), None)           # the other tables are still to run
        for label in ("r11", "e11", "e13", "r13"):
            self.bias(label, 14, default="0.1200")
        self.assertEqual(e029.Run(self.d).owed18(), ["r11", "p11", "e11", "e13", "r13"])      # no rho2 = 25 table but the 2 x 2's
        self.assertIn("x = 11: pending; (8,11,16,25): pending\nx = 13: pending; (8,13,16,25): pending\n", self.text())

    def test_the_prediction_on_the_row(self):
        self.fill()
        self.assertEqual(self.verdict(), "FAIL")                    # every other y is far below v06d's 0.3414
        self.fill(p3="0.3194")                                      # lower by exactly 0.022: within it
        self.assertEqual(self.verdict(), "PASS")
        self.fill(p3="0.3193")
        self.assertEqual(self.verdict(), "FAIL")
        self.fill(p13=None, p29=None)
        self.assertEqual(self.verdict(), "not scored yet")
        self.fill(p3="0.3300", p13=None, p29=None)                  # one y settles it whatever is still owed
        self.assertEqual(self.verdict(), "PASS")


if __name__ == "__main__":
    unittest.main()
