# E-029 results: with ρ2 = 25 in loop 1 the table misses the bias bar whatever ρ4 is, and v06d with loop 1 = (8, 11, 16, 25) meets all three 3-round bars

Pre-registration: `E-029-preregistration.md` (commit 2843586, committed and pushed 2026-12-21T20:46Z, before anything
ran; accepted by the owner with the choices listed at its end, D-079). Script: `tools/analysis/run_e029.sh`. Scorer:
`tools/analysis/e029_score.py`; its report is `e029-score.txt`, and every verdict below is copied from it. Raw output:
`e029-<label>-14.txt` for the 56 tables of `e029-variants.txt`, `e029-<label>-18.txt` for the 15 that owed a run at
N = 2^18, and `e029-r11-trails-lin.txt` and `e029-r11-trails-diff.txt`. Every file ends with its `# done` line. No
command was restarted (there is no `e029-restarts.txt`) and no file was void. The registration is not edited; three
loose phrases in it are noted where they matter (under Run, under the ρ4 row and in post hoc item 6). It provides for
a dated amendment; none is added, because none of the three changes a check the scorer applies, a figure or a verdict.

Each table is v06d with loop 1 replaced and the other seven loops unchanged. Labels: `v06d` is the baseline
(8, 25, 16, 25); `r<x>` is (8, x, 16, 25); `p<y>` is (8, 25, 16, y); `e11` is (8, 11, 16, 11). `r11`,
loop 1 = (8, 11, 16, 25), is the named repair: the rotations loop 1 had from v0.3 to v06c.

Terms. A start (a, b, c), the glossary's deck start, names the loops a deck plays in rounds 1, 2 and 3. There are
8³ = 512; 169 contain loop 1 and 343 do not. The bias bar is ChaCha20's own 3-round single-bit bias as the same tool
measures it with the same seed: 0.2072 at N = 2^14 samples and 0.1973 at N = 2^18. A table meets it with 0 of 512 starts
above at both sample counts. v06d has six starts above it (E-028): (1,1,1), (5,1,1), (7,1,1), (6,1,1), (1,1,4) and
(2,5,1). The trail bars are the SAT-proven minimum 3-round trail weights 12 (differential) and 6 (linear). An allowed
ρ2 or ρ4 is here one of the 28 values from 1 to 31 that are not multiples of 8 (the registered rule also wants one of
the two odd; with the other rotation at 25 it excludes none). The ρ2 row is the 27 tables `r<x>`, the
named repair included; with v06d it covers all 28 allowed ρ2. The ρ4 row is the 27 tables `p<y>`; with v06d it covers
all 28 allowed ρ4. (The registration's design table lists 26 in each and puts `r11` and `p11` in the 2 × 2.)

## Run

`sh tools/analysis/run_e029.sh` at commit 2843586, WSL x86-64, 8 threads, gcc 15.2.0. Started 2026-12-21T20:46Z,
finished 2026-12-22T04:35Z: 7 h 49 min in the registered order.

| Part | Command | Time | Registered estimate |
|---|---|---|---|
| N = 2^14: the baseline and 55 variants | `kci_rotsearch verify-table <table> 14` | 1 h 19 min, 1.4 min a table | 1.5 min a table |
| N = 2^18: 15 variants | `kci_rotsearch verify-table <table> 18` | 5 h 33 min, 22 min a table | 21 min a table |
| Trail arm, linear | `kci_trails.py table 3 <169 starts> --table <table> --kind lin --max 6 --jobs 8` | 5 min (0.6 solver-hours; 7–19 s per case) | 5 min |
| Trail arm, differential | the same, `--kind diff --max 12` | 51 min (6.7 solver-hours; 87–208 s per case, mean 143 s) | 50 min |

The registration put the run at about 3 h 20 min plus 21 min for each of the 26 x outside the 2 × 2 with 0 of 512 at
N = 2^14. Twelve had that, which makes 7 h 32 min.

Before the run the script ran `make` and the tests of the frozen tables, of `verify-table`, of `--table` and of the
scorer: 61 tests, of which 59 passed and 2 were skipped (the two opt-in slow checks). `make` found the binary current
and did not rebuild it. The registration says the script "rebuilds the binary"; the registered script runs `make`,
which rebuilds only when a source is newer than the binary, and none was. The binary had been built at 20:45Z, a
minute before the registration commit. Its sources (`tools/analysis/kci_rotsearch.c`,
`tools/analysis/analysis_common.h` and the library built from `src/` and `include/`) were older than it and are not
touched by that commit, which adds the registration, the variant list, the run script and the scorer with its tests.
Tool check 2 ties that binary to E-028's record.

The scorer applied the registered tool checks to each file as it finished, before the next command ran. Checks 1 to 4
held for all 71 bias files: the baseline reproduced E-028's record line for line, the mode name and the table's name
apart; in every file the 343 starts without loop 1 print E-028's lines character for character; and tables that differ
only in loop 1's ρ4 print identical lines for the 49 starts that play loop 1 in round 3 only. Check 5 (reported, not a
condition): the 288 starts the named repair shares with v06c have a largest value of 0.1379 at N = 2^14, and the 200 of
the equal-pair table the same, consistent with `retune3`'s record of v06c's worst start, 0.1666. Both trail files hold
a proven weight for every case: none stopped at `--max`, timed out or crashed.

