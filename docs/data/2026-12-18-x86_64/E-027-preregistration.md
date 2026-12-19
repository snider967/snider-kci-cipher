# E-027 pre-registration: replaying the weak decks with one half swapped

**Status: registered.** Registered by the commit that adds this file, the instance list (`e027-instances.txt`), the run
script (`tools/analysis/run_e027.sh`) and the scorer (`tools/analysis/e027_score.py`, with its tests), pushed before any
replay of either arm is run. Accepted by the owner as written (D-075), from the draft of the same day.

## Question

E-026 found no pick shared by the seven decks below ChaCha20. Its breakdown, post hoc, pointed at the inverted rounds:
each weak deck has a forward bias below ChaCha20's and a larger final bias at the same 140 neutral bits. Does a weak
deck's weakness travel with its backward half (rounds 4–6), with its forward half (rounds 1–3), or does it need both?

## Design

For each of the 7 weak decks, under its own table (5060, 5017, 5014 under v06c; 7033, 7054, 7031, 7002 under v06d):

| Arm | Picks of rounds 1–3 | Picks of rounds 4–6 | Replays per deck |
|---|---|---|---|
| Keep backward | random | the deck's own | 8 |
| Keep forward | the deck's own | random | 8 |
| Control | the deck's own | the deck's own | 1 |

- 7 × 17 = 119 replays, plus the ChaCha20 reference at seeds 1–5.
- The random half is a triple of picks drawn uniformly from the 511 triples other than the deck's own, without
  repeats within an arm, by `tools/analysis/e027_instances.py` (its own splitmix64 generator, seed 0xE027, so the list
  does not depend on the Python version). A replay whose six picks are already listed under the same table is redrawn.
  The full list of 119 pick sextuples is committed as `e027-instances.txt`; a test checks that the script still
  reproduces it byte for byte, and the scorer refuses any other list.
- Attack: the acceptance attack of E-023 and E-025, `kci_compare --table T --seedx 6 pnbtopk 6 3 24 12 8`, one search
  per replay. Seed 6 has not been used on either table. A replay's cost is its `topk … min` value.
- The picks are given to the tool directly (`pPPPPPP`), a change to `tools/analysis/kci_compare.c` made for this
  experiment. Control replays use fresh seeds, so they are a new search of the same deck, not a copy of the old run.
- Run order (`run_e027.sh`): the five ChaCha20 reference runs under v06d (the table does not enter a ChaCha20 run),
  then one block per weak deck in the order of the instance list. A finished block is kept; a block cut off mid-way is
  rerun from its start.
- Time: about 3.4 minutes per replay on this machine, so about 7 hours in all.

## Seen before registration

- Everything in E-026's output, including the picks and costs of the seven weak decks and the nine other near decks.
- Tool validation: deck 7033 replayed from its picks with its own key's seeds (`p033222@7033`, v06d, seed 2) gave
  194 result lines identical to those in `e025-a-s2.txt`, cost 140.3. It repeats a known run and adds nothing new.
- The tool's unit tests run deck 5017's picks, one changed pick and `p000000` at small settings (2^16 samples, 2
  differentials). Their costs were not looked at and are not comparable with full settings.
- The instance list itself (which random triples were drawn). No replay of either arm has been run; no cost of any
  replay or of the seed-6 ChaCha20 reference is known.
- The scorer was tested on made-up blocks only (`tests/analysis/test_e027_score.py`), and run once on this folder
  before the run: it reported all twelve blocks missing and scored nothing.

## Analysis (fixed at registration)

- Reference: the median of the five ChaCha20 costs, rerun with the changed tool. E-023 and E-025 both measured 141.1.
- **Primary test.** θ is the share of pairs (one keep-backward replay, one keep-forward replay of the same deck) in
  which the keep-backward replay is cheaper, ties counting half, pooled over the 7 decks (7 × 64 pairs). p comes from
  50,000 relabellings of the 16 replays within each deck (seed 27027), two-sided: the share of relabellings whose θ is
  at least as far from 0.5, with the observed one counted in. An unmeasurable replay ranks above every measured one.
- Secondary, reported with no claim of a family-wide error rate:
  - per arm, how many of the 56 replays cost less than the reference + 1 bit, and how many less than the reference;
  - per deck, the median cost of each arm, and in how many of the 7 decks keep-backward has the lower median;
  - per table, each arm's median beside the median single-search cost of the 64 held-out decks of the same table
    (search 1 of E-023 and E-025), as a picture of what a random deck costs under one search;
  - each control's cost beside the deck's recorded cost (E-023: 5060 140.5, 5017 140.6, 5014 141.0; E-025: 7033 140.3,
    7054 140.4, 7031 140.6, 7002 140.7).
- The scorer stops with exit status 2 on a block that is incomplete or not the registered one (wrong table, seed or
  instances), on a `picks` line that disagrees with its instance, or on an instance list that is not the generator's.

## Predictions (drafted by Claude, accepted by the owner)

| ID | Prediction | Scored as |
|---|---|---|
| E27-1 | The weakness travels more with the backward half. | θ > 0.5 and p < 0.05 |
| E27-2 | Neither half carries it alone. | in each arm, fewer than 28 of the 56 replays cost less than the reference + 1 bit |
| E27-3 | Keep-backward has more replays near the bar than keep-forward. | keep-backward's count below the reference + 1 bit is larger than keep-forward's |
| E27-4 | The weak decks reproduce. | at least 6 of the 7 controls are measurable and within 1.0 bit of the deck's recorded cost |

## What a result means

- θ significantly above 0.5: the cause is to be looked for in rounds 4–6. Significantly below: in rounds 1–3. Not
  significant: neither half alone, at this sample size.
- E27-2 met: a weak deck is a matter of how its two halves fit together, which a table search or a dealing rule on
  one half would not fix. E27-2 missed in one arm: that half is a candidate for a rule, to be tested on fresh keys
  under its own pre-registration.
- E27-4 missed: single-search costs of these decks vary by more than a bit between seeds, and every comparison here
  is between single searches; the primary test still stands, since both arms are measured the same way.
- The replayed decks are built from decks chosen for being weak. Their costs say nothing about how often a dealt deck
  is weak, and no count here is an estimate of a table's weak share.
- v06c and v06d are not edited.

## Not in this experiment

- A second search per replay (offered to the owner, not chosen). One search gives an upper bound on what two would
  find; it lowers no arm more than the other. With two searches the run would take about 14 hours.
- Fresh held-out keys, bit puncturing (E-024) and multi-bit differential-linear attacks.
