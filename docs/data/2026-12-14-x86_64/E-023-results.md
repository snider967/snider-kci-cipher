# E-023 results: held-out evaluation of the frozen v06c table

> The sections, tables and scoring rules of this document were written and pushed as an outline (commit 414f80e,
> 2026-12-14 23:48 local) **before any held-out result was read**, with the wording for both outcomes prepared in
> advance. The numbers below were filled in on 2026-12-15 from `e023_score.py`'s output; each line names the output
> line it comes from. Sections 1 and 8 are descriptive, copied from the block files. Anything added after seeing the
> results is marked post hoc.

Pre-registration: [E-023-preregistration.md](E-023-preregistration.md) (commit a8af978). Scoring script:
`tools/analysis/e023_score.py` (commit 8349015, written before the held-out results were read). Supervisor point 3.

**Result in one line: v06c does not meet the v0.6 acceptance rule on held-out decks. Three of 64 decks are cheaper to
attack than ChaCha20 at 6 rounds, two of them beyond the correction for multiple comparisons.**

## 1. What ran

| Block | File | Instances | Complete (`# done`) | Finished (local) |
|---|---|---|---|---|
| A ChaCha20, seeds 1–5 | `e023-a-chacha-s1..s5.txt` | 1 each | yes (5/5) | 12-14 15:05–15:19 |
| A decks, search 1 | `e023-a-s1.txt` | 64 (5000–5063) | yes | 12-14 19:47 |
| B ChaCha20, seeds 1–5 | `e023-b-chacha-s1..s5.txt` | 1 each | yes (5/5) | 12-14 19:50–20:00 |
| B decks | `e023-b-s1.txt` | 32 (5000–5031) | yes | 12-14 21:23 |
| A decks, search 2 | `e023-a-s2.txt` | 64 (5000–5063) | yes | 12-15 01:13 |

Run notes:

