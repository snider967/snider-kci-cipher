# E-029 pre-registration: loop 1 variants of the v0.6 table against the 3-round bias bar

**Status: registered.** Drafted 2026-12-21 by Claude for the owner (D-078, Q47); the first draft was checked
independently (three reviewers, each finding verified by a fourth) and rewritten from the findings. Accepted by the
owner on 2026-12-21 with the choices listed at the end (D-079). Registered by the commit that adds this file, the run
script (`tools/analysis/run_e029.sh`), the scorer (`tools/analysis/e029_score.py`) with its tests and the variant list
(`e029-variants.txt`), pushed before anything is run. Not to be edited after the run: corrections go in a dated
amendment at the end.

## Question

E-028 ran the adopted v0.6 table (v06d) through the two 3-round bars that accepted the v0.5 table. The trail bars are met.
The bias bar is not: 6 of the 512 deck starts exceed ChaCha20's 3-round single-bit bias (worst (1,1,1), 0.3414 against
0.2072 at N = 2^14; the same six at N = 2^18), and every one of them plays loop 1 = (8, 25, 16, 25) in round 2 or 3.

Loop 1 is the only loop of the table whose ρ2 and ρ4 are equal, and v06d's loop 1 differs from v06c's (8, 11, 16, 25),
which passed the bar inside v06c, only in ρ2. So two readings were left open by E-028 (results note, post hoc item 3):
the miss comes from **ρ2 = 25**, or from **the equal pair ρ2 = ρ4**.

D-078 asks for a small pre-registered run on loop 1 before anything else: **which of the two is behind the miss, and is
there a loop 1 with which the other seven loops of v06d meet the bar?** The second half is what decides between a narrow
repair of loop 1 (option c) and a v0.7 search from both criteria (option b).

Reading the code and the committed records before drafting settled more of this than expected (next section): the
first half is largely answered already, and most of the named repair's result is fixed by old records. What is left
for the run is said at the end of that section; the owner sized the experiment knowing it.

E-029 does not edit v06d, adopts nothing and spends no keys: like E-028 it is exhaustive over the 512 starts.

## Seen before registration

Sources: the code, committed records, two local logs of the v06d search that are not in the repository
(`.scratch/v06d/run.txt`, `.scratch/v06d/confirm.txt`; item 6), and one test run that left no file (item 8). No loop 1
variant of v06d has been run through `verify-table`, `kci_trails.py` or any other tool at a sample count a bar is
defined at. Items 1 and 5 show that this is not the same as "nothing is known about the variants".

1. **A change of ρ4 alone cannot meet the bar. This is exact, not a prediction.** The last step of an activation is
   `b <<<= ρ4`, and the four activations of a round touch disjoint words. In the third round that step only moves bits
   inside the four b words, and the bar's figure is a maximum over all 512 output bits, so it cannot change. The round
   constant depends on the loop's number and the round (`sched_from_table`: `packed[s] + (r + 1)·φ`), not on its
   rotations, so the samples are the same too. Therefore a start that plays loop 1 in round 3 only keeps its value **to
   the last digit** under any table that differs from v06d in loop 1's ρ4 alone. One of the six failing starts is of
   that kind: (2,5,1) = 0.2152 at N = 2^14 (bar 0.2072) and 0.2150 at N = 2^18 (bar 0.1973). Every table (8, 25, 16, y)
   therefore misses the bar by that start at least.
   Checked on the tool with tables no experiment measures (v0.5 with the ρ4 of one loop changed, N = 2^8): all 49 starts
   that play the changed loop in round 3 only are unchanged (`tests/analysis/test_rotsearch_table.py`; the reviewers
   repeated it on five more v0.5 variants).
   *Consequence:* the equal pair is not needed for a miss, and a repair has to change ρ2.
2. **ρ2 = 25 missed the bias rule every time the design searches tried it, with four different ρ4.** In `retune3`
   (`docs/data/2026-12-10-design/retune3.txt`, N = 2^14, bar 0.2072) the candidates (8,25,16,29), (8,25,16,13),
   (8,25,16,15) and (8,25,16,11) were tried for loops 2, 6, 6 and 7 and each failed the forward (bias) rule at 0.4061,
   0.3125, 0.3236 and 0.2985. The search tries the candidate's constant start first and reports the first start it finds
   over the bar; the record does not say which start each figure belongs to. The last of the four is the rotation set of
   the 2 × 2's variant (8, 25, 16, 11), measured in loop 7's place.