One start in the 71 files prints exactly the bar: (1,1,4) of (8, 25, 16, 7) at N = 2^14, 0.2072. The tool compares
unrounded values and does not mark it. That table misses with 11 starts above either way.

## Verdicts (as registered)

| ID | Prediction | Result | Verdict |
|---|---|---|---|
| E29-1 | v06d with loop 1 = (8, 11, 16, 25) meets the bias bar | 0 of 512 above at N = 2^14, worst start (5,7,0) = 0.1488; 0 of 512 at 2^18, worst (7,2,2) = 0.1458 | **PASS** |
| E29-2 | with ρ2 = 25 the miss does not need the equal pair: (8, 25, 16, 11) is over the bar at (1,1,1) at both N | (1,1,1) = 0.3011 at 2^14 and 0.2923 at 2^18; 4 of 512 starts above at both | **PASS** |
| E29-3 | the equal pair still costs something at ρ2 = 25: (1,1,1) is lower with ρ4 = 11 than with ρ4 = 25, by more than 0.022 at 2^14 and 0.006 at 2^18 | 0.3011 against 0.3414, and 0.2923 against 0.3431 | **PASS** |
| E29-4 | an equal pair is harmless at a ρ2 the bar accepts: (8, 11, 16, 11) meets the bias bar | 0 of 512 above at both N; worst start (1,0,0) = 0.1718 at 2^14, (1,1,4) = 0.1737 at 2^18 | **PASS** |
| E29-5 | no x of {1, 7, 9, 14, 15, 17, 22, 23, 30, 31} has 0 of 512 at 2^14 | each has between 2 (x = 9) and 58 (x = 31) starts above | **PASS** |
| E29-6 | at least one x ≥ 17 meets the bias bar at both N | six do: x = 19, 20, 26, 27, 28, 29 | **PASS** |
| E29-7 | the named repair keeps the trail bars on the 169 starts that play loop 1 | 169 of 169 prove differential weight 12, 169 of 169 prove linear weight 6; every case exactly at the bar, as in v06d | **PASS** |
| E29-8 | the equal pair does not stand out: some y ≠ 25 gives (1,1,1) of 0.3194 or more at 2^14 | 15 of the 27 other y do, and 13 of them give more than v06d's own 0.3414; largest y = 17, 0.4368 | **PASS** |

All eight are met. The registration said beforehand how much that is worth. E29-5 restated the set that had missed
every time in the old search records. E29-1 rested on old records for all but 56 of its 512 starts at N = 2^14; what it
risked was those 56 starts and the run at N = 2^18. E29-2 was near a restatement only if an old record's figure for
the same four rotations (0.2985) belonged to the start that plays one loop three times, which the record does not say.
E29-3 and E29-8 were registered to pull in opposite directions, and E29-3 is read only with E29-8: its PASS is not
evidence that the equal pair costs anything (below). E29-6 is scored on the bias bar alone: it shows that large ρ2 can
meet the bias bar, not that one of them is a repair. E29-7 was proven beforehand for 91 of its 169 starts through
v06c's record (registration, item 5); 78 were new.