- The first attempt at block a-s1 was interrupted (the machine's session was stopped while the job ran) and the run was
  restarted at 16:18 local; blocks that had already finished were skipped. The partial output is kept as
  `e023-a-s1.interrupted.txt` and is **not** used by the scoring script.
- The script checks every file's parameters, seed and instance list against the registration and refuses an incomplete
  block. It accepted all 14 files and exited 0. Its own unit tests (14) pass.
- Excluded as seen before registration: decks 4096 and 4097, and seed 0. Checked: no registered file contains
  `kci_deck4096` or `kci_deck4097`, and every file's header carries its registered `--seedx` value (1–5, never 0).
- Every file's header reads `x86_64, 8 threads, gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0, commit a8af978` — that is, the
  binary was built from the registration commit itself.

## 2. ChaCha20 reference

Lines `a.chacha`, `a.reference`, `b.chacha`, `b.reference`.

| Config | Seed 1 | Seed 2 | Seed 3 | Seed 4 | Seed 5 | Median (reference) | Min | Max | Spread |
|---|---|---|---|---|---|---|---|---|---|
| A (R 6, r 3) | 141.1 | 141.1 | 141.2 | 141.2 | 141.1 | **141.1** | 141.1 | 141.2 | 0.1 |
| B (R 5, r 3) | 136.1 | 136.1 | 136.1 | 136.1 | 136.1 | **136.1** | 136.1 | 136.1 | 0.0 |

For comparison only (not part of the analysis): the excluded seed-0 runs gave 141.3 (R 6) and 136.1 (R 5).

The reference is stable across seeds to 0.1 bit, so the comparisons below do not depend on which ChaCha20 seed is used:
all three decks that fall below the median also fall below the five-seed minimum and maximum.

## 3. Config A (primary): 64 held-out decks at 6 rounds

- Decks: 64; measurable in at least one search: 64; unmeasurable: 0 (`a.decks`).
- Measured deck cost (lower of the two searches): minimum 140.5, median 150.0, maximum 197.5 (`a.measured_cost`).
- Decks below the reference: **3 of 64**. Below the five-seed minimum: 3. Below the five-seed maximum: 3
  (`a.below_reference`).
- Cheapest deck: 140.5; minus reference: **−0.6 bits** (`a.cheapest`).

Decks below or within 1 bit of the reference (`a.near_reference` 9, `a.near`):

| Deck | Search used | Costs in searches 1, 2 | Exact cost | 95% interval | p (one-sided) | Holm-adjusted p |
|---|---|---|---|---|---|---|
| 5060 | 1 | 140.5, 140.5 | 140.48 | 140.42 – 140.55 | 4.31e-09 | **3.88e-08** |
| 5017 | 2 | 140.7, 140.6 | 140.61 | 140.53 – 140.72 | 5.94e-06 | **4.75e-05** |
| 5014 | 1 | 141.0, 141.2 | 140.96 | 140.81 – 141.15 | 1.04e-01 | 7.25e-01 |
| 5013 | 1 | 141.2, 141.3 | 141.20 | 140.99 – 141.46 | 6.43e-01 | 1.00 |
| 5051 | 2 | 141.7, 141.3 | 141.33 | 141.09 – 141.64 | 8.63e-01 | 1.00 |
| 5054 | 1 | 141.4, 141.6 | 141.36 | 141.12 – 141.68 | 8.98e-01 | 1.00 |
| 5004 | 1 | 141.5, 141.6 | 141.48 | 141.21 – 141.83 | 9.61e-01 | 1.00 |
| 5011 | 1 | 141.6, 141.6 | 141.65 | 141.34 – 142.07 | 9.92e-01 | 1.00 |
| 5038 | 1 | 141.7, 141.8 | 141.67 | 141.36 – 142.10 | 9.93e-01 | 1.00 |

The full per-deck table is in section 8 (descriptive).

**One or more decks are below, so v06c fails the acceptance rule as registered.** Decks 5060 and 5017 are cheaper than
the ChaCha20 reference with Holm-adjusted p of 3.88e-08 and 4.75e-05, so they are not explained by the sampling error
of this attack. Deck 5014 is below by printed cost (141.0 against 141.1) but its interval covers the reference
(p 0.104, Holm 0.725), so on its own it is not distinguishable from the reference. Per D-062, **v06c is not edited**: a
retune would be a new table, v06d, frozen before its own new held-out set.

The margin is small in absolute terms — the cheapest deck is 0.6 bits below a 141.1-bit reference, about a factor of
1.5 in work — but the acceptance rule was registered as a strict inequality on the printed cost, and it is not met.

## 4. Search-to-search variation (config A)

- Decks measurable in both searches: 64; in only one: 0 (`a.searches_measurable_both`).
- |search 1 − search 2|: median 0.3, maximum 40.3 bits; more than 3 bits: 12 of 64 (`a.search_move`).
- This spread, with the ChaCha20 seed spread in section 2, is the main uncertainty on any single cost.

Most decks reproduce closely between the two searches (median 0.3 bits), but a fifth of them move by more than 3 bits
and one moves by 40.3, so a single search's cost for a single deck is not reliable. The three decks below the reference
are not in that unstable group: each moves by at most 0.2 bits between searches, which is why they survive the
two-search minimum.

## 5. Config B: 32 held-out decks at 5 rounds

- Measurable: 32 of 32 (`b.decks`). Measured cost: minimum 136.4, median 137.2, maximum 139.7 (`b.measured_cost`).
- Decks below the config B reference: **0 of 32** (`b.below_reference`). Cheapest: 136.4, +0.3 bits above the
  reference (`b.cheapest`). Within 1 bit: 13, all with Holm-adjusted p of 1.00 (`b.near`).
- With 0 of 32 below, the 95% upper bound on the fraction of decks cheaper than ChaCha20 in this configuration is
  8.94% (`b.upper95_fraction_below`).
- Config B has one search per deck, so it is the weaker of the two checks.

Config B passes while config A fails. The two configurations differ in rounds (5 against 6) and in searches per deck
(1 against 2); the primary test is config A.

## 6. Predictions and how they came out

| ID | Prediction (as registered) | Measured | Outcome |
|---|---|---|---|
| E23-1 | Config A: v06c passes, 0 of 64 decks below the reference. | 3 of 64 below 141.1 | **missed** |
| E23-2 | Config A: ChaCha20 spread over the five seeds ≤ 2.0 bits. | 0.1 bits | met |
| E23-3 | Config A: ≥ 10% of decks measurable in both searches move by > 3 bits. | 12 of 64 (18.8%) | met |
| E23-4 | Config A: the cheapest held-out deck costs ≥ reference + 2 bits. | 140.5, needs ≥ 143.1 | **missed** |
| E23-5 | Config B: 0 of 32 decks below the config B reference. | 0 of 32 below 136.1 | met |

Outcomes are copied from the script's last five lines. Three of five predictions met; the two that were missed are the
two that matter for the acceptance claim, E23-1 and E23-4.

## 7. What this does and does not show

Fixed before the results were read:

- Every cost is from an attack that was run, so it is an upper bound on the true cost of attacking that deck. A pass
  means no weaker deck was found in this sample under this attack (PNB with up to 8 differentials per deck, 3 forward
  rounds); it is not a lower bound and not a proof.
- The decks are a random sample of 64 key indices. They say nothing direct about the worst deck over all keys; the
  512-start worst case in the specification (§4.3) is a separate measure.
- Only the key-recovery attack measured here is covered. Bit puncturing (E-024) and multi-bit differential-linear
  attacks are not.
- Config A is the registered primary test. Config B and the uncertainty measures are secondary and are reported, not
  used to overturn the primary result.

Because the result is a failure, the direction of these limits matters: upper bounds on attack cost can only move
down with better attacks, so a deck found cheaper than ChaCha20 here stays cheaper under any improvement. The failure
is therefore not weakened by the limits above, while a pass would have been.

Post hoc observations, marked as such:

- *Post hoc:* the three decks below the reference (5060, 5017, 5014) are the three cheapest in the sample and are
  separated from the rest by a visible gap — the fourth cheapest is 141.2. No attempt was made in advance to predict
  which decks would be weak, and nothing in this experiment explains why these three are. Their loop picks have not
  been examined; doing so is a new question, not part of E-023.
- *Post hoc:* the one deck that moved 40.3 bits between searches shows the two-search minimum is doing real work. With
  one search per deck the measured tail would be noticeably different, which is worth remembering when comparing
  against config B or against the v0.5 studies, which used a single search.

## 8. Appendix: all config A decks (descriptive)

Copied from each deck's `topk ... min` line in `e023-a-s1.txt` and `e023-a-s2.txt`, sorted by cost; not used in scoring.

| Deck | Search 1 | Search 2 | Cost | Below reference |
|---|---|---|---|---|
| 5060 | 140.5 | 140.5 | 140.5 | **yes** |
| 5017 | 140.7 | 140.6 | 140.6 | **yes** |
| 5014 | 141.0 | 141.2 | 141.0 | **yes** |
| 5013 | 141.2 | 141.3 | 141.2 | no |
| 5051 | 141.7 | 141.3 | 141.3 | no |
| 5054 | 141.4 | 141.6 | 141.4 | no |
| 5004 | 141.5 | 141.6 | 141.5 | no |
| 5011 | 141.6 | 141.6 | 141.6 | no |
| 5038 | 141.7 | 141.8 | 141.7 | no |
| 5026 | 142.4 | 142.6 | 142.4 | no |
| 5036 | 142.4 | 142.4 | 142.4 | no |
| 5015 | 142.6 | 142.6 | 142.6 | no |
| 5022 | 142.8 | 143.0 | 142.8 | no |
| 5023 | 142.8 | 145.4 | 142.8 | no |
| 5029 | 145.4 | 142.9 | 142.9 | no |
| 5024 | 144.8 | 144.6 | 144.6 | no |
| 5050 | 145.6 | 145.1 | 145.1 | no |
| 5041 | 145.3 | 145.3 | 145.3 | no |
| 5046 | 145.6 | 145.3 | 145.3 | no |
| 5063 | 145.5 | 153.1 | 145.5 | no |
| 5001 | 146.0 | 145.6 | 145.6 | no |
| 5021 | 145.8 | 146.0 | 145.8 | no |
| 5000 | 146.1 | 145.9 | 145.9 | no |
| 5043 | 145.9 | 146.0 | 145.9 | no |
| 5005 | 150.1 | 146.2 | 146.2 | no |
| 5053 | 146.6 | 146.3 | 146.3 | no |
| 5031 | 146.5 | 149.4 | 146.5 | no |
| 5048 | 149.3 | 149.2 | 149.2 | no |
| 5020 | 149.6 | 149.8 | 149.6 | no |
| 5006 | 150.0 | 149.7 | 149.7 | no |
| 5025 | 149.9 | 149.9 | 149.9 | no |
| 5058 | 149.9 | 150.1 | 149.9 | no |
| 5055 | 157.5 | 150.1 | 150.1 | no |
| 5010 | 150.2 | 150.2 | 150.2 | no |
| 5030 | 154.3 | 157.0 | 154.3 | no |
| 5056 | 154.3 | 177.3 | 154.3 | no |
| 5034 | 166.2 | 156.7 | 156.7 | no |
| 5057 | 157.0 | 156.7 | 156.7 | no |
| 5052 | 157.2 | 156.8 | 156.8 | no |
| 5012 | 156.9 | 157.6 | 156.9 | no |
| 5062 | 157.5 | 197.8 | 157.5 | no |
| 5027 | 158.2 | 197.8 | 158.2 | no |
| 5032 | 158.3 | 161.5 | 158.3 | no |
| 5018 | 160.5 | 161.2 | 160.5 | no |
| 5007 | 164.0 | 161.6 | 161.6 | no |
| 5003 | 162.0 | 199.1 | 162.0 | no |
| 5045 | 166.3 | 198.1 | 166.3 | no |
| 5019 | 169.0 | 170.0 | 169.0 | no |
| 5037 | 175.0 | 170.1 | 170.1 | no |
| 5008 | 174.8 | 174.8 | 174.8 | no |
| 5035 | 175.9 | 175.9 | 175.9 | no |
| 5049 | 176.7 | 176.6 | 176.6 | no |
| 5059 | 177.0 | 176.9 | 176.9 | no |
| 5009 | 177.8 | 177.5 | 177.5 | no |
| 5042 | 177.7 | 178.4 | 177.7 | no |
| 5047 | 183.3 | 178.3 | 178.3 | no |
| 5033 | 184.6 | 183.2 | 183.2 | no |
| 5044 | 184.0 | 183.7 | 183.7 | no |
| 5028 | 183.9 | 184.0 | 183.9 | no |
| 5002 | 184.2 | 184.0 | 184.0 | no |
| 5016 | 184.2 | 185.2 | 184.2 | no |
| 5040 | 185.5 | 185.2 | 185.2 | no |
| 5061 | 197.4 | 197.5 | 197.4 | no |
| 5039 | 197.5 | 197.5 | 197.5 | no |
