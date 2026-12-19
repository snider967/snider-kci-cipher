# E-025 results: held-out evaluation of the frozen v06d table

> The held-out set, the reference, the acceptance rule, the seven predictions and the scoring script were fixed in the
> pre-registration (commit 60fd7ab, 2026-12-18 04:10 UTC) **before any held-out result was read**. The section layout
> is that of E-023's results note. The numbers were filled in on 2026-12-18 from `e025_score.py`'s output
> ([e025-score.txt](e025-score.txt)); each line names the output line it comes from. Sections 1, 9 and 10 are
> descriptive, copied from the block files. Unlike E-023's note, the wording here was written after the output was
> read; anything that goes beyond the registered analysis is marked post hoc.

Pre-registration: [E-025-preregistration.md](E-025-preregistration.md) (commit 60fd7ab). Scoring script:
`tools/analysis/e025_score.py` (same commit; it reuses E-023's rules from `e023_score.py`). Supervisor point 3.

**Result in one line: v06d does not meet the v0.6 acceptance rule on held-out decks. Four of 64 decks are cheaper to
attack than ChaCha20 at 6 rounds, all four beyond the correction for multiple comparisons. The stronger search with 16
differentials per deck fails as well: it finds two of those four among its 32 decks, and no others.**

## 1. What ran

| Block | File | Instances | Complete (`# done`) | Started – finished (UTC, 12-18) |
|---|---|---|---|---|
| A ChaCha20, seeds 1–5 | `e025-a-chacha-s1..s5.txt` | 1 each | yes (5/5) | 04:10 – 04:26 |
| A decks, search 1 (seed 2) | `e025-a-s2.txt` | 64 (7000–7063) | yes | 04:26 – 07:51 |
| B ChaCha20, seeds 1–5 | `e025-b-chacha-s1..s5.txt` | 1 each | yes (5/5) | 07:51 – 08:04 |
| B decks (seed 2) | `e025-b-s2.txt` | 32 (7000–7031) | yes | 08:04 – 09:26 |
| A decks, search 2 (seed 3) | `e025-a-s3.txt` | 64 (7000–7063) | yes | 09:26 – 12:50 |
| C ChaCha20, seeds 1–5, 16 differentials | `e025-c-chacha-s1..s5.txt` | 1 each | yes (5/5) | 12:50 – 13:21 |
| C decks (seed 4), 16 differentials | `e025-c-s4.txt` | 32 (7000–7031) | yes | 13:21 – 16:45 |

Run notes:

- The blocks ran in the registered order, and each starts in the minute the one before it ends: one run of 12 h 35 min
  with no restart. There is no interrupted or partial file.
- The script checks every file's parameters, seed, table and instance list against the registration and refuses an
  incomplete block. It accepted all 19 files and exited 0. Run again on the committed blocks, it reproduces
  `e025-score.txt` byte for byte. Its own unit tests (13, with E-023's 14) pass.
- Held-out set as registered: the deck blocks hold exactly `kci_deck7000`–`kci_deck7063` (A) and
  `kci_deck7000`–`kci_deck7031` (B, C). Every file's header carries its registered `--seedx` value (decks: 2 and 3 in
  A, 2 in B, 4 in C; ChaCha20: 1–5) and the line `pnbtopk.table v06d`. Seed 1 and keys 6000–6031, used for tuning,
  appear in no deck block.
- Every file's header reads `x86_64, 8 threads, gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0, commit 60fd7ab` — that is, the
  binary was built from the registration commit itself.

## 2. ChaCha20 reference

Lines `a.chacha`, `a.reference`, `b.chacha`, `b.reference`, `c.chacha`, `c.reference`.

| Config | Seed 1 | Seed 2 | Seed 3 | Seed 4 | Seed 5 | Median (reference) | Min | Max | Spread |
|---|---|---|---|---|---|---|---|---|---|
| A (R 6, r 3, 8 differentials) | 141.1 | 141.1 | 141.2 | 141.2 | 141.1 | **141.1** | 141.1 | 141.2 | 0.1 |
| B (R 5, r 3, 8 differentials) | 136.1 | 136.1 | 136.1 | 136.1 | 136.1 | **136.1** | 136.1 | 136.1 | 0.0 |
| C (R 6, r 3, 16 differentials) | 141.1 | 141.1 | 141.2 | 141.2 | 141.1 | **141.1** | 141.1 | 141.2 | 0.1 |

The reference is stable across seeds to 0.1 bit, so the comparisons below do not depend on which ChaCha20 seed is used:
every deck that falls below the median also falls below the five-seed minimum and maximum. The values are the ones
E-023 measured at the same settings (141.1 and 136.1).

Config C's row equals config A's because, at every seed, ChaCha20's cheapest differential is among the first eight
(the `topk chacha` lines of the two configurations name the same candidate): the eight further differentials never
gave ChaCha20 a lower cost.

## 3. Config A (primary): 64 held-out decks at 6 rounds

- Decks: 64; measurable in at least one search: 64; unmeasurable: 0 (`a.decks`).
- Measured deck cost (lower of the two searches): minimum 140.3, median 157.7, maximum 199.8 (`a.measured_cost`).
- Decks below the reference: **4 of 64**. Below the five-seed minimum: 4. Below the five-seed maximum: 4
  (`a.below_reference`).
- Cheapest deck: 140.3; minus reference: **−0.8 bits** (`a.cheapest`).
- Decks costing less than the reference + 3 bits: 9 of 64 (`a.within3_of_reference`).

Decks below or within 1 bit of the reference (`a.near_reference` 7, `a.near`):

| Deck | Search used | Costs in searches 1, 2 | Exact cost | 95% interval | p (one-sided) | Holm-adjusted p |
|---|---|---|---|---|---|---|
| 7033 | 1 | 140.3, 140.3 | 140.28 | 140.25 – 140.31 | 6.08e-15 | **4.25e-14** |
| 7054 | 1 | 140.4, 140.4 | 140.39 | 140.34 – 140.44 | 1.36e-11 | **8.13e-11** |
| 7031 | 1 | 140.6, 140.6 | 140.58 | 140.51 – 140.68 | 1.34e-06 | **6.69e-06** |
| 7002 | 2 | 140.8, 140.7 | 140.74 | 140.63 – 140.87 | 7.65e-04 | **3.06e-03** |
| 7056 | 1 | 141.3, 141.4 | 141.25 | 141.04 – 141.54 | 7.55e-01 | 1.00 |
| 7030 | 1 | 141.8, 153.2 | 141.76 | 141.42 – 142.23 | 9.97e-01 | 1.00 |
| 7028 | 1 | 142.0, 142.2 | 142.03 | 141.62 – 142.59 | 1.00e+00 | 1.00 |

The full per-deck table is in section 9 (descriptive).

**Four decks are below, so v06d fails the acceptance rule as registered.** All four stay below the ChaCha20 reference
after the Holm correction over the seven decks tested (adjusted p between 4.25e-14 and 3.06e-03), so none of them is
explained by the sampling error of this attack. Deck 7056 is above the reference by printed cost (141.3 against 141.1)
and its interval covers it. As registered, **v06d is not edited**: a retune would be a new table, v06e, frozen before
its own new held-out set; the alternative is to word the paper to the measured margin. Which of the two is the
owner's decision.

The margin is small in absolute terms — the cheapest deck is 0.8 bits below a 141.1-bit reference, about a factor of
1.7 in work — but the acceptance rule was registered as a strict inequality on the printed cost, and it is not met.

## 4. Search-to-search variation (config A)

- Decks measurable in both searches: 64; in only one: 0 (`a.searches_measurable_both`).
- |search 1 − search 2|: median 0.4, maximum 35.5 bits; more than 3 bits: 17 of 64 (`a.search_move`).
- Each search on its own: 4 of 64 below the reference with seed 2, cheapest 140.3; 4 of 64 with seed 3, cheapest 140.3
  (`a.search_s2_only`, `a.search_s3_only`).
- This spread, with the ChaCha20 seed spread in section 2, is the main uncertainty on any single cost.

Most decks reproduce closely between the two searches (median 0.4 bits), but a quarter of them move by more than
3 bits and six move by more than 20, so a single search's cost for a single deck is not reliable. The four decks below
the reference are not in that unstable group: each moves by at most 0.1 bits between searches and is below the
reference in both. The failure therefore does not depend on taking the lower of two searches; either search alone
gives the same four decks.

## 5. Config B: 32 held-out decks at 5 rounds

- Measurable: 32 of 32 (`b.decks`). Measured cost: minimum 136.1, median 136.9, maximum 139.6 (`b.measured_cost`).
- Decks below the config B reference: **0 of 32** (`b.below_reference`). Cheapest: 136.1, +0.0 bits against the
  reference as printed (`b.cheapest`). Within 1 bit: 17 (`b.near_reference`); 16 of them have a Holm-adjusted p of
  1.00, and one, deck 7026, has p 0 (`b.near`).
- With 0 of 32 below, the 95% upper bound on the fraction of decks cheaper than ChaCha20 in this configuration is
  8.94% (`b.upper95_fraction_below`).
- Config B has one search per deck, so it is a weaker check than config A.

Deck 7026 needs a note. Its printed cost equals the reference (136.1 against 136.1), so under the registered rule
(strictly less, as printed to 0.1 bit) it is not below, and E25-5 is scored as met. At two decimals it is 136.11
against 136.13 for the median ChaCha20 seed. At 5 rounds the biases are large, and the 95% intervals of this deck and
of the reference are each under 0.01 bit wide, so this 0.02-bit difference is far outside the sampling error
(z = 59.5, which `b.near` prints as p 0). The pre-registration's reporting line for such a case is "pass on point
estimates; N decks not distinguishable from the reference". Here N is 1, and the plain statement is a little stronger
than that line: config B passes on the printed costs, with one deck that is measurably cheaper than the reference by
0.02 bits, a factor of about 1.02 in work.

Config B passes while config A fails. The two configurations differ in rounds (5 against 6) and in searches per deck
(1 against 2); the primary test is config A.

## 6. Config C: 32 held-out decks at 6 rounds, 16 differentials per deck

Config C is the one part of this test whose attack configuration v06d was not tuned against (supervisor point 3):
the 16 strongest differentials per deck instead of 8, with a seed (4) used nowhere else on these decks.

- Measurable: 32 of 32 (`c.decks`). Measured cost: minimum 140.6, median 154.2, maximum 199.9 (`c.measured_cost`).
- Decks below the config C reference: **2 of 32**. Below the five-seed minimum: 2. Below the five-seed maximum: 2
  (`c.below_reference`).
- Cheapest deck: 140.6; minus reference: **−0.5 bits** (`c.cheapest`).

Decks below or within 1 bit of the reference (`c.near_reference` 3, `c.near`):

| Deck | Cost | Exact cost | 95% interval | p (one-sided) | Holm-adjusted p |
|---|---|---|---|---|---|
| 7031 | 140.6 | 140.60 | 140.52 – 140.70 | 3.02e-06 | **9.06e-06** |
| 7002 | 140.7 | 140.74 | 140.63 – 140.87 | 7.71e-04 | **1.54e-03** |
| 7030 | 141.5 | 141.54 | 141.25 – 141.92 | 9.78e-01 | 9.78e-01 |

Two decks are below and both stay below after the Holm correction, so v06d fails under the attack configuration it was
not tuned against as well (E25-7).

Compared with config A on the same 32 decks (descriptive, from the block files; section 10): among keys 7000–7031,
config A has exactly these two decks below the reference, at the same printed costs (140.6 and 140.7). The other two
decks below in config A, 7033 and 7054, lie outside config C's key range. So doubling the differentials found no
further deck below the reference and did not make these two cheaper.

## 7. Predictions and how they came out

| ID | Prediction (as registered) | Measured | Outcome |
|---|---|---|---|
| E25-1 | Config A: v06d passes, 0 of 64 decks below the reference. | 4 of 64 below 141.1 | **missed** |
| E25-2 | Config A: ChaCha20 spread over the five seeds (max − min) ≤ 2.0 bits. | 0.1 bits | met |
| E25-3 | Config A: the cheapest held-out deck costs less than v06d's worst tuning deck, 144.8 (winner's curse). | 140.3 | met |
| E25-4 | Config A: the cheapest held-out deck costs at least the reference + 1 bit. | 140.3, needs ≥ 142.1 | **missed** |
| E25-5 | Config B: 0 of 32 decks below the config B reference. | 0 of 32 below 136.1 (deck 7026: section 5) | met |
| E25-6 | Config A: fewer decks within 3 bits of the reference than v06c had in E-023, 15 of 64. | 9 of 64 | met |
| E25-7 | Config C (16 differentials per deck): 0 of 32 decks below the config C reference. | 2 of 32 below 141.1 | **missed** |

