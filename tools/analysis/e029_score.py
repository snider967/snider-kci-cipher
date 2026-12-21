#!/usr/bin/env python3
"""Score E-029 (loop 1 variants of the v0.6 table against the 3-round bias bar) as pre-registered.

A variant is the frozen v06d table with loop 1 replaced by (8, rho2, 16, rho4). The list is DIR/e029-variants.txt, one
`LABEL 8,rho2,16,rho4 [trails]` per line, the first being `v06d 8,25,16,25` (the baseline); `trails` marks a variant that
is run through the trail bars if it meets the bias bar. For each variant the run script writes
    e029-LABEL-14.txt, e029-LABEL-18.txt     `kci_rotsearch verify-table TABLE 14|18`
    e029-LABEL-trails-diff.txt, -lin.txt     `kci_trails.py table 3 <169 starts with loop 1> --table TABLE --kind ... --max 12|6`
each with the `# E-029 ...` and `# started ...` lines before the tool's output and `# done ...` after it. A file without
its `# done` line is not there yet.

Tool checks, applied to every finished file before anything is scored. A file that fails one is VOID (exit status 2); the
checks are exact consequences of the code, so a void file means the tool, the run script or the registration is wrong:
- bias files: the first output line is the verify-table mode line with the file's N and the bar E-028 recorded for it
  (0.2072 at 2^14, 0.1973 at 2^18, tolerance 1.00); both titles name exactly the variant's table; 512 different starts,
  each loop 0..7; the summary line agrees with the start lines;
- the baseline file equals E-028's v06d record line for line (mode name and table name apart);
- the 343 starts without loop 1 are the same schedules as in v06d, so their lines equal E-028's, character for character;
- two tables that differ only in loop 1's rho4 print the same line for each of the 49 starts that play loop 1 in round 3
  only (the last rotation of round 3 moves bits inside the b words, and the figure is a maximum over all output bits).
  For rho2 = 25 the reference is E-028's record; for any other rho2 the variants of the list are compared with each other;
- trail files: the header names the kind and its --max (12 differential, 6 linear), the first output line names 3 rounds,
  full input, 169 cases and the variant's table, the cases are the 169 starts that play loop 1, and every case is either
  a proven minimum weight or `MAX+1..None` (no trail of weight MAX or less exists). Any other line (a solver that
  stopped early) is void. A trail file for a variant that is not marked `trails`, or that misses the bias bar, is void.

Rules (the pre-registration's analysis section):
- A variant is under the bar at N when its file reads `0 of 512`. It MEETS THE BIAS BAR when it is so at 2^14 and at 2^18.
- The 2^18 run is owed by the three tables of the 2 x 2 (rho2, rho4 in {11, 25}) and by every variant with 0 of 512 at
  2^14. A variant with a start above the bar at 2^14 has missed it and is not rerun.
- A variant meets a trail bar when every one of its 169 cases proves the bar's weight or more (12 differential, 6 linear).
- A repair candidate is a variant that changes one rotation of loop 1, (8,x,16,25). It FIXES THE MISS when it meets the
  bias bar and both trail bars. `c fixes it` reads yes when a candidate marked `trails` does; no when no candidate is left
  that could (none meets the bias bar, or the only ones that do missed a trail bar); `not decided inside E-029` when no
  candidate fixes it and one or more meet the bias bar without a trail run; pending while a file it needs is missing.

usage: python3 -I tools/analysis/e029_score.py [DIR]            the report; exit 0 complete, 1 files still owed, 2 void
       python3 -I tools/analysis/e029_score.py check DIR        the tool checks on every finished file, nothing printed
       python3 -I tools/analysis/e029_score.py table ROT        the variant's full table (for the run script)
       python3 -I tools/analysis/e029_score.py list DIR         the labels and loops, in order
       python3 -I tools/analysis/e029_score.py need18 DIR       labels owed a 2^18 run, once every 2^14 file is there
       python3 -I tools/analysis/e029_score.py trailsdue DIR    labels marked `trails` that meet the bias bar
       python3 -I tools/analysis/e029_score.py starts           the 169 starts that play loop 1, as kci_trails decks
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DIR = os.path.join("docs", "data", "2026-12-21-x86_64")
E028 = {14: os.path.join(ROOT, "docs", "data", "2026-12-19-x86_64", "e028-a-verify14.txt"),
        18: os.path.join(ROOT, "docs", "data", "2026-12-19-x86_64", "e028-a2-verify18-v06d.txt")}
RETUNE3 = os.path.join(ROOT, "docs", "data", "2026-12-10-design", "retune3.txt")
E028_NAME = "v0.6 (v06d, the library's kci_loop_rot)"
BAR = {14: "0.2072", 18: "0.1973"}        # ChaCha20's 3-round max|eps| at each N, as E-028 recorded it
V05_WORST = {14: "0.2009", 18: "0.1905"}  # v0.5's worst start (5,0,5), for the margin figure
NEAR = 160                                # ten-thousandths: two standard errors of one estimate at N = 2^14 (reported, not a rule)
MARGIN = {14: 220, 18: 60}                # ten-thousandths: two standard errors of a difference of two estimates (E29-3, E29-8)
BASELINE = ("v06d", (8, 25, 16, 25))
SQUARE = {(11, 25), (25, 11), (11, 11)}   # (rho2, rho4) of the 2 x 2 beside v06d's (25, 25)
REPAIR = (8, 11, 16, 25)                  # the repair named in advance (E29-1, E29-7)
FAILED = {1, 7, 9, 14, 15, 17, 22, 23, 30, 31}   # rho2 that missed the bias rule every time the design searches tried it (E29-5)
WANT = {"diff": 12, "lin": 6}             # ChaCha20's 3-round minimum trail weights
ROUND2 = [(5, 1, 1), (7, 1, 1), (6, 1, 1), (1, 1, 4)]    # v06d's failing starts that play loop 1 in round 2, beside (1,1,1)

MODE = re.compile(r"^# KCI-20 rotation search, mode (\S+), N = 2\^(\d+); bar = (\d+\.\d\d) x ChaCha's 3-round max\|eps\| = (\d\.\d{4})$")
TITLE = re.compile(r"^## (.*) table, all 512 starts$")
TITLE2 = re.compile(r"^## (.*) constant decks, 4 rounds \(N = 2\^\d+\)$")
START = re.compile(r"^  start \(([0-7]),([0-7]),([0-7])\) 3-round max\|eps\| = (\d\.\d{4})(  ABOVE the bar)?$")
SUMMARY = re.compile(r"^  starts above the bar \((\d\.\d{4})\): (\d+) of 512; worst start \(([0-7]),([0-7]),([0-7])\) = (\d\.\d{4})$")
FOUR = re.compile(r"^  r=4 max\|eps\| = (\d\.\d{4}) \(threshold (\d\.\d{4})\); ChaCha r=4 = (\d\.\d{4})$")
TRAIL = re.compile(r"^  given deck ([0-7]),([0-7]),([0-7])\s+(?:mixed|\([^)]*\))\s+(\d+)(?:\.\.(\S+))?\s")


class Void(Exception):
    """A file that is not what the registration says it must be."""


def tt(text):
    """A printed figure `d.dddd` in ten-thousandths."""
    return int(text[0] + text[2:])


def frozen_v06d():
    with open(os.path.join(ROOT, "docs", "data", "v06d-frozen.txt"), encoding="utf-8") as f:
        spec = next(line.split(None, 1)[1].strip() for line in f if line.startswith("table "))
    loops = [tuple(int(v) for v in g.split(",")) for g in spec.split(";")]
    if len(loops) != 8 or loops[1] != BASELINE[1]:
        raise Void("docs/data/v06d-frozen.txt is not the table this experiment was registered on")
    return loops


def parse_rot(text):
    parts = text.split(",")
    if len(parts) != 4 or not all(p.isascii() and p.isdigit() and 1 <= int(p) <= 31 for p in parts):
        raise Void(f"not a loop of 4 rotations, each 1..31: {text!r}")
    return tuple(int(p) for p in parts)


def rot_text(rot):
    return ",".join(map(str, rot))


def table_spec(rot):
    loops = frozen_v06d()
    loops[1] = tuple(rot)
    return ";".join(rot_text(q) for q in loops)


def read_variants(d):
    """([(label, rot)], labels marked `trails`) from DIR/e029-variants.txt; the baseline first, labels and loops unique."""
    path = os.path.join(d, "e029-variants.txt")
    if not os.path.exists(path):
        raise Void(f"{path}: missing")
    out, marked = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            fields = line.split()
            if len(fields) not in (2, 3) or not re.fullmatch(r"[a-z][a-z0-9]*", fields[0]) or fields[2:] not in ([], ["trails"]):
                raise Void(f"{path}: bad line {line!r}")
            rot = parse_rot(fields[1])
            if (rot[0], rot[2]) != (8, 16):
                raise Void(f"{path}: {line!r}: a variant keeps rho1 = 8 and rho3 = 16")
            out.append((fields[0], rot))
            if len(fields) == 3:
                marked.append(fields[0])
    if not out or out[0] != BASELINE:
        raise Void(f"{path}: the first variant must be {BASELINE[0]} {rot_text(BASELINE[1])}")
    if len({l for l, _ in out}) != len(out) or len({r for _, r in out}) != len(out):
        raise Void(f"{path}: a label or a loop is listed twice")
    if BASELINE[0] in marked:
        raise Void(f"{path}: the baseline's trail weights are E-028's; it is not run again")
    return out, marked


def plays_loop1(s):
    return 1 in s


def round3_only(s):
    return s[2] == 1 and s[0] != 1 and s[1] != 1


def loop1_starts():
    return [(a, b, c) for a in range(8) for b in range(8) for c in range(8) if plays_loop1((a, b, c))]


def read_finished(path):
    """The lines of a finished file (one that ends with `# done`), or None."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    if not lines or not lines[-1].startswith("# done"):
        return None
    return lines