3. **What the search records say about ρ2, separating the two rules of the search.** The five committed search records
   (`docs/data/2026-12-05-design/rotsearch-14.txt`, `rotsearch-14-tol110.txt`, `rotsearch-retune-d034.txt`,
   `rotsearch-retune-d035.txt`; `docs/data/2026-12-10-design/retune3.txt`) hold 126 lines that name a set (8, x, 16, y).
   `retune3` applied two rules, the bias rule and then a backward rule that E-029 does not apply; a line "fails
   (backward …)" is a set that met the bias rule on every start it was part of.
   - Met the bias rule at least once (accepted, kept, or rejected by the backward rule only):
     x ∈ {3, 4, 5, 6, 10, 11, 12, 13, 18, 19, 20, 21, 26, 27, 28, 29}. Never missed it: {5, 11, 19, 21, 27}.
   - Missed the bias rule every time it was tried (1 to 8 lines each): x ∈ {1, 7, 9, 14, 15, 17, 22, 23, 25, 30, 31}.
   - Never tried: x = 2.
   - Accepted by the search's full rule: only x ∈ {3, 4, 5, 10, 11, 12, 13}.
   These are different tables, loop positions and partner loops, and one record used a bar of 1.10 ×, so they say where
   to expect passes, not which loop 1 passes inside v06d.
4. **The 343 starts without loop 1 are the same schedules under every variant** (same rotations, same round
   constants), so their figures are E-028's exactly: largest 0.1488 at N = 2^14 and 0.1458 at N = 2^18, all under the
   bar. The same holds for their trail weights: all 343 are already proven at 12 and 6. Only the 169 starts that play
   loop 1 can differ for a variant.