**"c fixes it" (the registered criterion, D-079): yes.** Option c is a narrow repair of loop 1 alone, which the
registration's question sets against a v0.7 search from both criteria (option b). The criterion: a table that changes
one rotation of loop 1 meets the bias bar at both sample counts and both trail bars. The scorer's line is
`c fixes it: yes: r11 (8,11,16,25)`. v06d with only loop 1's ρ2 changed from 25 to 11 has no start above ChaCha20's
3-round bias at either sample count, and the 169 starts that play loop 1 prove the trail weights 12 and 6; the other
343 starts are v06d's own schedules and were proven in E-028. That table meets all three bars the v0.5 table was
accepted by: the bias bar and the two trail bars. The verdict names r11 because the registered trail arm ran on it
alone, not because the thirteen tables below were ranked. **E-029 adopts nothing: v06d is not edited, and what follows
is the owner's decision, still open (D-079 left it to be decided after the result).**

The registered question had two halves.

- *Is it ρ2 = 25 or the equal pair?* ρ2 = 25. All 28 tables with ρ2 = 25 miss the bar: v06d and the 27 with another
  ρ4. Each misses at (2,5,1), which keeps 0.2152 to the last digit, as the registration proved it must. Each also
  misses at (1,1,1), which reads 0.2391 to 0.4368 at N = 2^14. At (1,1,1) the pair ρ2 = ρ4 = 25 is mid-row: 13 other
  ρ4 give a larger value and 14 a smaller one. The registered reading for this outcome (E29-2 and E29-8 met) is: at
  ρ2 = 25 the equal pair plays no visible part; other ρ4 do as badly. That reading rests on (1,1,1), the start E29-8
  is scored on; post hoc item 1 says where it stops. E29-3's difference is one cell of that row: ρ4 = 11 gives one of
  its lower values. E29-4: one equal pair at a ρ2 the bar accepts, (8, 11, 16, 11), still meets the bar. As
  registered: an equal pair did no harm at ρ2 = 11; one table, and nothing is said of other ρ2. "No harm" means that
  the bar is met. The 2 × 2 below has the figures: against the named repair its worst start is higher (0.1718 against
  0.1488, and 0.1737 against 0.1458) and its (1,1,1) is lower (0.0809 against 0.1304, and 0.0796 against 0.1269). One
  table cannot say whether either difference comes from the pair being equal or from ρ4 = 11 as a value, and neither
  comparison is a registered criterion.
- *Is there a loop 1 with which the other seven loops of v06d meet the bar?* Yes: 13 of the 27 other allowed values of
  ρ2 meet the bias bar at both sample counts, the named repair among them (next section). No change of ρ4 alone can,
  and none does.

## Secondary results (registered)

**The ρ2 row: every allowed value of loop 1's ρ2, with ρ4 = 25.** "Above" is the number of the 512 starts over the bar.
A table with a start above at N = 2^14 has missed the bar and was not run at 2^18, as registered.

