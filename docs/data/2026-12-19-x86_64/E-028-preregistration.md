# E-028 pre-registration: the 3-round bars on the adopted v0.6 table (v06d)

**Status: registered.** Drafted 2026-12-19 by Claude; accepted by the owner as written the same day (D-077): A′ kept, no arm C,
all six predictions kept, a miss is recorded and the table left as it is. Registered by the commit that adds this file,
the run script (`tools/analysis/run_e028.sh`) and the `verify-v06d` mode of `kci_rotsearch`, pushed before either arm is
run. Not to be edited after the run: corrections go in a dated amendment at the end.

## Question

The v0.5 rotation table was accepted by two 3-round bars, both checked over every one of the 8³ = 512 deck starts
(specification section 4.3, `docs/data/2026-12-05-design/`):

- **Bias bar.** The 3-round single-bit differential bias of every start is no larger than ChaCha20's, measured with the
  same samples and seeds (`kci_rotsearch verify 14`: ChaCha20 0.2072, worst v0.5 start 0.2009).
- **Trail bar.** The SAT-proven minimum trail weight of every start is 12 (differential) and 6 (linear), ChaCha20's values
  (`kci_trails.py`, all 512 starts).

v06d was chosen on the estimated cost of the 6-round PNB attack (D-067 to D-070) and adopted as the v0.6 table on its
held-out record (D-076). It was never run through these two bars. The specification (section 12, items marked †) and the
evaluation report (section 1 note, section 7) now say so. **Does v06d meet the 3-round bias bar and the 3-round trail
bar on all 512 deck starts?**

## Design

Two arms, no sampling of keys: both bars are exhaustive over the 512 starts, and the 3-round bias of a deck is fixed
by its first three picks, so 512 starts cover every deck.

| Arm | What | Command | Time (8 threads, this machine) |
|---|---|---|---|
| A, primary | 3-round bias of all 512 starts of v06d, N = 2^14 per (input bit, start), against ChaCha20 at the same N and seed | `kci_rotsearch verify-v06d 14` | about 1.5 min |
| A′ | the same at N = 2^18 for v06d, v0.5 and ChaCha20 | `kci_rotsearch verify-v06d 18`, `verify 18` | about 25 min each |
| B, primary | SAT minimum differential trail weight at 3 rounds, all 512 starts | `kci_trails.py table 3 <512 starts> --kind diff --max 12 --jobs 8` | about 3 h (v06c took 2 h 05 min on 12 threads) |
| B′ | the same for linear trails | `… --kind lin --max 6 --jobs 8` | about 15 min |