5. **Much of the named repair's result is already fixed.** "v06d with loop 1 = (8, 11, 16, 25)" differs from v06c only
   in the ρ4 of loops 2 and 7 (25 → 10, 12 → 31). By the argument of item 1, a ρ4 matters only in rounds 1 and 2, so every
   start (a, b, c) with a, b ∉ {2, 7} has v06c's own 3-round figure: 288 of the 512 starts, 113 of them among the 169
   that play loop 1. `retune3` recorded v06c at N = 2^14 as "0 of 512; worst start (1,2,4) = 0.1666" (a summary; there is
   no per-start record of v06c, and nothing at N = 2^18). So, at N = 2^14, of the repair's 169 starts with loop 1:
   - 113 are v06c's own and at most 0.1666;
   - **56 are unmeasured:**
     - 24, the starts (a, b, 1) with a or b in {2, 7}, differ from v06d's recorded (a, b, 0) and (a, b, 3) only
       through the round-3 constant (loops 0 and 3 of v06d share loop 1's first three rotations (8, 11, 16)). The
       constant changes the samples, so their figures are not recorded; v06d's 24 analogous starts are at most 0.1488
       in E-028's record, which makes a low figure the expectation and nothing more;
     - 32 have no near relative in any record: (1,2,c), (1,7,c), (2,1,c) and (7,1,c), c = 0..7.
   Its start (1,1,1) is the same 3-round schedule as (1,1,1) of v0.5 and of v06c. For the equal-pair table
   (8, 11, 16, 11) the same identity covers 200 starts (a, b ∉ {1, 2, 7}), 25 of them with loop 1 (all in round 3 only).
   One consequence could be checked without a look: the 175 starts of v06d itself that are v06c's own are all at most
   0.1379 in E-028's record, consistent with v06c's 0.1666.
   For the trail bars: the repair shares with v06c all 216 schedules made of loops 0, 1, 3, 4, 5, 6, and v06c's 512
   starts are proven at 12 and 6 (`docs/data/2026-12-10-design/trails-3r-v06c-all512-diff.txt`, `-lin.txt`). So 91 of
   the repair's 169 loop-1 starts are proven already and 78 are new.
6. **How loop 1 came to be (8, 25, 16, 25), and what the search saw of its neighbours** (local logs, see above). The
   v06d search climbed from v06c on estimated 6-round PNB cost, one rotation at a time (ρ1, ρ3 ∈ {8, 16, 24}; ρ2, ρ4 ∈
   1..31), with no rule of spec 4.3 and no bias bar. Its accepted steps: loop 1's ρ2 11 → 26, then 26 → 25, then loop 7's
   ρ4 12 → 31, then loop 2's ρ4 25 → 10; the frozen record `docs/data/v06d-frozen.txt` names step 4 as v06d. The
   screen figure (worst tuning deck, bits) went 142.7 (v06c), 146.2, 146.3, 149.7, 150.5 (v06d): the two loop-1 steps
   are 3.6 of the 7.8 bits gained. So the named repair is v06c with loops 2 and 7 changed, a table the search never
   scored because it moved loop 1 first, and **the rotation the bias bar objects to is the one the PNB-cost search moved
   first.** Steps 5 and 6 went on to loop 1's ρ4: (8,25,16,12) and (8,25,16,26) scored 153.5 and 153.8 on the screen and
   141.5 and 140.4 at full settings, against 144.8 for v06d (ChaCha20: 141.1), which is why the search's second stage
   kept the equal pair. The search's per-deck log (`.scratch/v06d/search.jsonl`) has these loop 1 variants of v06d
   itself (screen, worst of the decks run; the search stopped a candidate once a deck fell below the incumbent):
   full-settings figures only for (8,25,16,12) and (8,25,16,26); all 16 screen decks also for (8,25,16,21), worst 150.5;
   partial screens for (8,25,16,10) (7 decks, 146.1 or lower), (8,25,16,17) (10, 150.4), (8,25,16,20) (4, 142.6), and,
   with ρ2 ≠ 25, for (8,27,16,25) (2 decks, 148.6 or lower), the one member of the ρ2 row the search tried after step 4.
   Three more it tried are outside E-029's rows: (8,3,16,12), (8,22,16,26), (8,31,16,26).
7. The rotations (8, 11, 16, 25) have been loop 1's since v0.3. The v0.4 search, the D-035 retune and `retune3` each
   tried a loop's current set first and kept this one (the D-034 retune began at loop 4 and carried loop 1 over
   untried), so they are loop 1's in v0.5 and in v06c. No other member of
   the ρ2 row was ever loop 1's set in an adopted or frozen table.
8. **The one look at a variant.** While the `verify-table` mode was being written (2026-12-20), a unit test ran "v06d
   with loop 1 = (8, 11, 16, 25)" at N = 2^8, where the bar is 0.3047 and one estimate's standard error is 0.06. Two
   things were read: 144 of the 169 starts that play loop 1 changed value and none of the other 343 did; and start
   (1,1,1) read 0.2656 against v06d's 0.4062. That version of the test was never committed, never ran in CI and left
   no output file; the test was rewritten on a v0.5 variant before its only commit (9ce0005), so that no test prints a
   figure this experiment is waiting for. The figure 0.2656 is v0.5's and v06c's own (1,1,1) at that N (item 5) and can
   be reproduced from the unmodified tables. The committed test `test_names_equal_their_explicit_tables` runs
   `verify-table v06c` at N = 2^8 and compares it without printing. `verify-table v06c` was not run at N = 2^14 or
   above before registration: it would have printed 288 of the repair's starts.

**What this leaves for the run.**
- *ρ2 = 25 or the equal pair?* Items 1 and 2: ρ2 = 25 is enough for a miss whatever ρ4 is, and the equal pair is not
  required. Not known: whether the pair adds to the excess at the starts that play loop 1 in rounds 1 and 2 ((1,1,1),
  (5,1,1), (7,1,1), (6,1,1), (1,1,4)), and whether an equal pair is harmful at a ρ2 the bar otherwise accepts.
- *Does the named repair pass?* At N = 2^14 it comes down to 56 unmeasured starts, 24 of them expected to be low and
  32 with no near relative (item 5). At N = 2^18 nothing is recorded for any of its 169 loop-1 starts.
- *Do other repairs exist?* Unknown; item 3 says where to look.

## Design