def parse_bias(path, want_mode=None):
    """One `verify`-family output file -> dict(n, bar, titles, starts {(a,b,c): (text, above)}, over, worst, four, body), or
    None if the file is missing or has no `# done` line yet. Raises Void if it is finished but malformed."""
    lines = read_finished(path)
    if lines is None:
        return None
    body = [l for l in lines if not re.match(r"^# (E-0\d\d|started|done)\b", l)]
    for i, line in enumerate(body):
        if line.startswith("## tool check"):        # E-028's arm A file carries the v0.5 tool check after the v06d record
            body = body[:i]
            break
    while body and body[-1] == "":
        body.pop()
    m = MODE.match(body[0]) if body else None
    if not m:
        raise Void(f"{path}: no mode line")
    res = dict(path=path, mode=m.group(1), n=int(m.group(2)), tol=m.group(3), bar=m.group(4), starts={}, titles=[], body=body)
    if want_mode and res["mode"] != want_mode:
        raise Void(f"{path}: mode {res['mode']}, expected {want_mode}")
    summary, four = [], []
    for line in body[1:]:
        t = TITLE.match(line) or TITLE2.match(line)
        if t:
            res["titles"].append(t.group(1))
        s = START.match(line)
        if s:
            key = tuple(int(x) for x in s.group(1, 2, 3))
            if key in res["starts"]:
                raise Void(f"{path}: start {key} printed twice")
            res["starts"][key] = (s.group(4), bool(s.group(5)))
        if SUMMARY.match(line):
            summary.append(SUMMARY.match(line))
        if FOUR.match(line):
            four.append(FOUR.match(line))
    if len(res["starts"]) != 512 or len(summary) != 1 or len(four) != 1 or len(res["titles"]) != 2:
        raise Void(f"{path}: not one complete record (two titles, 512 start lines, a summary line and a 4-round line)")
    summary, four = summary[0], four[0]
    res["over"] = int(summary.group(2))
    res["worst"] = (tuple(int(x) for x in summary.group(3, 4, 5)), summary.group(6))
    res["four"] = four.group(1, 2, 3)
    if summary.group(1) != res["bar"]:
        raise Void(f"{path}: the summary's bar is not the mode line's")
    if sum(above for _, above in res["starts"].values()) != res["over"]:
        raise Void(f"{path}: the summary's count is not the number of starts marked ABOVE the bar")
    if any(tt(v) < tt(res["bar"]) if above else tt(v) > tt(res["bar"]) for v, above in res["starts"].values()):
        raise Void(f"{path}: a start is marked on the wrong side of the bar")     # a figure printing the bar's digits may be either
    if res["starts"][res["worst"][0]][0] != res["worst"][1] or max(v for v, _ in res["starts"].values()) != res["worst"][1]:
        raise Void(f"{path}: the summary's worst start is not the largest of the start lines")
    return res


