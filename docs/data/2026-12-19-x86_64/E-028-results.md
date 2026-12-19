# E-028 results: the v0.6 table passes the trail bars and fails the bias bar, through loop 1

Pre-registration: `E-028-preregistration.md` (commit e9f97d4, pushed 2026-12-19T18:07Z, before any arm ran; accepted by the
owner as drafted, D-077). Script: `tools/analysis/run_e028.sh`. Raw output: `e028-a-verify14.txt` (arm A and the v0.5 tool
check), `e028-b2-trails-3r-v06d-all512-lin.txt` (B′), `e028-b-trails-3r-v06d-all512-diff.txt` (B), `e028-a2-verify18-v06d.txt`
and `e028-a2-verify18-v05.txt` (A′). Every file ends with its `# done` line; nothing was rerun.

## Run

`sh tools/analysis/run_e028.sh` at commit e9f97d4, WSL x86-64, 8 threads, gcc 15.2.0. Started 2026-12-19T18:07Z, finished
21:36Z: 3 h 29 min in the registered order.

| Arm | Command | Time | Registered estimate |
|---|---|---|---|
| A | `kci_rotsearch verify-v06d 14`, then `verify 14` (v0.5, tool check) | 2 min | 1.5 min |
| B′ | `kci_trails.py table 3 <512 starts> --kind lin --max 6 --jobs 8` | 15 min | 15 min |
| B | the same, `--kind diff --max 12` | 2 h 30 min (19.8 solver-hours; 98–204 s per case, mean 139 s) | 3 h |
| A′ | `verify-v06d 18`, then `verify 18` (v0.5) | 21 min each | 25 min each |

Before the run the script rebuilt the binary from the committed source and ran the seven `IsFrozen` tests (pass), so the
table under `kci_loop_rot` and in `kci_trails.py` is the frozen v06d. The tool check reproduced the 2026-12-05 v0.5 record
with the changed binary: 0 of 512 starts above the bar, worst start (5,0,5) = 0.2009, 4-round max|ε| 0.0040 against
ChaCha20's 0.0041. No SAT case timed out, crashed or stopped at `--max`: every one of the 1024 cases printed a proven weight.

## Verdicts (as registered)

| ID | Prediction | Result | Verdict |
|---|---|---|---|
| E28-1 | v06d meets the bias bar: 0 of 512 starts above 0.2072 at N = 2^14 | **6 of 512 above**; worst start (1,1,1) = 0.3414 | **FAIL** |
| E28-2 | v06d's worst start is further under the bar than v0.5's (< 0.2009) | 0.3414 against 0.2009 | **FAIL** |
| E28-3 | v06d meets the differential trail bar: all 512 starts prove weight 12 | 512 of 512 prove 12 | **PASS** |
| E28-4 | v06d meets the linear trail bar: all 512 starts prove weight 6 | 512 of 512 prove 6 | **PASS** |
| E28-5 | the equal pair in loop 1 costs no trail weight: every start containing loop 1 proves 12 and 6 | all 169 such starts prove 12 and 6 | **PASS** |
| E28-6 | the worst start is as random as ChaCha20 at 4 rounds (max|ε| under 6/√N at N = 2^20) | (1,1,1): 0.0042, threshold 0.0059, ChaCha20 0.0041 | **PASS** |