Each variant is the v06d table with loop 1 replaced by (8, ρ2, 16, ρ4) and the other seven loops unchanged, measured by
`kci_rotsearch verify-table <table> 14` (about 1.5 min on 8 threads) and, where the analysis section says so, `… 18`
(about 21 min). The variants are listed in the committed file `e029-variants.txt`, the baseline v06d first.

**The variants (D-079): the 2 × 2, the ρ2 row and the ρ4 row, 55 tables beside the baseline.** "Allowed" means the
rules every loop of spec 4.3 meets (ρ2 and ρ4 not multiples of 8, at least one of them odd).

| Part | Variants | Tables | Time | What it can still show (after items 1–5) |
|---|---|---|---|---|
| The 2 × 2 | ρ2 ∈ {11, 25} × ρ4 ∈ {11, 25}: (8,11,16,25) the named repair, (8,25,16,11), (8,11,16,11); (8,25,16,25) is v06d, rerun as the baseline | 3 + baseline | 6 min at 2^14, 63 min at 2^18 | whether the named repair meets the bar (56 unmeasured starts, and N = 2^18); one equal pair at a ρ2 that should pass; one other ρ4 at ρ2 = 25 |
| ρ2 row | (8, x, 16, 25) for the other 26 allowed x | 26 | 39 min, and 21 min for each x that has 0 of 512 at 2^14 (between none and 26: up to 9 h; item 3 suggests 4 to 15) | every single-rotation repair of loop 1, not one |
| ρ4 row | (8, 25, 16, y) for the other 26 allowed y | 26 | 39 min (none can pass, so no 2^18 run) | whether ρ4 = 25, the equal pair, stands out among all ρ4 at the starts with loop 1 in rounds 1 and 2: the direct test of the equal-pair reading, which the 2 × 2 tests with a single ρ4 |

With the trail arm (about 55 min, below) the run is about 3 h 20 min, plus 21 min for each x of the ρ2 row that has 0
of 512 at N = 2^14. Offered and not taken: three more equal pairs, (8, x, 16, x) for x = 3, 5, 13, and the whole loop
(every allowed (8, x, 16, y), 640 tables, about 16 h), which would be a search of one loop and not a diagnostic.

Rules of the run:

- **Tool checks, applied by the scorer to each output file as soon as it is finished and before the next command runs.**
  1. The first output line is `mode verify-table`, N as commanded, `bar = 1.00 x ChaCha's 3-round max|eps| = 0.2072`
     (0.1973 at 2^18); both titles name the variant's table; 512 different starts; the summary line agrees with the
     start lines.
  2. The baseline (v06d through `verify-table` with its explicit table) equals E-028's record `e028-a-verify14.txt`
     line for line, the mode name and the table's name apart.
  3. The 343 start lines without loop 1 equal E-028's (`e028-a-verify14.txt`, `e028-a2-verify18-v06d.txt`) character
     for character.
  4. Exactness (item 1): two tables that differ only in loop 1's ρ4 print the same line for each of the 49 starts that
     play loop 1 in round 3 only. For ρ2 = 25 the reference is E-028's record; for any other ρ2 the variants of the list
     are compared with each other (for example (8,11,16,11) with (8,11,16,25)).
  5. Reported, not a condition: the largest of the starts a variant shares with v06c (item 5) against retune3's 0.1666.
     A largest start over 0.1666 is printed as "NOT consistent with the record". It changes no verdict. It would mean
     that the identity of item 5, the `retune3` record or the measurement code between 2026-12-10 (retune3) and
     2026-12-19 (E-028, which check 2 ties the tool to) is not what this registration assumes; the results note says
     so and looks for the cause.
- **A file that fails check 1 to 4 is void and stops the run.** Nothing is deleted and nothing is rerun by the script.
  The checks are exact consequences of the code, so a void file means the tool, the script or this registration is
  wrong; what follows is written in a dated amendment and is the owner's decision.
- **An interrupted command** (no `# done` line) is run again from its start when the script is started again. Every
  figure is deterministic (fixed seeds; trail weights are proofs), so this cannot change a result. Before the file is
  overwritten the script appends a line to `e029-restarts.txt` (the file, its `# started` line and its length), and
  the results note lists every restart.