_e028 = {}


def e028(n):
    if n not in _e028:
        ref = parse_bias(E028[n], "verify-v06d")
        if ref is None or ref["n"] != n or ref["bar"] != BAR[n] or ref["titles"] != [E028_NAME] * 2:
            raise Void(f"{E028[n]}: not the E-028 record")
        _e028[n] = ref
    return _e028[n]


def v06c_worst():
    """The worst start of v06c at N = 2^14 as retune3 recorded it (0.1666), or None if the record does not read that way."""
    try:
        with open(RETUNE3, encoding="utf-8") as f:
            text = f.read().split("## retuned table, all 512 starts", 1)[1]
    except (OSError, IndexError):
        return None
    m = re.search(r"^  starts above the bar \(0\.2072\): 0 of 512; worst start \(\d,\d,\d\) = (\d\.\d{4})$", text, re.M)
    return m.group(1) if m else None


def shared_with_v06c(rot):
    """Starts whose 3-round figure is v06c's own: the table differs from v06c in rho4 of loops 2 and 7 (and of loop 1, unless
    rho4 = 25) only, and a rho4 matters only in rounds 1 and 2."""
    if rot[:3] != REPAIR[:3]:
        return []
    late = {2, 7} | (set() if rot[3] == REPAIR[3] else {1})
    return [(a, b, c) for a in range(8) for b in range(8) for c in range(8) if a not in late and b not in late]