Two of the three bars are met, and the one that is not is missed by a wide margin. The six starts above the bar, with both
estimates (A at N = 2^14, bar 0.2072; A′ at N = 2^18, where ChaCha20's own 3-round figure, and so the bar, is 0.1973):

| Start (round 1, 2, 3) | Loops | N = 2^14 | N = 2^18 | Over the bar at 2^18 by |
|---|---|---|---|---|
| (1,1,1) | 1,1,1 | 0.3414 | 0.3431 | 0.146 |
| (5,1,1) | 5,1,1 | 0.2657 | 0.2567 | 0.059 |
| (7,1,1) | 7,1,1 | 0.2391 | 0.2181 | 0.021 |
| (2,5,1) | 2,5,1 | 0.2152 | 0.2150 | 0.018 |
| (6,1,1) | 6,1,1 | 0.2247 | 0.2144 | 0.017 |
| (1,1,4) | 1,1,4 | 0.2166 | 0.2088 | 0.012 |

The same six are above at both sample sizes and no other start is: the excess is not estimation noise (the sampling error
of one estimate at N = 2^18 is about 0.002). The v0.5 table at N = 2^18: 0 of 512 above, worst start (5,0,5) = 0.1905,
0.007 under the bar.

## Secondary results (registered)

**Bias, v06d.** Histogram of the 512 starts' 3-round max|ε| at N = 2^14: 402 in [0, 0.1), 104 in [0.1, 0.2), 5 in
[0.2, 0.3), 1 in [0.3, 0.4); at N = 2^18: 422, 84, 5, 1. Worst start containing each loop (N = 2^14 / N = 2^18): loop 0:
0.198 / 0.180; loop 1: 0.341 / 0.343; loop 2: 0.215 / 0.215; loop 3: 0.153 / 0.148; loop 4: 0.217 / 0.209; loop 5: 0.266 /
0.257; loop 6: 0.225 / 0.214; loop 7: 0.239 / 0.218. Every loop's worst start other than loop 3's contains loop 1 or is
(2,5,1).

**Bias, v0.5 (same binary).** N = 2^14: 441 / 70 / 1 / 0, worst (5,0,5) = 0.2009, as recorded on 2026-12-05. N = 2^18: 457 /
55 / 0 / 0, worst (5,0,5) = 0.1905; worst start containing each loop: 0.190, 0.166, 0.178, 0.166, 0.143, 0.190, 0.178, 0.178.

**4 rounds.** v06d's worst start (1,1,1) at N = 2^24: max|ε| 0.0010, threshold 0.0015, ChaCha20 0.0011. The eight constant
decks (one loop played 20 times) at N = 2^18: 0.0081–0.0089 against a threshold of 0.0117 and ChaCha20's 0.0096. The
same for v0.5: (5,0,5) 0.0010; constant decks 0.0078–0.0092. The bias that fails the 3-round bar is gone at 4 rounds for
every start measured, as it is for ChaCha20.

**Trails.** Differential: 512 of 512 at weight 12, 505 with the per-round split 6, 0, 6 and 7 with 9, 1, 2. Linear: 512 of
512 at weight 6, 482 split 2, 0, 4 and 30 split 5, 0, 1. No case above the bar, so the "list of cases not at 12 or 6" is
empty. (v06c's all-512 record, for comparison: 499 and 13 differential splits, 512 of one linear split.)

## Post hoc readings (not registered; leads, not results)

1. **Where loop 1 sits decides the bias.** Grouping the 512 starts by which rounds play loop 1 (N = 2^18): none of the three
   rounds, 343 starts, worst (7,2,7) = 0.1458; round 1 only, 49 starts, worst 0.0833; round 2 only, 49, worst 0.1583;
   round 3 only, 49, worst (2,5,1) = 0.2150; rounds 1 and 2, 7, worst (1,1,4) = 0.2088; rounds 1 and 3, 7, worst 0.1697;
   rounds 2 and 3, 7, worst (5,1,1) = 0.2567; all three, (1,1,1) = 0.3431. Loop 1 is harmless in round 1 alone, raises the
   figure in round 2, and breaks the bar when played in round 3, more so with round 2 as well. Without loop 1 the table's
   worst start is under v0.5's worst. The 18 highest starts all contain loop 1.
2. **The two bars disagree about loop 1, and the disagreement is the finding.** The SAT bound, which is a single-trail
   bound under independent additions, sees nothing wrong with loop 1 (E28-5 passed). The sampled bias is an aggregate: it
   measures the differential, every trail between the same input and output bits together, under the real dependence
   between additions. So whatever loop 1 does, it does by clustering trails or by breaking the independence assumption,
   not by admitting a lighter trail. Section 7 of the evaluation report already says the trail bound does not cover
   clustering; this is a concrete case inside the design itself. For table selection it means the trail bar alone would
   have accepted v06d and the bias bar alone would have rejected it: the v0.5 search was right to require both.
3. **It is the change to ρ2, not ρ4 = 25 as such, but the equal pair is not separated from ρ2 = 25.** v06c's loop 1 was
   (8, 11, 16, 25) and its loop 2 (8, 13, 16, 25); both passed the bias bar in `retune3`. v06d's loop 1 differs from v06c's
   only in ρ2, 11 → 25, which makes the pair equal. Whether ρ2 = 25 with a different ρ4 would also fail was not run, so
   the v0.5 rule "ρ2 ≠ ρ4", which the v06d search dropped, is consistent with this result but not isolated as its cause.
4. **The third pick's ρ4 does not reach the worst bit.** Starts that differ only in the round-3 loop among loops 2, 5, 6
   and 7 (which share ρ1, ρ2, ρ3 = 8, 13, 16) print the same figure to four digits: (1,1,2), (1,1,5), (1,1,6), (1,1,7) all
   0.1869; (5,1,2), (5,1,5), (5,1,6), (5,1,7) all 0.1583. In an activation only b depends on ρ4, so the worst output bit
   of these starts lies in an a, c or d word. A property of the measure, noted so that nobody reads those ties as a result.
5. **Trail shapes follow the round-1 loop.** All 30 linear cases with the 5, 0, 1 split play loop 1 in round 1, and all 7
   differential cases with the 9, 1, 2 split play loop 4 in round 1. These are the per-round weights of the one minimum
   trail the solver returned, not a difference in weight.

## What this means for v0.6 and the paper

- **v06d does not meet the bar its predecessor was chosen by.** The v0.5 table was accepted only when all 512 starts were
  under ChaCha20's 3-round single-bit bias and at trail weights 12 and 6. v06d, chosen on 6-round PNB cost without that
  check, meets the trail half and fails the bias half on 6 of 512 starts, worst 0.34 against ChaCha20's 0.21. As
  registered, **v06d is not edited** (D-070, D-076). The record goes into the specification (sections 4.3 and 12) and the
  evaluation report (sections 1, 7 and 10), and the owner decides whether the provenance paragraph and the paper's
  contribution 2 are reworded, and whether a v0.7 search starts from both criteria (D-078, open).
- **The trail claim can now be stated for v0.6.** Specification section 12 "Trail bounds (SAT)" loses its † for the 3-round
  bars, citing E-028; the 4-round and nonce-only bounds stay v0.5 results. Section 7 of the evaluation report says the same.
- **The 3-round rows of the evaluation's summary table were measured on v0.5 and would not all hold on v06d.** The row
  "Best 3-round distinguisher, attacker picks the best pair for one schedule: 0.131 (worst of 32 decks) against 0.198" is
  a v0.5 figure (section 1's note already says so). Under v06d a key whose deck starts (1,1,1) has a 3-round single-bit
  bias of 0.34, above ChaCha20's, and 6 starts in 512 (1.2 % of keys) are above. That row, and the deck-recovery result
  in section 5.1 that rests on 3-round bias, were not re-measured here and are flagged, not rewritten.
- **The weakness is a 3-round, forward, selection-bar matter.** It is gone at 4 rounds for the worst start (E28-6, at
  N = 2^20 and 2^24), and E-028 does not change the 6-round held-out record (E-025): the weak decks there were weak through
  their backward half's neutrality, and none of the four v06d weak decks even contains loop 1 in its first three picks
  (7002 starts 3,3,3; 7031 0,3,0; 7033 0,3,3; 7054 6,2,2, from the E-026 `picks` output), so the two weaknesses are
  disjoint in the decks seen so far.
- **For the paper:** contribution 2 (the 3-round bars) can be stated for v0.6 only as "trail weights level with ChaCha20
  for every start; single-bit bias above ChaCha20's for 6 of 512 starts, all through loop 1", or v0.6's table is presented
  as chosen on the 6-round criterion with the 3-round bars reported as measured, not as a selection rule.

## Not done

- No arm C (the backward criterion, `verify3`): v06d's standing under that bar is still unmeasured.
- No 4-round or nonce-only 2-round trail bounds on v06d; those stay v0.5 results (†).
- No run separating ρ2 = 25 from the equal pair (post hoc item 3), and no re-measurement of the evaluation's 3-round
  rows or the deck-recovery result on v06d.
- Nothing is spent: the bars are exhaustive over the 512 starts and use no keys.