| ρ2 | N = 2^14: above, worst start | N = 2^18: above, worst start | Meets the bias bar |
|---|---|---|---|
| 1 | 25, (1,1,4) = 0.7272 | not run | no |
| 2 | 2, (1,1,4) = 0.4709 | not run | no |
| 3 | 0, (2,2,1) = 0.1892 | 0, (2,5,1) = 0.1894 | yes |
| 4 | 0, (2,5,1) = 0.1969 | 0, (2,5,1) = 0.1905 | yes |
| 5 | 0, (5,7,0) = 0.1488 | 0, (7,2,2) = 0.1458 | yes |
| 6 | 0, (1,1,1) = 0.1614 | 0, (1,1,1) = 0.1487 | yes |
| 7 | 7, (1,1,1) = 0.3427 | not run | no |
| 9 | 2, (1,1,1) = 0.2372 | not run | no |
| 10 | 0, (5,1,1) = 0.1625 | 0, (5,1,1) = 0.1584 | yes |
| 11 (the named repair) | 0, (5,7,0) = 0.1488 | 0, (7,2,2) = 0.1458 | yes |
| 12 | 1, (1,1,4) = 0.2195 | not run | no |
| 13 | 0, (5,7,0) = 0.1488 | 0, (7,2,1) = 0.1458 | yes |
| 14 | 10, (1,1,4) = 0.4047 | not run | no |
| 15 | 32, (1,1,4) = 0.6163 | not run | no |
| 17 | 20, (1,1,4) = 0.5549 | not run | no |
| 18 | 3, (1,1,4) = 0.2812 | not run | no |
| 19 | 0, (2,5,1) = 0.1807 | 0, (2,5,1) = 0.1823 | yes |
| 20 | 0, (7,1,1) = 0.1991 | 0, (7,1,1) = 0.1927 | yes |
| 21 | 1, (2,2,1) = 0.3739 | not run | no |
| 22 | 7, (2,2,1) = 0.4091 | not run | no |
| 23 | 25, (1,1,1) = 0.4908 | not run | no |
| 25 (v06d) | 6, (1,1,1) = 0.3414 | 6, (1,1,1) = 0.3431 (E-028) | no |
| 26 | 0, (5,1,1) = 0.1807 | 0, (5,1,1) = 0.1707 | yes |
| 27 | 0, (2,7,1) = 0.1737 | 0, (2,7,1) = 0.1687 | yes |
| 28 | 0, (5,7,1) = 0.1608 | 0, (6,6,1) = 0.1536 | yes |
| 29 | 0, (1,7,4) = 0.1700 | 0, (1,7,4) = 0.1664 | yes |
| 30 | 15, (1,1,4) = 0.4558 | not run | no |
| 31 | 58, (1,1,4) = 0.6353 | not run | no |