- **Order:** the baseline, then the variants in the order of the list, each at N = 2^14; then the N = 2^18 runs that
  are owed; then the trail arm; then the score. Each output file starts with the command, the commit, the machine and
  the time and ends with `# done <time>`.
- **The script refuses to start** unless this file, the list, the script, the scorer and its tests are committed as
  they stand, nothing under `tools/`, `tests/`, `src/`, `include/` or the `Makefile` is changed or untracked (the
  binary is built from all of them), and the commit is on the remote. It rebuilds
  the binary and runs the tests of the frozen tables, of `verify-table`, of `--table` and of the scorer first.
- **Output files** (in this folder): `e029-variants.txt`; `e029-<label>-14.txt` and `e029-<label>-18.txt`;
  `e029-<label>-trails-lin.txt` and `-diff.txt`; `e029-score.txt`; `e029-restarts.txt` if a command was restarted. Labels: `v06d`; `r<x>` for (8,x,16,25); `p<y>` for
  (8,25,16,y); `e<x>` for (8,x,16,x).

**The trail arm (D-079): the named repair only.** If (8, 11, 16, 25) meets the bias bar it is run through the trail
bars with `kci_trails.py table 3 <starts> --table <table> --kind lin --max 6` and `--kind diff --max 12`, on the 169
starts that play loop 1 (the other 343 are proven, item 4): about 5 min linear and 50 min differential. 91 of the 169
are proven already through v06c (item 5); all 169 are run all the same, so that the record stands on its own. The
list marks the variant with the word `trails`. No other variant is run through the trail bars in E-029; a trail run on
another variant would be a new registered step. Offered and not taken: no trail arm; the trail arm for every variant
of the ρ2 row that meets the bias bar.

## Analysis (fixed at registration)

- **A variant meets the bias bar** when its `verify-table` output reads `starts above the bar: 0 of 512` at N = 2^14
  (bar 0.2072) **and** at N = 2^18 (bar 0.1973). The count is the tool's own (its `ABOVE the bar` marks). v0.5 was
  accepted at 2^14 and confirmed at 2^18; here both are required, because up to 55 tables are compared with one bar and
  a pass at 2^14 by less than the sampling error may be a lucky draw.
- **N = 2^18 runs** are owed by the three tables of the 2 × 2 and by every variant with 0 of 512 at 2^14. A variant with
  a start above the bar at 2^14 has missed the bar and is not rerun; if its worst start is over by 0.016 or less (two
  standard errors of one estimate) the report says so, and it is still a miss. v06d's own 2^18 record is E-028's and is
  not rerun.
- **A variant meets a trail bar** when every one of its 169 cases proves a minimum weight of 12 or more (differential)
  and 6 or more (linear). With `--max 12` a case prints either its proven minimum (12 or less) or `13..None`, no trail
  of weight 12 or less; any other line (a solver that stopped early) makes the file void.
- **What counts as "c fixes it" (D-079).** A *repair candidate* is a variant that changes one rotation of loop 1:
  the ρ2 row, the named repair included. A table that changes two rotations is not a repair candidate: the equal pair
  (8, 11, 16, 11) and the variants (8, 25, 16, y) are diagnostic only. **A repair candidate fixes the miss when it
  meets the bias bar as defined above and both trail bars.** Its worst start against v0.5's own (0.2009 at 2^14,
  0.1905 at 2^18) is reported as a figure and is not a condition (v0.5 itself sat 0.006 under the bar, and nothing
  was ever claimed for a margin). With the trail arm on the named repair only, the verdict has four values, printed
  by the scorer:
  - *yes:* the named repair meets the bias bar and both trail bars;
  - *no:* no variant of the ρ2 row meets the bias bar, or the named repair is the only one that does and it misses
    a trail bar. Within the variants tested, which are every allowed single-rotation change of ρ2, "c will not fix
    it" in D-078's sense;
  - *not decided inside E-029:* the named repair does not fix the miss, and one or more other variants of the ρ2 row
    meet the bias bar. Each is reported as "meets the bias bar, trail bars not run"; saying one of them fixes the
    miss needs a registered trail run on it;
  - *pending,* while a file the verdict needs is missing.

  **E-029 names no winner among several candidates:** it reports the set that meets the bias bar; choosing one is a
  design decision for the owner. Offered and not taken as the criterion: the bias bar alone; the bias bar with v0.5's
  margin as a condition; counting a two-rotation table as a repair.
