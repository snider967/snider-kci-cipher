# E-027 results: the weakness travels more with the forward half, not the backward one

Pre-registration: `E-027-preregistration.md` (commit 39dd579, pushed 2026-12-19T03:22Z, before any replay ran). Scorer:
`tools/analysis/e027_score.py`; its unedited output is `e027-score.txt`. Raw blocks: `e027-chacha-s1..s5.txt`,
`e027-d5060.txt`, `e027-d5017.txt`, `e027-d5014.txt`, `e027-d7033.txt`, `e027-d7054.txt`, `e027-d7031.txt`, `e027-d7002.txt`.

## Run

`sh tools/analysis/run_e027.sh` at commit 39dd579, WSL x86-64, 8 threads, gcc 15.2.0. Started 2026-12-19T03:22Z, finished
10:03Z: 6 h 41 min for 119 replays and 5 ChaCha20 runs, 3.4 min per replay. All twelve blocks complete and `# done`;
the scorer accepted every block (right table, seed 6, every `picks` line equal to its instance; the instance list byte for
byte the generator's).

ChaCha20 reference, seeds 1–5 with the changed tool: 141.1, 141.1, 141.2, 141.2, 141.1; **median 141.1**, as in E-023 and
E-025.

## Verdicts (as registered)

| ID | Prediction | Result | Verdict |
|---|---|---|---|
| E27-1 | The weakness travels more with the backward half (θ > 0.5, p < 0.05). | θ = 0.3895, p = 0.0485 (50,000 within-deck relabellings) | **FAIL**, and the test is significant in the other direction |
| E27-2 | Neither half carries it alone (each arm: fewer than 28 of 56 replays below the reference + 1 bit). | keep-backward 21 of 56, keep-forward 21 of 56 | **PASS** |
| E27-3 | Keep-backward has more replays near the bar than keep-forward. | 21 against 21 | **FAIL** (tie) |
| E27-4 | The weak decks reproduce (at least 6 of 7 controls within 1 bit of the recorded cost). | 7 of 7, all within 0.2 bits; four identical | **PASS** |

θ is the share of same-deck pairs in which the keep-backward replay is cheaper than the keep-forward one. 0.39 means
that in 61 % of the 448 pairs the replay that **kept the deck's forward half** (rounds 1–3) and drew rounds 4–6 at random
was the cheaper one. Under the reading fixed at registration, "θ significantly below 0.5: the cause is to be looked for in
rounds 1–3." The result sits just under the 0.05 line (a stratified normal approximation gives 0.049, same conclusion), so
it is evidence, not a verdict.

## Secondary results (registered, no family-wide error rate claimed)

| | Keep backward (random rounds 1–3) | Keep forward (random rounds 4–6) |
|---|---|---|
| replays | 56 | 56 |
| below the reference + 1 bit | 21 | 21 |
| below the reference | 14 | 13 |
| median cost | 152.1 | 145.2 |
| cheapest | 139.6 | 138.7 |
| decks in which this arm has the lower median | 1 of 7 (7033) | 6 of 7 |

Per table, beside the single-search cost of a dealt deck (search 1 of the held-out evaluation): v06c keep-backward median
152.2, keep-forward 145.7, held-out median 150.1; v06d keep-backward 152.1, keep-forward 144.4, held-out median 164.1.

Controls: 5060 140.5 (recorded 140.5), 5017 140.6 (140.6), 5014 141.0 (141.0), 7033 140.3 (140.3), 7054 140.5 (140.4),
7031 140.5 (140.6), 7002 140.9 (140.7). A fresh search of a weak deck lands on the same cost to within 0.2 bits.

## Post hoc readings (not registered; leads, not results)

1. **The two arms have different shapes.** Keep-backward costs are bimodal: 21 replays at or below 142 and 25 above
   160, with only 10 in between. Keep-forward costs are unimodal and low: 21 at or below 142, 23 between 142 and 150,
   and only 4 above 160. Drawing rounds 1–3 at random either leaves the deck at the bar or makes it strong; drawing
   rounds 4–6 at random mostly leaves it a few bits above the bar. The forward three rounds look like the part that
   decides whether a cheap attack exists; the backward three decide how cheap.
2. **Either half alone makes a deck far likelier to be weak than a dealt deck is.** 27 of the 112 replays (24 %) cost
   less than ChaCha20 and 42 (38 %) less than the reference + 1 bit; among the 128 dealt held-out decks under one
   search (E-023 search 1, E-025 search 2) the shares were 7 (5 %) and 16 (13 %). So both halves of a weak deck carry
   weakness, which is what E27-2's pass means in practice: no rule on one half would remove it.
3. **Four constructed decks cost less than any dealt deck seen so far.** 7002's forward half with `312` behind it:
   138.7; 7033's backward half with `011` in front: 139.6; 5060's backward half with `754`: 140.0; 7054's backward half
   with `115`: 140.0. The lowest dealt-deck cost on record is 140.3. These decks were built from decks chosen for being
   weak and a key deals a given six picks with probability 8^−6 = 2^−18; as registered, no count here estimates a
   table's weak share. They do show that the 6-round margin to ChaCha20 for the *worst* deck of either table is at least
   2.4 bits under one search, not 0.8. The attacker does not choose the deck, so this is a statement about the design
   space, not about the shipped cipher's held-out record.
4. **Loop 3 again.** Among the keep-forward replays near the bar, the random backward half contains loop 3
   ({8,11,16,14}, the loop E-026's T1 pointed at, the same in both tables) 14 times in 63 picks (22 %); among the far
   ones, 9 in 105 (9 %). Loop 7 shows the reverse (7 of 63 against 20 of 105). In the keep-backward arm the random
   forward halves show no such pattern. A test of these two loops in rounds 4–6 would need its own registration.
5. **E-026's post hoc reading is not confirmed as a property of the backward picks.** E-026 noted that the weak decks
   gain on ChaCha20 in rounds 4–6 through bias. E-027 says that keeping those backward picks and redrawing the forward
   ones does not keep the deck weak more often than the reverse, and makes it strong more often. The gain in rounds
   4–6 seems to depend on the forward differential the first three rounds offer, not on the backward picks alone.

## What this means for the paper and for v0.6

- The weak tail is not a property of one half of the deck. E27-2 passed: neither half alone keeps a deck weak in more
  than 38 % of replays, so no dealing rule restricted to rounds 1–3 or to rounds 4–6 would remove it. v06d ships as
  adopted (D-076) and the paper states the measured held-out margin (D-072); nothing here changes that.
- If anything is to be looked for, it is in the forward three rounds (θ = 0.39, p = 0.049), the opposite of the
  pre-registered guess. The reading at registration stands: "the cause is to be looked for in rounds 1–3".
- The evaluation report should carry three facts from this experiment: the direction of θ, the 38 % near-bar share of
  half-swapped weak decks against 13 % for dealt decks, and the constructed lows of 138.7–140.0 under one search, with
  the 2^−18 caveat.

## Not done

- No second search per replay (registered as not in this experiment); every cost here is one search, an upper bound.
- No test of the loop-3 / loop-7 pattern in post hoc item 4, no fresh held-out keys, no bit puncturing (E-024).
- Keys 5000–5063 and 7000–7063 and the 119 pick sextuples of this list are now spent for any rule or table derived from
  this look.