Where several starts print the same figure the first in order is named, as in `e029-score.txt`: (7,2,2) = 0.1458 is
the figure E-028's note gives to (7,2,7), and for x = 13 the start named at 2^18, (7,2,1), prints the same 0.1458 as
four starts without loop 1 (read from `e029-r13-18.txt`; the scorer's report names only the first).

Thirteen values meet the bias bar: **x = 3, 4, 5, 6, 10, 11, 13, 19, 20, 26, 27, 28, 29.** Fourteen miss it: x = 1, 2,
7, 9, 12, 14, 15, 17, 18, 21, 22, 23, 30, 31. Every table that was clear at 2^14 was clear at 2^18 too (14 of 14, the
equal-pair table included). One miss is within two standard errors of one estimate (0.016) of the bar: x = 12, one
start, (1,1,4) = 0.2195, 0.012 over. It is a miss as registered and was not run at N = 2^18. Of the 42 tables that miss
at 2^14, only v06d (E-028) and (8, 25, 16, 11) have a record at 2^18, and both miss there too.

Only x = 11 was run through the trail bars. The other twelve are, in the registration's words, "meets the bias bar,
trail bars not run": saying that one of them fixes the miss needs a registered trail run on it. As registered, E-029
reports the set and ranks nothing; choosing among them is a design decision for the owner.

**Margin against v0.5 (a figure, not a condition).** v0.5's own worst start is 0.2009 at N = 2^14 and 0.1905 at 2^18.
Of the thirteen, all but x = 20 are no higher at both sample counts; x = 4 equals v0.5's figure at 2^18 (0.1905).
x = 20 is under v0.5's at 2^14 (0.1991) and above it at 2^18 (0.1927), while under the bar at both. The equal-pair
table (8, 11, 16, 11), which is not a repair candidate, is also no higher at both (0.1718 and 0.1737).

**The 2 × 2** (starts above the bar; worst start; value of (1,1,1); each as N = 2^14 / N = 2^18).

| | ρ4 = 11 | ρ4 = 25 |
|---|---|---|
| ρ2 = 11 | 0 / 0 above; worst 0.1718 / 0.1737; (1,1,1) = 0.0809 / 0.0796 | 0 / 0 above; worst 0.1488 / 0.1458; (1,1,1) = 0.1304 / 0.1269 |
| ρ2 = 25 | 4 / 4 above; worst 0.3011 / 0.2923; (1,1,1) = 0.3011 / 0.2923 | 6 / 6 above; worst 0.3414 / 0.3431; (1,1,1) = 0.3414 / 0.3431 (v06d) |

**The ρ4 row: every allowed value of loop 1's ρ4, with ρ2 = 25, at N = 2^14.** All 27 with y ≠ 25 miss the bar, as they
had to (the 26 of the registered row and (8, 25, 16, 11) of the 2 × 2). Between 2 (y = 14, 20, 21) and 15 (y = 2) starts
are above; v06d's y = 25 has 6, with 15 values of y above it, 3 level with it (y = 1, 18, 22) and 9 below. That is a
count of starts, not of separate failures (post hoc item 1). The table of (1,1,1), (5,1,1), (7,1,1), (6,1,1) and
(1,1,4) for every y is in `e029-score.txt` under "rho4 row". The registration calls these five "the starts that play
loop 1 in rounds 1 and 2". They are (1,1,1) and v06d's four other failing starts with loop 1 in round 1 or 2, where a
ρ4 can matter: (1,1,4) plays it in rounds 1 and 2, the other three in rounds 2 and 3. That is not the group "rounds 1
and 2" of the table below, and no verdict depends on the wording: E29-2, E29-3 and E29-8 are scored on (1,1,1).

**Where loop 1 sits.** The worst start of each group of starts, by the rounds that play loop 1, for v06d and for the
named repair (N = 2^14 / N = 2^18). The same grouping for all 56 tables is in `e029-score.txt`.

| Rounds that play loop 1 | Starts | v06d, loop 1 = (8, 25, 16, 25) | Named repair, loop 1 = (8, 11, 16, 25) |
|---|---|---|---|
| none | 343 | 0.1488 / 0.1458 | the same starts and figures |
| round 1 only | 49 | 0.0892 / 0.0833 | 0.0764 / 0.0666 |
| round 2 only | 49 | 0.1674 / 0.1583 | 0.1367 / 0.1273 |
| round 3 only | 49 | 0.2152 / 0.2150 | 0.1488 / 0.1385 |
| rounds 1 and 2 | 7 | 0.2166 / 0.2088 | 0.1304 / 0.1269 |
| rounds 1 and 3 | 7 | 0.1646 / 0.1697 | 0.0688 / 0.0616 |
| rounds 2 and 3 | 7 | 0.2657 / 0.2567 | 0.1006 / 0.0959 |
| all three, (1,1,1) | 1 | 0.3414 / 0.3431 | 0.1304 / 0.1269 |

With the named repair no start that plays loop 1 is above the worst of the 343 that do not, at either sample count
(the same holds for x = 5 and 13; post hoc item 5).

**4 rounds.** `verify-table` prints the 4-round figure of each table's worst start at N = 2^20. For all 56 tables it is
between 0.0039 and 0.0052, under the threshold of 0.0059 (ChaCha20: 0.0041). The largest, 0.0052, belongs to x = 1, the
table with the largest 3-round figure of the run (0.7272); the next largest is 0.0047. x = 31, with the most starts
above the 3-round bar (58, worst 0.6353), reads 0.0041. The 15 files at N = 2^18 print the 4-round figure of their 2^18
worst start (a different start from the 2^14 one in six files) at N = 2^24: 0.0010 to 0.0012 against a threshold of
0.0015 (ChaCha20: 0.0011). The named repair reads 0.0046 at 2^20 and 0.0011 at 2^24, at the starts (5,7,0) and (7,2,2),
which play no loop 1 and are schedules v06d shares. The 4-round figure that plays its loop 1 is the constant deck of
loop 1: 0.0330 against a threshold of 0.0469 at N = 2^14, and 0.0090 against 0.0117 at 2^18. The eight constant decks
at 4 rounds are under their threshold in every file (at N = 2^18: 0.0076 to 0.0093 against 0.0117; ChaCha20 0.0096).
The 2^24 and constant-deck figures are read from the raw files; the scorer's report has the 2^20 figures only.

**Trails, the named repair.** Linear: 169 of 169 at weight 6, every one with the per-round split 2, 0, 4. Differential:
169 of 169 at weight 12, 161 with the split 6, 0, 6 and 8 with 9, 1, 2 (the eight starts (4,1,c)). Every case is
exactly at the bar: none below, and none printed `7..None` or `13..None`, which is what a case with no trail at the bar
would print. The weights are the scorer's; the splits are read from the raw files and are not in its report.

## Post hoc readings (not registered; leads, not results)

1. **Where the registered reading of the equal pair stops.** E29-8 is scored on (1,1,1). There ρ4 = 25 is 14th of the
   28 values of ρ4. By the number of starts above the bar it shares 16th place with y = 1, 18 and 22 (6 each), but
   that number is not a count of separate failures. Starts that differ only in a round-3 loop with the same ρ1, ρ2
   and ρ3 (loops 0 and 3; loops 2, 5, 6 and 7) are one permutation up to the round-3 constant and the last rotation.
   They mostly print one figure (E-028, post hoc item 4) and are counted two or four times, and none of v06d's six
   failing starts is of that kind. With each such group counted once, ρ4 = 25 still has 6; five ρ4 have more (y = 2,
   7, 9, 10, 23), two as many (18, 31) and twenty fewer. Of v06d's five other failing starts, (2,5,1) cannot move with
   ρ4. On the remaining four ρ4 = 25 is not mid-row. It gives the largest (5,1,1) of the row: 0.2657, against 0.2472
   at y = 31, a lead of 0.0185, inside the 0.022 margin. It gives the second largest (7,1,1), the fourth largest
   (6,1,1) and the sixth largest (1,1,4). It is the only ρ4 with (1,1,1) and all four of these over the bar; no other
   ρ4 has more than three of the five. These are v06d's own failing starts, so part of that is selection: the other
   ρ4 fail at starts of their own. What the row supports is "ρ2 = 25 misses with every ρ4, and ρ4 = 25 is not the
   worst of them", not "ρ4 = 25 is an ordinary value at every start".
2. **The old search records were a fair guide, not an exact one** (registration, item 3). Of the 26 variants of the
   ρ2 row that the records covered, they were right for 23. All ten that "missed every time" miss here (the eleventh
   of that set, x = 25, is v06d itself). Three that had met the bias rule in some other table miss inside v06d:
   x = 12 (one start, 0.012 over), x = 18 (three starts, worst 0.2812) and x = 21 (one start, (2,2,1) = 0.3739),
   although 21 was in the "never missed" set and 12 had been accepted by a search's full rule. x = 2, never tried
   before, misses at (1,1,1) = 0.3336 and (1,1,4) = 0.4709.
3. **Different ρ2 fail at different starts.** The worst start of the fourteen ρ2 that miss is (1,1,4) for nine of
   them (x = 1, 2, 12, 14, 15, 17, 18, 30, 31), (1,1,1) for three (7, 9, 23) and (2,2,1), which plays loop 1 in round 3
   only, for two (21, 22). With x = 21 the starts that play loop 1 in round 1 or 2 are low ((1,1,1) = 0.0553, none
   above 0.1423), and the table's four highest starts all play loop 2 in round 1 or 2 and loop 1 in round 3 only:
   (2,2,1) = 0.3739, the one start over the bar, then (2,7,1) = 0.1945, (2,5,1) = 0.1818 and (7,2,1) = 0.1608.
   Neighbouring values can fall on opposite sides of the bar (x = 20 meets it, x = 21 misses by 0.17), and (1,1,1),
   the start that plays loop 1 three times, does not tell whether a table meets it: x = 12 and x = 21 miss with
   (1,1,1) under the bar.
4. **Two of the thirteen pass at N = 2^14 by less than the 0.016 the registration uses for a near miss.** The
   registration required both sample counts because a pass at 2^14 by less than the sampling error may be a lucky
   draw. One estimate's standard error is about 0.008 at 2^14 and 0.002 at 2^18; 0.016 is two of them at 2^14. With
   the bar taken as a fixed number, x = 20 is 0.008 under it at 2^14 and 0.005
   under at 2^18, and x = 4 is 0.010 and 0.007 under: little more than one standard error at 2^14, and 2.4 and 3.5 at
   2^18. The bar is itself the tool's estimate for ChaCha20 at the same N. By the registration's margin for a
   difference of two estimates (0.022 at 2^14, 0.006 at 2^18), a third table is inside it at 2^14: x = 3, 0.018 under.
   At 2^18 x = 20's 0.005 is inside it, and x = 4's 0.007 and x = 3's 0.008 are outside. The 2^18
   sample begins with the 2^14 sample (the seed does not depend on N), so the second count is a larger sample and not
   an independent one. Both tables meet the bar as registered. Distance under the bar is not a registered criterion
   and is not offered here as an order of the thirteen; each table's worst start is in the ρ2 table above.
5. **Three of the thirteen repeat another loop's first three rotations, and their worst-start figures are not their
   own.** No loop 1 can bring a table's worst start under the level of the 343 starts without loop 1 (0.1488 and
   0.1458), which is set by the other seven loops. For x = 5, 11 and 13 no start that plays loop 1 prints above that
   level, so their worst-start figures in the ρ2 table are the other seven loops' and not a measure of their loop 1.
   These three are the ρ2 that another loop of v06d already has (5 in loop 4; 11 in loops 0 and 3; 13 in loops 2, 5, 6
   and 7; ρ1 = 8 and ρ3 = 16 in every loop). In round 3 such a loop 1 differs from that loop only in ρ4, which cannot
   change the figure (registration, item 1), and in the round constant, which enters one word and reaches one column
   of four (output words 2, 6, 10 and 14). So most of its 49 round-3-only starts (a,b,1) print the figure of the same
   (a, b) with that other loop in round 3, a start among the 343: 45 of 49 for x = 11 at both sample counts, 39 and 46 for x = 5, 44 and 46 for x = 13. The starts that play
   loop 1 in round 1 or 2 have no such tie and are measurements.