- **ρ2 against the equal pair.** Reported as a 2 × 2 table of (number of starts above the bar, worst start, value of
  (1,1,1)) for ρ2 ∈ {11, 25} × ρ4 ∈ {11, 25}, with v06d as the (25, 25) cell; with the ρ4 row, also the value of (1,1,1),
  (5,1,1), (7,1,1), (6,1,1) and (1,1,4) for every y. No test statistic: the figures are exhaustive over starts. Where
  two figures are compared (E29-3, E29-8) the margin is two standard errors of a difference of two estimates: 0.022 at
  N = 2^14 and 0.006 at N = 2^18.
- Reported for every variant: starts above the bar, the worst start and its value, the worst start by the rounds that
  play loop 1 (round 1, 2 or 3 only; pairs; all three), as in E-028's post hoc item 1, and the 4-round figure of its
  worst start, which `verify-table` prints. For each variant that meets the bias bar: its worst start against v0.5's.
- Every reading in "What a result means" is limited to the cells measured. The scorer
  (`tools/analysis/e029_score.py`) applies this section and prints every verdict; nothing is scored by hand.

## Predictions (drafted by Claude; all eight kept by the owner, D-079)

| ID | Part | Prediction | Scored as |
|---|---|---|---|
| E29-1 | 2 × 2 | v06d with loop 1 = (8, 11, 16, 25) meets the bias bar. | 0 of 512 above at N = 2^14 and at 2^18 |
| E29-2 | 2 × 2 | With ρ2 = 25 the miss does not need the equal pair: (8, 25, 16, 11) is still over the bar at the start that plays loop 1 three times, not only at (2,5,1). | (1,1,1) marked above the bar at N = 2^14 and 2^18 |
| E29-3 | 2 × 2 | The equal pair still costs something at ρ2 = 25: (1,1,1) is lower with ρ4 = 11 than with ρ4 = 25. | (1,1,1) of (8,25,16,11) below v06d's by more than 0.022 at 2^14 (below 0.3194) and by more than 0.006 at 2^18 (below 0.3371) |
| E29-4 | 2 × 2 | An equal pair is harmless at a ρ2 the bar accepts: (8, 11, 16, 11) meets the bias bar. | 0 of 512 above at N = 2^14 and 2^18 |
| E29-5 | ρ2 row | The ρ2 that missed the bias rule every time in the search records miss it here: no x of {1, 7, 9, 14, 15, 17, 22, 23, 30, 31} passes. | none of them has 0 of 512 at N = 2^14 |
| E29-6 | ρ2 row | A repair exists among the large ρ2 as well: at least one x ≥ 17 meets the bias bar. | some x ≥ 17 with 0 of 512 at N = 2^14 and 2^18 |
| E29-7 | trail arm | The named repair keeps the trail bars. | all 169 cases prove 12 or more, all 169 prove 6 or more; scored only if E29-1 is met, otherwise "not run" |
| E29-8 | ρ4 row | The equal pair does not stand out: some other ρ4 at ρ2 = 25 gives (1,1,1) as large as v06d's. | some y ≠ 25 with (1,1,1) at N = 2^14 of 0.3414 − 0.022 = 0.3194 or more |