def check_bias(res, rot, n):
    """The single-file tool checks of the docstring, for a parsed verify-table file of the variant `rot` at N = 2^n."""
    p = res["path"]
    if res["mode"] != "verify-table" or res["n"] != n or res["tol"] != "1.00" or res["bar"] != BAR[n]:
        raise Void(f"{p}: expected mode verify-table, N = 2^{n}, bar = 1.00 x ... = {BAR[n]}")
    name = f"given ({table_spec(rot)})"
    if res["titles"] != [name, name]:
        raise Void(f"{p}: the table measured is not v06d with loop 1 = {rot_text(rot)}")
    ref = e028(n)
    if rot == BASELINE[1]:
        want = [l.replace("mode verify-v06d,", "mode verify-table,").replace(E028_NAME, name) for l in ref["body"]]
        if res["body"] != want:
            bad = next((i for i, (a, b) in enumerate(zip(res["body"], want)) if a != b), min(len(want), len(res["body"])))
            raise Void(f"{p}: the baseline is not E-028's record, first at output line {bad + 1}")
        return
    same = [s for s in ref["starts"] if not plays_loop1(s) or (rot[:3] == BASELINE[1][:3] and round3_only(s))]
    bad = [s for s in same if res["starts"][s] != ref["starts"][s]]
    if bad:
        raise Void(f"{p}: {len(bad)} of the {len(same)} starts that must equal E-028's do not, first {bad[0]}")


def parse_trails(path, rot, kind):
    """{start: weight (proven minimum) or WANT + 1 (no trail of weight WANT or less)} for a finished trail file, else None."""
    lines = read_finished(path)
    if lines is None:
        return None
    want = WANT[kind]
    body = [l for l in lines if not l.startswith("#")]
    if not body or body[0] != f"3 round(s), input full, time limit None s per case, 169 cases, table {table_spec(rot)}":
        raise Void(f"{path}: not a 3-round, full-input run of 169 cases without a time limit on the variant's table")
    if not re.search(rf" --kind {kind} --max {want}( |$)", lines[0]):
        raise Void(f"{path}: the header does not name --kind {kind} --max {want}")
    got = {}
    for line in body[1:]:
        m = TRAIL.match(line)
        if not m:
            raise Void(f"{path}: not a result line: {line!r}")
        key = tuple(int(x) for x in m.group(1, 2, 3))
        w, ub = int(m.group(4)), m.group(5)
        if key in got:
            raise Void(f"{path}: start {key} printed twice")
        if (ub is None and w > want) or (ub is not None and (ub != "None" or w != want + 1)):
            raise Void(f"{path}: start {key} is not proven ({line.strip()!r}): the solver stopped early")
        got[key] = w
    if sorted(got) != loop1_starts():
        raise Void(f"{path}: the cases are not the 169 starts that play loop 1")
    return got