6. **The starts of the named repair that no record covered** (registration, item 5). The 32 starts with no near
   relative, (1,2,c), (1,7,c), (2,1,c) and (7,1,c), turned out the lowest group: largest 0.1182 at N = 2^14 and 0.0984
   at 2^18. The 24 expected low reach 0.1488 and 0.1385, at (5,7,1), and were less new than the registration's item 5
   said, for the reason in item 5 above: all 24 print the figure of (a,b,0) or (a,b,3) at N = 2^14 and 22 of them at
   2^18; (5,7,1) prints (5,7,0)'s at both. (The registration's "24 analogous starts" of v06d are 48, two for each of
   the 24; their largest is the same 0.1488.) The 113 that are v06c's own schedules reach 0.1379 and 0.1273.
7. **Trail shapes.** On the same 169 starts v06d and the named repair prove the same weights; the per-round split of
   the returned minimum trail differs in 30 linear cases and 10 differential ones (the files record the split, not
   the trail). v06d has 30 linear cases with the split 5, 0, 1, all with loop 1 in round 1; with the named repair all
   169 are 2, 0, 4. v06d's two differential cases with 9, 1, 2 are (4,0,1) and (4,3,1); the named repair's eight are
   the starts (4,1,c). On the 91 starts the named repair shares with v06c, weight and split equal v06c's record, as
   they must. The last rotation of round 3 comes after the last addition and so cannot change a trail weight (the
   argument of the registration's item 1). With it left out of the comparison, 137 of the 169 have an older record,
   v06c's or v06d's, each with the same weight and split, and only the 32 starts of item 6 were new in every sense. As
   in E-028 these are the per-round weights of the one minimum trail the solver returned, not a difference in weight.
8. **What exists at 6 rounds for the thirteen: almost nothing.** None of the thirteen has a 6-round figure in the
   repository. The local log of the v06d search (not in the repository; registration, item 6) holds one partial
   record: x = 27 was tried after step 4, the step that became v06d, and dropped after 2 of 16 screen decks (166.4 and
   148.6). Its screen figure, the worst of the 16 decks, is therefore 148.6 or lower: under v06d's 150.5, which is why
   the search dropped it, and not placed against v06c's 142.7 on the same screen. The search's own tables with
   ρ2 = 26 and 25 in loop 1 had v06c's other loops and are not tables of this run. There is no figure of any kind for
   x = 11. A lead, not a result.

## What this means for v0.6 and the paper

- **E-028's record stands and v06d is not edited** (D-070, D-076). The shipped v0.6 table still misses the 3-round bias
  bar on 6 of 512 starts. E-029 changes no table, no test vector and no file format.
- **Option c exists.** The registration's question set a narrow repair of loop 1 (option c) against a v0.7 search from
  both criteria (option b); had no ρ2 met the bias bar, its reading was that D-078 then points to option b. A repair
  does fix the miss by the registered criterion: one rotation of one loop, back to the value it had before the v06d
  search.
- **What follows is not decided** (D-079, "decided after the result"). The options as registered: (i) the repaired
  table becomes the v0.7 candidate; (ii) option b is run anyway, with the repair as one starting point of a search
  that scores both criteria; (iii) v06d stays and the record says that a repair exists. The registration lists what
  (i) involves: a new version, frozen under a new name, with new test vectors, specification and report changes, and
  files that older tools refuse; that v06d's held-out record (E-025) does not carry over (its keys are spent and the
  tuning decks are not held-out, so a held-out test needs fresh keys); that its 6-round PNB record is unknown (next
  bullet); and the backward criterion and 4-round trail bounds, which were not run on v06d and would be owed by a
  v0.7 candidate as well.