Reasoning. **E29-1** rests on the record for most of its starts at N = 2^14 (item 5): what it risks is 56 unmeasured
starts, the 32 with loop 2 or 7 beside loop 1 in rounds 1–2 above all, and the N = 2^18 confirmation. It is kept because it is the
bar itself. **E29-2:** item 2 has the same four rotations at 0.2985 as loop 7 of another table, start not recorded; if
that was the constant start, E29-2 is near a restatement too (the loop number changes the round constants only), and
if it was not, the prediction rests on little. **E29-3** is the weakest: one ρ4 cannot tell "the pair costs" from
"ρ4 = 11 happens to be a better value than 25"; only the ρ4 row can, which is E29-8. **E29-3 and E29-8 pull in
opposite directions on purpose:** E29-8 is Claude's actual expectation (item 2's four figures run from 0.30 to 0.41
with ρ4 ≠ 25, against v06d's 0.34), and E29-3 is the one prediction that would show the pair matters at this ρ4.
**E29-4** shares its 49 round-3-only starts with E29-1 exactly (tool check 4), so a miss of E29-1 at one of them is a
miss of E29-4 too; beyond that it has no bias record behind it: the searches that applied the bias rule never tried an equal pair (their
rule excluded ρ2 = ρ4); the PNB-cost search that made v06d did, with no bias bar. **E29-5** restates item
3's "missed every time" set (25 is v06d itself). **E29-6** goes with item 3's other half: eight values of ρ2 ≥ 17 met
the bias rule in some table, four of them over all 169 starts of a complete table. The first draft predicted the
opposite ("no x ≥ 17 passes") from a miscount of the records; the reviewers' recount is what item 3 now says.

Not predictions, because they are certain (item 1): every table (8, 25, 16, y) misses the bar, and (2,5,1) keeps its
value under each of them.

## What a result means

Verdicts are the scorer's. "Fixes the miss" is the criterion of the analysis section.

| Outcome | Reading |
|---|---|
| E29-1 met and E29-7 met | "c fixes it": yes. A single-rotation repair of loop 1 exists that meets both bars. What follows for the table is not decided here (below). This experiment adopts nothing. |
| E29-1 met, E29-7 missed | The named repair meets the bias bar and loses a trail weight that v06d had: it does not fix the miss. The start and the trail are published. "c fixes it" is then "no", or "not decided inside E-029" if another x of the ρ2 row meets the bias bar. |
| E29-1 missed, another x of the ρ2 row meets the bias bar | "Not decided inside E-029." A repair by one rotation may exist but not the expected one, and not with the rotations loop 1 had from v0.3 to v06c (item 7). Each such x is reported as "meets the bias bar, trail bars not run"; a trail run on it is a new registered step. |
| E29-1 missed, only the equal pair (8, 11, 16, 11) passes | "c fixes it": no. A two-rotation table is not a repair candidate (D-079); the pass is reported. |
| No variant of the ρ2 row meets the bias bar | "c fixes it": no. No allowed change of loop 1's ρ2 alone meets the bar while the other seven loops stay, and no change of ρ4 alone can (item 1); D-078 then points to option b. |
| Several x of the ρ2 row meet the bias bar | E-029 reports the set and ranks nothing. Choosing among them is a design decision for the owner (MtG framing, D-029). |
| E29-2 met, E29-8 met | At ρ2 = 25 the equal pair plays no visible part: other ρ4 do as badly. |
| E29-2 met, E29-8 missed | ρ4 = 25 gives the largest (1,1,1) of the row by more than the margin: the pair adds to the miss, on top of ρ2 = 25. |
| E29-2 missed at both N | With ρ4 = 11 the constant start is under the bar and the miss is left to round-3 starts such as (2,5,1): at this ρ4 the pair matters in rounds 1 and 2. E29-8 says whether that holds for other ρ4. |
| E29-2 missed at one N only | (1,1,1) of (8, 25, 16, 11) sits at the bar: over it at one sample count and under it at the other (the bars differ, 0.2072 and 0.1973). Reported as a near miss of the prediction, not read either way. |
| E29-3 met or missed | Read only with E29-8: on its own it is one cell. |
| E29-4 met | An equal pair did no harm at ρ2 = 11. One table; nothing is said of other ρ2. |
| E29-4 missed while E29-1 is missed | ρ2 = 11 does not pass inside v06d with either ρ4. If both miss at round-3-only starts (shared exactly, tool check 4), that is one finding about ρ2 = 11 and says nothing about the pair. |
| E29-4 missed while E29-1 is met | An equal pair is harmful on its own at ρ2 = 11. Whether a rule "ρ2 ≠ ρ4" goes back into a future search is the owner's decision, not a consequence written here. |
| E29-5 or E29-6 missed | The search records were a poor guide to loop 1 inside v06d; reported with the list of x. |

None of this changes E-028's record or the specification's statement of it. v06d is not edited (D-070, D-076).