class Run:
    """Every finished file of DIR, tool-checked."""

    def __init__(self, d):
        self.variants, self.marked = read_variants(d)
        self.rots = dict(self.variants)
        self.by_rot = {r: l for l, r in self.variants}
        self.files = {}
        for label, rot in self.variants:
            self.files[label] = {}
            for n in (14, 18):
                res = parse_bias(os.path.join(d, f"e029-{label}-{n}.txt"))
                if res is not None:
                    check_bias(res, rot, n)
                self.files[label][n] = res
        if self.files[BASELINE[0]][18] is not None:
            raise Void(f"{self.files[BASELINE[0]][18]['path']}: v06d at 2^18 is E-028's record and is not run again")
        self.files[BASELINE[0]][18] = e028(18)
        for n in (14, 18):                               # rho4-only neighbours agree on the round-3-only starts
            first = {}
            for label, rot in self.variants:
                res = self.files[label][n]
                if res is None:
                    continue
                ref = first.setdefault(rot[:3], res)
                bad = [s for s in res["starts"] if round3_only(s) and res["starts"][s] != ref["starts"][s]]
                if bad:
                    raise Void(f"{res['path']}: {len(bad)} of the 49 starts that play loop 1 in round 3 only differ from "
                               f"{os.path.basename(ref['path'])}, first {bad[0]}")
        self.trails = {}
        for label, rot in self.variants:
            got = {k: parse_trails(os.path.join(d, f"e029-{label}-trails-{k}.txt"), rot, k) for k in WANT}
            if any(os.path.exists(os.path.join(d, f"e029-{label}-trails-{k}.txt")) for k in WANT) and \
                    (label not in self.marked or self.meets(label) is not True):
                raise Void(f"e029-{label}-trails-*: a trail run the registration does not call for "
                           "(the variant is not marked `trails`, or it does not meet the bias bar)")
            if label in self.marked:
                self.trails[label] = got

    def meets(self, label):
        """True / False once decided, None while a file it needs is missing."""
        r14, r18 = self.files[label][14], self.files[label][18]
        if r14 is None:
            return None
        if r14["over"] > 0:
            return False
        return None if r18 is None else r18["over"] == 0

    def owed18(self):
        """Labels owed a 2^18 run (see the docstring), or None while a 2^14 file is missing."""
        if any(self.files[l][14] is None for l, _ in self.variants):
            return None
        return [l for l, rot in self.variants if l != BASELINE[0] and ((rot[1], rot[3]) in SQUARE or self.files[l][14]["over"] == 0)]

    def trails_due(self):
        return [l for l in self.marked if self.meets(l) is True]

    def trail_bars(self, label):
        """'not run' (the bias bar was missed), None (pending), or True / False: every case at the bar's weight or more."""
        m = self.meets(label)
        if m is False:
            return "not run"
        t = self.trails[label]
        if m is None or None in t.values():
            return None
        return all(w >= WANT[k] for k in WANT for w in t[k].values())

    def missing(self):
        out = [f"e029-{l}-14" for l, _ in self.variants if self.files[l][14] is None]
        owed = self.owed18()
        if owed is not None:
            out += [f"e029-{l}-18" for l in owed if self.files[l][18] is None]
        out += [f"e029-{l}-trails-{k}" for l in self.trails_due() for k in ("lin", "diff") if self.trails[l][k] is None]
        return out


def by_position(res):
    """Worst start for each set of rounds that play loop 1, as E-028's post hoc item 1: {positions: (start, text, count)}.
    Figures are compared as printed (four digits), so of several starts with the same figure the first in order is named."""
    out = {}
    for s in sorted(res["starts"]):
        v = res["starts"][s][0]
        pos = tuple(i + 1 for i in range(3) if s[i] == 1)
        cur = out.get(pos)
        out[pos] = (s, v, 1) if cur is None else ((s, v, cur[2] + 1) if v > cur[1] else (cur[0], cur[1], cur[2] + 1))
    return out