Outcomes are copied from the script's last seven lines (PASS is met, FAIL is missed). Four of seven predictions met;
the three that were missed are the three that bear on the acceptance claim, E25-1, E25-4 and E25-7.

## 8. What this does and does not show

Fixed in the pre-registration, before the results were read:

- Every cost is an estimate of the cost of one attack that was run (PNB with the 8 or 16 strongest differentials per
  deck, 3 forward rounds): up to estimation error it is an upper bound on the cheapest attack, never a lower bound on
  what any attacker could do.
- The two-search minimum in config A is itself only an estimate of what this attack can do; a third search could lower
  some decks further.
- Config A is the registered primary test, and the acceptance rule is defined on it alone. Configs B and C and the
  uncertainty measures are reported alongside it.

Limits that carry over from E-023, which used the same attack and the same rule:

- The decks are a sample of 64 key indices. They say nothing direct about the worst deck over all keys.
- Only the key-recovery attack measured here is covered. Bit puncturing (E-024) and multi-bit differential-linear
  attacks are not.

The secondary configurations do not pull against the primary result: config C fails with config A, and config B's
pass is at a different round count.

What "below the reference" means. The ChaCha20 reference is the cost this same procedure gives for ChaCha20 (the
evaluation report calibrates it against the 2^139 of Aumasson et al.); it is not a statement about the best attack on
either cipher. A deck below the reference is cheaper than ChaCha20 under one procedure applied alike to both. A
better attack could lower either side, so the 0.8-bit gap does not bound the true difference in either direction. The
acceptance rule was registered against this procedure, and under it v06d does not pass.