**If a repair fixes the miss, what follows is not decided at registration (D-079).** The owner decides after the
result. The options as they were put: (i) the repaired table becomes the v0.7 candidate; (ii) option b is run anyway,
with the repair as one starting point of a search that scores both criteria; (iii) v06d stays and the record says
that a repair exists. Recorded here before the result, so that the choice is made knowingly, is what (i) involves:
- a changed loop 1 is a new table, so a new version: frozen under a new name, new test vectors (`make vectors`), spec
  and report changes, and files that older tools refuse;
- v06d's held-out record (E-025) does not carry over. Keys 5000–5063 and 7000–7063 and the 119 replayed sextuples are
  spent, and the tuning decks 6000–6031 are not held-out, so a held-out test needs fresh keys;
- its 6-round PNB record is unknown. The search's screen had v06c at 142.7 and the table after the two loop-1 steps at
  146.3 (item 6); the repair is neither, and no figure exists for it. A 3-round pass says nothing about 6 rounds;
- the backward criterion and 4-round trail bounds were not run on v06d (E-028, "Not in this experiment") and would be
  owed by a v0.7 candidate as well.

## Tooling

- `kci_rotsearch verify-table TABLE [log2_samples [tolerance]]` (merged, PR 54): the `verify-v06d` checks and output on
  a named or explicit table; reproduces `e028-a-verify14.txt` for the frozen v06d table.
- `kci_trails.py --table TABLE` (merged, PR 55): trail bounds for bare decks on a named or explicit table; reproduces
  E-028's weights for the frozen v06d table.
- Committed with this file: `tools/analysis/run_e029.sh` (the order and the refusals above),
  `tools/analysis/e029_score.py` with `tests/analysis/test_e029_score.py` (the tool checks, the analysis section, the
  verdicts; tested on synthetic files only: E-028's record with made-up figures), and `e029-variants.txt`.
  Before registration the script was dry-run in a throwaway repository with stand-ins for the binary and the solver
  (twelve scenarios: a whole run, a restart, a void baseline, a tool that dies mid-file, two void trail files, a
  repair that misses the bias bar, four refusals to start, a list with row members); nothing was measured.

## Not in this experiment

- No PNB cost, no keys, no held-out set. Whether a repaired table keeps v06d's 6-round record is not measured here.
- No backward criterion (`verify3`, v06c's selection rule): unmeasured for v06d and for any variant.
- No change to loops other than loop 1, and no change to ρ1 or ρ3.
- No 4-round or nonce-only trail bounds.

**Arms offered to the owner and left out (D-079):**
- *The backward criterion on the variants that meet the bias bar.* `kci_rotsearch verify3` is wired to the v0.5 table
  and would have needed the same explicit-table change first. It was a selection rule for v06c, not a v0.5 bar, and
  v06d was never run through it either.
- *A PNB screen of the variants that meet the bias bar, on the tuning decks 6000–6015 at the search's screen
  settings.* It would say whether a repair is nearer v06c's 142.7 or v06d's 150.5 without touching held-out keys.
- *`verify-table v06c` at N = 2^14 and 2^18:* the per-start record of v06c that item 5 lacks, which would have turned
  tool check 5 into an exact check on 288 starts of the repair.

## Choices put to the owner at acceptance (D-079)

1. **Variants:** the 2 × 2, with or without the ρ2 row, the ρ4 row and three more equal pairs; or the whole loop.
   *Taken: the 2 × 2 with the ρ2 row and the ρ4 row.*
2. **What counts as "c fixes it":** the bias bar at both sample counts; that with v0.5's margin; or both bars. And
   whether a table that changes two rotations of loop 1 may count as a repair. *Taken: both bars, the margin reported
   as a figure; one rotation only.*
3. **Trail bars:** none, for the named repair only, or for every ρ2-row variant that meets the bias bar. *Taken: the
   named repair only.*
4. **If a repair fixes the miss:** it becomes the v0.7 candidate, b is run anyway, or v06d stays and the repair is
   recorded. *Taken: decided after the result.*
5. **Extra arms:** the backward criterion, the tuning-deck PNB screen, the v06c reference run. *Taken: none.*
6. **The predictions E29-1 to E29-8:** keep, change or strike. *Taken: all eight kept as drafted.*