def fmt_start(s):
    return "(%d,%d,%d)" % s


def word(value):
    return value if isinstance(value, str) else "pending" if value is None else "yes" if value else "no"


def score(d, out):
    run = Run(d)                                 # every file is read and checked before anything is printed
    variants, files = run.variants, run.files
    missing = run.missing()

    def cell(r2, r4):
        return run.by_rot.get((8, r2, 16, r4))

    out("# E-029 score: v06d with loop 1 replaced; bias bar = ChaCha20's 3-round max|eps| (0.2072 at 2^14, 0.1973 at 2^18)")
    out("variant      loop 1        2^14: above  worst start       2^18: above  worst start       meets the bias bar")
    for label, rot in variants:
        cells = []
        for n in (14, 18):
            r = files[label][n]
            cells.append(f"{r['over']:3d} of 512  {fmt_start(r['worst'][0])} {r['worst'][1]}" if r else "         -  -               ")
        out(f"{label:<12} {rot_text(rot):<13} {cells[0]}       {cells[1]}       {word(run.meets(label))}")
    if missing:
        out("missing " + " ".join(missing))
    close = [l for l, _ in variants if files[l][14] and files[l][14]["over"] > 0 and tt(files[l][14]["worst"][1]) - tt(BAR[14]) <= NEAR]
    if close:
        out("over the bar at 2^14 by 0.016 or less (two standard errors of one estimate; a miss all the same): " + " ".join(close))

    out("")
    out("## worst start by the rounds that play loop 1 (2^14 / 2^18; of starts printing the same figure, the first in order)")
    for label, rot in variants:
        r14, r18 = files[label][14], files[label][18]
        if r14 is None:
            continue
        p14, p18 = by_position(r14), by_position(r18) if r18 else {}
        parts = []
        for pos in sorted(p14, key=lambda p: (len(p), p)):
            name = "none" if not pos else "round " + "+".join(map(str, pos))
            second = f"{fmt_start(p18[pos][0])} {p18[pos][1]}" if pos in p18 else "-"
            parts.append(f"{name} ({p14[pos][2]}): {fmt_start(p14[pos][0])} {p14[pos][1]} / {second}")
        out(f"{label}: " + "; ".join(parts))

    out("")
    out("## 4 rounds, the variant's worst start (2^14 run: N = 2^20)")
    for label, _ in variants:
        r = files[label][14]
        if r:
            out(f"{label}: {fmt_start(r['worst'][0])} r=4 max|eps| {r['four'][0]}, threshold {r['four'][1]}, ChaCha20 {r['four'][2]}")

    out("")
    out("## margin: worst start against v0.5's (0.2009 at 2^14, 0.1905 at 2^18); a figure, not a condition")
    for label, _ in variants:
        if run.meets(label):
            r14, r18 = files[label][14], files[label][18]
            out(f"{label}: {r14['worst'][1]} / {r18['worst'][1]}; no higher than v0.5's at both: "
                f"{word(r14['worst'][1] <= V05_WORST[14] and r18['worst'][1] <= V05_WORST[18])}")

    out("")
    out("## rho2 against the equal pair (starts above the bar, worst start, value of (1,1,1); 2^14 / 2^18)")
    for r2 in (11, 25):
        row = []
        for r4 in (11, 25):
            l = cell(r2, r4)
            vals = []
            for n in (14, 18):
                r = files[l][n] if l else None
                vals.append(f"{r['over']} above, worst {r['worst'][1]}, (1,1,1) {r['starts'][(1, 1, 1)][0]}" if r else "-")
            row.append(f"rho4 = {r4}: " + " / ".join(vals))
        out(f"rho2 = {r2}:  " + "   |   ".join(row))

    rho2_row = [(l, r) for l, r in variants if r[3] == 25 and l != BASELINE[0]]
    rho4_row = [(l, r) for l, r in variants if r[1] == 25]
    pairs = [(l, r) for l, r in variants if r[1] == r[3] and l != BASELINE[0]]
    if len(rho2_row) > 1:
        out("")
        out("## rho2 row (8,x,16,25): single-rotation repairs of loop 1")
        for verdict in (True, False, None):
            xs = [str(r[1]) for l, r in rho2_row if run.meets(l) is verdict]
            out(f"x {'meeting the bias bar at both N' if verdict else 'missing it' if verdict is False else 'pending'}: " + (" ".join(xs) or "none"))
        late = [str(r[1]) for l, r in rho2_row if files[l][14] and files[l][14]["over"] == 0 and files[l][18] and files[l][18]["over"] > 0]
        if late:
            out("of those missing it, under the bar at 2^14 and over it at 2^18: x = " + " ".join(late))
    if len(rho4_row) > 2:
        out("")
        out("## rho4 row (8,25,16,y) at N = 2^14: starts above the bar; (1,1,1) and v06d's other failing starts with loop 1 in round 2")
        for l, r in sorted(rho4_row, key=lambda v: v[1][3]):
            f = files[l][14]
            if f:
                out(f"y = {r[3]:2d}{' (v06d)' if l == BASELINE[0] else '':7}: {f['over']:3d} above; (1,1,1) {f['starts'][(1, 1, 1)][0]}; "
                    + "; ".join(f"{fmt_start(s)} {f['starts'][s][0]}" for s in ROUND2))
    if pairs:
        out("")
        out("## equal pairs (8,x,16,x) beside the same rho2 with rho4 = 25: meets the bias bar")
        for l, r in pairs:
            out(f"x = {r[1]}: {word(run.meets(l))}; (8,{r[1]},16,25): {word(run.meets(cell(r[1], 25))) if cell(r[1], 25) else 'not on the list'}")

    worst_c = v06c_worst()
    shared = [(l, r, shared_with_v06c(r)) for l, r in variants if shared_with_v06c(r) and files[l][14]]
    if shared:
        out("")
        out("## starts shared with v06c (same 3-round schedule up to the last rotation; retune3 recorded v06c's worst start at 2^14 as "
            f"{worst_c or 'not found'})")
        for l, r, ss in shared:
            top = max(files[l][14]["starts"][s][0] for s in ss)
            out(f"{l}: {len(ss)} starts, largest {top} at 2^14: {'consistent' if worst_c and top <= worst_c else 'NOT consistent with the record'}")

    out("")
    out("## trail bars on the 169 starts that play loop 1 (12 differential, 6 linear)")
    for label in run.marked:
        if run.meets(label) is False:
            out(f"{label}: not run (the bias bar was missed)")
            continue
        for k in ("lin", "diff"):
            g = run.trails[label][k]
            if g is None:
                out(f"{label} {k}: not finished")
                continue
            below = sorted(s for s, w in g.items() if w < WANT[k])
            above = sum(w > WANT[k] for w in g.values())
            out(f"{label} {k}: {sum(w == WANT[k] for w in g.values())} of 169 prove {WANT[k]}, {above} prove more, {len(below)} less"
                + ("" if not below else ": " + " ".join(f"{fmt_start(s)}={g[s]}" for s in below)))
    if not run.marked:
        out("no variant is marked for the trail bars")

    out("")
    out("## predictions")

    def verdict(name, text, value):
        out(f"{name} {text}: {value if isinstance(value, str) else 'not scored yet' if value is None else 'PASS' if value else 'FAIL'}")

    def both(label, fn):
        """fn(res) at 2^14 and 2^18; None while either file is missing."""
        if label is None or files[label][14] is None or files[label][18] is None:
            return None
        return fn(files[label][14]) and fn(files[label][18])

    rep, p11, e11 = run.by_rot.get(REPAIR), cell(25, 11), cell(11, 11)
    base = files[BASELINE[0]]

    def one(res, start=(1, 1, 1)):
        return tt(res["starts"][start][0])

    verdict("E29-1", "loop 1 = (8,11,16,25) meets the bias bar at both N", None if rep is None else run.meets(rep))
    verdict("E29-2", "(8,25,16,11): start (1,1,1) is above the bar at both N", both(p11, lambda r: r["starts"][(1, 1, 1)][1]))
    verdict("E29-3", "(8,25,16,11): start (1,1,1) is below v06d's by more than 0.022 at 2^14 and 0.006 at 2^18",
            None if base[14] is None else both(p11, lambda r: one(base[r["n"]]) - one(r) > MARGIN[r["n"]]))
    verdict("E29-4", "the equal pair (8,11,16,11) meets the bias bar at both N", None if e11 is None else run.meets(e11))
    if len(rho2_row) > 1:
        seen = [files[l][14] for l, r in rho2_row if r[1] in FAILED]
        verdict("E29-5", "no x of {1,7,9,14,15,17,22,23,30,31} has 0 of 512 at 2^14",
                False if any(r and r["over"] == 0 for r in seen) else None if None in seen else True)
        high = [run.meets(l) for l, r in rho2_row if r[1] >= 17]
        verdict("E29-6", "at least one x >= 17 meets the bias bar at both N", True if True in high else None if None in high else False)
    if rep in run.marked:
        verdict("E29-7", "(8,11,16,25) proves 12 and 6 or more on all 169 starts that play loop 1",
                {"not run": "not run (the bias bar was missed)"}.get(run.trail_bars(rep), run.trail_bars(rep)))
    if len(rho4_row) > 2:
        others = [files[l][14] for l, r in rho4_row if l != BASELINE[0]]
        verdict("E29-8", "(8,25,16,y): some y other than 25 has (1,1,1) within 0.022 of v06d's or above it at 2^14",
                None if base[14] is None else True if any(r and one(base[14]) - one(r) <= MARGIN[14] for r in others)
                else None if None in others else False)

    out("")
    out("## repairs (a single-rotation repair fixes the miss when it meets the bias bar at both N and both trail bars)")
    single = [(l, r) for l, r in rho2_row if run.meets(l)]
    pending = [l for l, _ in variants if run.meets(l) is None]
    out("single-rotation repairs (8,x,16,25) meeting the bias bar at both N: " + (" ".join(f"{l} ({rot_text(r)})" for l, r in single) or "none")
        + ("" if not pending else f"; pending: {' '.join(pending)}"))
    other = [(l, r) for l, r in variants if run.meets(l) and r[3] != 25]
    out("other variants meeting it (two rotations changed): " + (" ".join(f"{l} ({rot_text(r)})" for l, r in other) or "none"))
    for l in run.marked:
        out(f"{l} ({rot_text(run.rots[l])}): bias bar {word(run.meets(l))}, trail bars {word(run.trail_bars(l))}")
    fixes = [l for l, _ in rho2_row if l in run.marked and run.trail_bars(l) is True]
    waiting = [l for l, _ in rho2_row if run.meets(l) is None or (l in run.marked and run.trail_bars(l) is None)]
    untested = [l for l, _ in single if l not in run.marked]
    out("c fixes it: " + ("yes: " + " ".join(f"{l} ({rot_text(run.rots[l])})" for l in fixes) if fixes else "pending" if waiting
                          else "not decided inside E-029: " + " ".join(untested) + " meet the bias bar, trail bars not run" if untested
                          else "no"))
    return not missing


def main(argv):
    try:
        if argv[:1] == ["table"] and len(argv) == 2:
            print(table_spec(parse_rot(argv[1])))
            return 0
        if argv[:1] == ["starts"] and len(argv) == 1:
            print(" ".join("%d,%d,%d" % s for s in loop1_starts()))
            return 0
        if argv[:1] in (["list"], ["need18"], ["trailsdue"], ["check"]) and len(argv) == 2:
            run = Run(argv[1])
            if argv[0] == "list":
                print("\n".join(f"{l} {rot_text(r)}" for l, r in run.variants))
            if argv[0] == "trailsdue":
                print("".join(l + "\n" for l in run.trails_due()), end="")
            if argv[0] == "need18":
                owed = run.owed18()
                if owed is None:
                    print("e029_score: a 2^14 file is missing", file=sys.stderr)
                    return 1
                print("".join(l + "\n" for l in owed), end="")
            return 0
        if len(argv) > 1 or (argv and argv[0].startswith("-")):
            print(__doc__.split("usage:", 1)[1].join(("usage:", "")).rstrip(), file=sys.stderr)
            return 2
        return 0 if score(argv[0] if argv else DEFAULT_DIR, print) else 1
    except Void as e:
        print(f"e029_score: VOID: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