- **Nothing here is about 6 rounds.** The v06d search was a search on estimated 6-round PNB cost, and its first two
  accepted steps were on this rotation (loop 1's ρ2, 11 → 26 → 25): 3.6 of the 7.8 bits its screen figure had gained
  by step 4, the table that became v06d (registration, item 6). Those two steps were measured on tables that still
  had v06c's loops 2 and 7, so 3.6 is not a figure for the named repair. The rotation whose value the bias bar
  objects to is the one the 6-round search moved first, and the named repair was never scored at 6 rounds, by the
  search or since. A pass at 3 rounds says nothing about 6.
- **For the documents.** The record is added beside E-028's text, which is not changed. Specification: section 4.3
  and the 0.6 row of the version history (section 13). Evaluation report: the paragraph "Which rotation table" and the
  bias row in section 1; the bullet "Rotation table" in section 2; a new paragraph at the end of section 7; eight rows
  in the prediction ledger of section 9; the bullet on the acceptance rule in section 10.
  `tools/analysis/compare_report.py`: the same bias row and one sentence in its section 7 text. Both documents are
  dated 2026-12-22 and both PDFs are rebuilt. One older sentence of specification section 4.3, not part of E-028's
  record, is corrected in the same change: the v06d search did not work "within the v0.5 rules"; it changed one
  rotation at a time over the ranges `kci_rotsearch` draws its candidates from (ρ1, ρ3 ∈ {8, 16, 24}; ρ2, ρ4 from 1 to
  31), with none of the rules it then applies to them and no 3-round bar (`tools/analysis/v06d_search.py`), which is
  how loop 1 came to ρ2 = ρ4 = 25. In the section 10 bullet of the evaluation, "those decks" became "the seven
  held-out decks", because the inserted sentence now stands between the words and what they refer to. The limitation "no table in this work is known to meet the 3-round rule and the 6-round rule at once"
  still holds: the named repair meets the 3-round rule and has no 6-round record.
- **For the paper.** Contribution 2 (the 3-round bars) still cannot be stated for the shipped table beyond E-028's
  wording. What E-029 adds is that one rotation of one loop removes the miss: with the other seven loops unchanged,
  13 of the 27 other allowed values of loop 1's ρ2 meet the bias bar and 14 do not, and the one run through the trail
  bars, ρ2 = 11, meets those too.

## Not done

- No trail bars on the twelve other ρ2 that meet the bias bar, or on (8, 11, 16, 11). The thirteen are not ranked.
- E-029 measured nothing at 6 rounds for any variant: no PNB screen, no held-out keys. Nothing is spent. (The one
  older partial figure is in post hoc item 8.)
- No backward criterion (`verify3`), and no 4-round or nonce-only trail bounds, for v06d or for any variant.
- No change to loops other than loop 1, or to ρ1 or ρ3; no equal pair other than (8, 11, 16, 11); no table that changes
  both ρ2 and ρ4 other than that one.
- No per-start record of v06c (tool check 5 stays a comparison with a summary line).