- Arm A is the test the v0.5 table passed, with the same tool, seed (`SEED3`), sample count and bar definition
  (bar = 1.00 × ChaCha20's 3-round max |ε| over the 128 attacker-controlled input bits and 512 output bits). The
  estimate's standard error at N = 2^14 is about 0.008; v0.5's worst start sat 0.006 under the bar. Arm A′ repeats the
  run with sixteen times the samples (standard error about 0.002) so that a start within noise of the bar can be
  told from one that is over it. A′ does not change what "met" means for the bar (section "Predictions"); it is
  reported beside A.
- Arm A also prints, as `verify` does, the worst start at 4 rounds (N = 2^20) and the eight constant decks at 4 rounds,
  with ChaCha20's 4-round value beside them: the "rounds to randomness" item of specification section 12.
- Arm B is the v0.5 and v06c trail run: `--search up` proves weights W = 0, 1, … unreachable until one is found, so a
  printed 12 is a proven minimum, and `--max 12` (`--max 6` for linear) stops a case once 12 is proven unreachable: the tool
  then prints a lower bound (`13..`) instead of a weight, and that case is *above* the bar. A trail found below 12 (or 6) is printed with its per-round weights
  and is a case *below* the bar. Every case is appended to its file as it finishes, as in the v06c run; the file is
  complete when its last line is `done <time>`.
- Order: A, then B′, then B, then A′ last, so that an interrupted run still leaves both primary bars. Each output file
  starts with the command, the commit, the machine and the time, like the E-027 blocks. The script refuses to start with
  uncommitted changes under `tools/` or `tests/`, rebuilds `build/kci_rotsearch` from the checked source, and first runs
  `tests/analysis` `IsFrozen` (the binary's `kci_loop_rot` and `kci_trails.py`'s table equal `docs/data/v06d-frozen.txt`,
  sha256 `8c66e884…d9600` of the file, `e6e06e40…f7ea8e` of the table line).

Outputs in this folder: `e028-a-verify14.txt`, `e028-a2-verify18-v06d.txt`, `e028-a2-verify18-v05.txt`,
`e028-b-trails-3r-v06d-all512-diff.txt`, `e028-b2-trails-3r-v06d-all512-lin.txt`.

## Tooling (to be committed with this file, before the run)

- `tools/analysis/kci_rotsearch.c`: a mode `verify-v06d` that runs the `verify` checks on the library's table
  (`kci_loop_rot`, which `deal_table_check` and the `IsFrozen` test tie to the frozen v06d record) instead of the
  built-in `V05`, and prints one line per start, `start (a,b,c) 3-round max|eps| = …`, before the summary, so the
  registered output carries all 512 values and not only the histogram. `verify` (v0.5) and `verify-v04` are unchanged;
  `verify` is rerun at N = 2^14 under the same binary as a tool check (expected: worst start (5,0,5) = 0.2009, as in
  `rotsearch-verify-d035.txt` and as reproduced on 2026-12-19).
- `tools/analysis/run_e028.sh`: the run order above; the 512 starts are generated as `a,b,c` for a, b, c in 0..7 in
  lexicographic order (bare picks name the current table in `kci_trails.py`).
- No change to `kci_trails.py`, `kci_compare.c` or the library.

## Seen before registration

- v06c, the first v0.6 candidate, passed both bars by construction: `retune3` accepted each loop only if every start
  passed the bias bar (worst start (1,2,4) = 0.1666, `docs/data/2026-12-10-design/retune3.txt`), and its all-512 SAT
  runs gave 12 and 6 for every start (`trails-3r-v06c-all512-{diff,lin}.txt`).
- v06d differs from v06c in loops 1, 2 and 7 only (loop 1: (8,11,16,25) → (8,25,16,25); loop 2: (8,13,16,25) →
  (8,13,16,10); loop 7: (8,13,16,12) → (8,13,16,31)). The 5³ = 125 starts made only of loops 0, 3, 4, 5, 6 are the same
  schedules under both tables, so their results are already known: all pass. The 387 starts containing loop 1, 2 or 7
  have not been measured under either bar.
- Loop 1 of v06d has ρ2 = ρ4 = 25. The v0.5 rule "ρ2 and ρ4 differ" (`valid()` in `kci_rotsearch.c`) rejects it; the
  v06d search did not apply that rule (specification section 4.3). Nothing is known about what an equal pair does to
  the 3-round bars; the 2026-12-05 design notes record only that ρ1 = 8 in the middle round matters for the trail weight.
- The constant-deck trail weights of each v06d loop at 1 and 2 rounds are sampled by `kci_trails.py selftest`
  (`make analysis-test`, run many times since PR #50); they are not the 3-round bars.
- Nothing has been run on v06d with `kci_rotsearch` in any mode, or with `kci_trails.py` at 3 rounds. The v0.5
  `verify 14` was rerun on 2026-12-19 to time this draft (1 min 21 s; 0.2009 reproduced).

## Analysis (fixed at registration)

- **Bias bar (A).** Met when `starts above the bar: 0 of 512` at N = 2^14, the v0.5 criterion exactly. Reported with it:
  the worst start and its value, the histogram, the worst start containing each loop, and the same three for v0.5 from
  the rerun `verify 14`. From A′: the number of starts above ChaCha20's value at N = 2^18, and for every start that is
  above in A or A′, both estimates.
- **Trail bar (B, B′).** Met when all 512 cases print 12 (differential) and all 512 print 6 (linear). Reported: the
  weight histogram and the list of any case not at 12 or 6 with its per-round weights.
- A case that times out or crashes is rerun once by hand with the same command; if it fails again it is reported as
  unmeasured, and a bar with an unmeasured case is not met.
- No statistics beyond counts: the bars are exhaustive, and the SAT results are proofs within the model
  (independent additions, no feed-forward), as for v0.5.

## Predictions (drafted by Claude; for the owner to accept, change or strike)

| ID | Prediction | Scored as |
|---|---|---|
| E28-1 | v06d meets the bias bar. | 0 of 512 starts above 0.2072 at N = 2^14 |
| E28-2 | v06d's worst start is further under the bar than v0.5's. | worst v06d start < 0.2009 at N = 2^14 |
| E28-3 | v06d meets the differential trail bar. | all 512 starts prove weight 12 |
| E28-4 | v06d meets the linear trail bar. | all 512 starts prove weight 6 |
| E28-5 | The equal pair in loop 1 does not cost a trail weight. | every start containing loop 1 proves 12 and 6 |
| E28-6 | At 4 rounds the worst start is as random as ChaCha20. | worst-start 4-round max |ε| under the 6/√N threshold at N = 2^20, as for v0.5 |

Reasoning behind E28-1 and E28-3/4: all eight loops keep ρ1 = 8 and ρ3 = 16, which is what the 2026-12-05 notes found
to set the 3-round trail weight, and v06c, which shares five loops with v06d, had every start well under the bias bar. E28-2 is a guess from v06c's 0.1666: a table found by a PNB-cost search three
loops away from v06c has no reason to land near the bar. E28-5 is the one place the draft expects a surprise if there
is one.

## What a result means

- All of E28-1, E28-3 and E28-4 met: the † marks on "Trail bounds (SAT)" and the 3-round part of "Rounds to randomness"
  in specification section 12 come off, with E-028 cited; the evaluation's section 7 and summary table say v06d was
  run through the bars; the white paper's contribution 2 can be stated for v0.6 with the citation.
- E28-1 missed: the v0.6 table does not meet the bar its predecessor was chosen by. v06d is **not** edited (D-070,
  D-076): the record says so, in the same places, and the owner decides whether the table's provenance paragraph
  (section 4.3) and the paper's contribution 2 are reworded or whether a v0.7 table search starts from both criteria.
  A′ says whether the excess is beyond estimation noise; a start over the bar in A but not in A′ is reported as "within
  noise of the bar", still a miss of the registered criterion.
- E28-3 or E28-4 missed: a 3-round trail lighter than ChaCha20's exists for some deck start under v06d, a stronger
  statement than a sampled bias, and the start and trail are published. Same consequence as above.
- Either bar met for v06d does not change the held-out PNB record (E-025): the bars are 3-round, forward, single-trail
  measures; the weak decks of E-025 were weak at 6 rounds through their backward half's neutrality.

## Not in this experiment

- The backward criterion of `retune3` (every backward triple's 6-round `diff` no weaker than ChaCha20's, both parities;
  `kci_rotsearch verify3`). It was a selection rule for v06c, not a v0.5 bar, and is not claimed in the specification.
  It could be added as an arm C (`verify3`-style, on v06d, about 10 min) if the owner wants v06d checked against
  everything v06c was.
- 4-round and nonce-only 2-round trail lower bounds (time-limited runs in the v0.5 data). The specification's "level with
  ChaCha" sentence about them stays marked † unless the owner adds them; a 4-round differential run on v0.5 did not
  finish in its time limit.
- Multi-bit masks, PNB attacks, held-out keys: not touched. No key is spent by this experiment.

## Choices put to the owner at acceptance (all taken as written, D-077)

1. Keep A′ (the N = 2^18 confirmation, about 50 min for both tables) or run A alone.
2. Add arm C (backward criterion on v06d) or leave it out.
3. Keep, change or strike E28-2, E28-5 and E28-6; E28-1, E28-3 and E28-4 are the bars themselves.
4. Whether a miss on E28-1 opens a v0.7 search or is recorded and left; this draft assumes recorded and left.