Post hoc observations, marked as such:

- *Post hoc:* as a share, 4 of 64 is 6.3%, with an exact 95% interval of 1.7–15.2% (the interval method of the
  evaluation report). v06c's figure in E-023 was 3 of 64, 4.7% (1.0–13.1%), on a different key set under the same
  attack and rule. The two counts do not differ beyond sampling error (Fisher's exact test, p = 1.0). The margins,
  0.8 and 0.6 bits, each rest on a single deck and are not compared by any test here. E-025 gives no evidence that
  v06d's weak tail is smaller than v06c's.
- *Post hoc:* E25-6 is met as registered (9 of 64 decks within 3 bits, against v06c's 15 of 64), but that difference
  is also within sampling error (Fisher's exact test, p = 0.26). v06d's held-out median is higher than v06c's (157.7
  against 150.0), again on a different key set and not tested; the acceptance rule concerns the cheapest deck, not the
  median.
- *Post hoc:* the four decks below the reference sit together between 140.3 and 140.7; the next deck is at 141.3,
  0.6 bits higher. Each of the four is below the reference in both searches, and in the two searches its minimum comes
  from a different differential (different `id` and `od` in its `topk` lines), so the low cost is not the product of
  one candidate. Nothing in this experiment explains why these four decks are weak; their loop picks have not been
  examined.
- *Post hoc:* the size of the winner's curse that E25-3 predicted. v06d's worst tuning deck was 144.8 over 32 decks;
  on the held-out keys 10 of 64 decks cost less than that, and the cheapest is 4.5 bits lower. A table's score on the
  decks it was selected on is not an estimate of its margin.
- *Post hoc:* on the 32 decks they share, one 16-differential search (config C) is lower than config A's two-search
  minimum for 18 decks, equal as printed for 2 and higher for 12, with differences from −30.1 to +11.7 bits
  (section 10). A single search with more differentials is thus not uniformly the stronger test; the variation between
  searches (section 4) is as large as the effect of doubling the differentials.

## 9. Appendix: all config A decks (descriptive)

Copied from each deck's `topk ... min` line in `e025-a-s2.txt` (search 1, seed 2) and `e025-a-s3.txt` (search 2,
seed 3), sorted by cost; not used in scoring.

| Deck | Search 1 | Search 2 | Cost | Below reference |
|---|---|---|---|---|
| 7033 | 140.3 | 140.3 | 140.3 | **yes** |
| 7054 | 140.4 | 140.4 | 140.4 | **yes** |
| 7031 | 140.6 | 140.6 | 140.6 | **yes** |
| 7002 | 140.8 | 140.7 | 140.7 | **yes** |
| 7056 | 141.3 | 141.4 | 141.3 | no |
| 7030 | 141.8 | 153.2 | 141.8 | no |
| 7028 | 142.0 | 142.2 | 142.0 | no |
| 7007 | 142.5 | 142.1 | 142.1 | no |
| 7024 | 142.3 | 144.7 | 142.3 | no |
| 7041 | 145.0 | 144.5 | 144.5 | no |
| 7053 | 145.0 | 145.1 | 145.0 | no |
| 7034 | 145.6 | 145.2 | 145.2 | no |
| 7043 | 145.4 | 145.9 | 145.4 | no |
| 7008 | 145.5 | 145.7 | 145.5 | no |
| 7039 | 145.9 | 145.5 | 145.5 | no |
| 7037 | 146.8 | 146.1 | 146.1 | no |
| 7060 | 148.5 | 146.5 | 146.5 | no |
| 7061 | 148.9 | 158.2 | 148.9 | no |
| 7004 | 149.4 | 149.3 | 149.3 | no |
| 7011 | 149.8 | 185.3 | 149.8 | no |
| 7046 | 149.9 | 150.5 | 149.9 | no |
| 7057 | 184.0 | 149.9 | 149.9 | no |
| 7016 | 150.2 | 152.7 | 150.2 | no |
| 7042 | 153.9 | 152.9 | 152.9 | no |
| 7048 | 162.3 | 152.9 | 152.9 | no |
| 7009 | 153.3 | 153.5 | 153.3 | no |
| 7017 | 157.9 | 153.5 | 153.5 | no |
| 7038 | 153.5 | 153.6 | 153.5 | no |
| 7021 | 154.6 | 165.8 | 154.6 | no |
| 7005 | 156.6 | 157.3 | 156.6 | no |
| 7000 | 177.2 | 157.5 | 157.5 | no |
| 7014 | 165.8 | 157.7 | 157.7 | no |
| 7040 | 185.4 | 157.7 | 157.7 | no |
| 7019 | 158.1 | 158.0 | 158.0 | no |
| 7012 | 160.9 | 158.1 | 158.1 | no |
| 7032 | 161.4 | 161.6 | 161.4 | no |
| 7063 | 184.4 | 161.7 | 161.7 | no |
| 7059 | 184.6 | 162.4 | 162.4 | no |
| 7058 | 183.6 | 165.6 | 165.6 | no |
| 7052 | 166.5 | 199.1 | 166.5 | no |
| 7010 | 169.6 | 170.1 | 169.6 | no |
| 7055 | 176.3 | 170.3 | 170.3 | no |
| 7026 | 174.3 | 174.3 | 174.3 | no |
| 7020 | 175.5 | 175.3 | 175.3 | no |
| 7027 | 175.3 | 175.3 | 175.3 | no |
| 7023 | 176.5 | 176.6 | 176.5 | no |
| 7003 | 177.2 | 177.5 | 177.2 | no |
| 7045 | 178.1 | 178.2 | 178.1 | no |
| 7050 | 182.8 | 182.6 | 182.6 | no |
| 7035 | 183.3 | 183.0 | 183.0 | no |
| 7044 | 183.7 | 183.7 | 183.7 | no |
| 7013 | 184.1 | 184.3 | 184.1 | no |
| 7051 | 184.2 | 185.4 | 184.2 | no |
| 7022 | 184.9 | 184.4 | 184.4 | no |
| 7049 | 184.5 | 184.5 | 184.5 | no |
| 7047 | 185.4 | 185.3 | 185.3 | no |
| 7062 | 185.5 | 185.4 | 185.4 | no |
| 7025 | 195.9 | 185.5 | 185.5 | no |
| 7029 | 197.7 | 186.3 | 186.3 | no |
| 7015 | 195.2 | 195.7 | 195.2 | no |
| 7036 | 196.6 | 196.7 | 196.6 | no |
| 7001 | 196.9 | 197.1 | 196.9 | no |
| 7018 | 198.5 | 198.4 | 198.4 | no |
| 7006 | 199.8 | 200.1 | 199.8 | no |

## 10. Appendix: config C decks beside config A (descriptive)

Config C's cost is each deck's `topk ... min` line in `e025-c-s4.txt` (16 differentials, seed 4); config A's cost is the
lower of its two searches from section 9. Sorted by config C's cost; not used in scoring.

| Deck | Config A cost | Config C cost | C − A | Below reference in C |
|---|---|---|---|---|
| 7031 | 140.6 | 140.6 | +0.0 | **yes** |
| 7002 | 140.7 | 140.7 | +0.0 | **yes** |
| 7030 | 141.8 | 141.5 | −0.3 | no |
| 7028 | 142.0 | 142.3 | +0.3 | no |
| 7007 | 142.1 | 142.7 | +0.6 | no |
| 7024 | 142.3 | 145.0 | +2.7 | no |
| 7000 | 157.5 | 145.3 | −12.2 | no |
| 7008 | 145.5 | 145.4 | −0.1 | no |
| 7011 | 149.8 | 145.5 | −4.3 | no |
| 7004 | 149.3 | 149.0 | −0.3 | no |
| 7012 | 158.1 | 149.6 | −8.5 | no |
| 7003 | 177.2 | 150.0 | −27.2 | no |
| 7016 | 150.2 | 152.3 | +2.1 | no |
| 7009 | 153.3 | 153.5 | +0.2 | no |
| 7017 | 153.5 | 154.1 | +0.6 | no |
| 7021 | 154.6 | 154.2 | −0.4 | no |
| 7013 | 184.1 | 154.3 | −29.8 | no |
| 7005 | 156.6 | 157.0 | +0.4 | no |
| 7014 | 157.7 | 157.2 | −0.5 | no |
| 7019 | 158.0 | 160.6 | +2.6 | no |
| 7010 | 169.6 | 161.8 | −7.8 | no |
| 7026 | 174.3 | 164.3 | −10.0 | no |
| 7015 | 195.2 | 165.1 | −30.1 | no |
| 7022 | 184.4 | 166.2 | −18.2 | no |
| 7027 | 175.3 | 166.5 | −8.8 | no |
| 7020 | 175.3 | 169.7 | −5.6 | no |
| 7023 | 176.5 | 177.0 | +0.5 | no |
| 7018 | 198.4 | 177.6 | −20.8 | no |
| 7025 | 185.5 | 178.4 | −7.1 | no |
| 7001 | 196.9 | 197.6 | +0.7 | no |
| 7029 | 186.3 | 198.0 | +11.7 | no |
| 7006 | 199.8 | 199.9 | +0.1 | no |
