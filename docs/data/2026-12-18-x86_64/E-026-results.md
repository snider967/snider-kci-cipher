# E-026 results: what the decks below ChaCha20 have in common

> The sets, the statistics, their chance levels, the four predictions and the script were fixed in the pre-registration
> (commit 5cdc5a8, pushed 2026-12-19 02:43 UTC) **before any `picks` line of keys 5000–5063 or 7000–7063 was read**.
> The numbers below are from `e026_picks.py`'s unedited output ([e026-picks.txt](e026-picks.txt)); each names the output
> line it comes from. The wording was written after the output was read; anything beyond the registered analysis is
> marked post hoc.

Pre-registration: [E-026-preregistration.md](E-026-preregistration.md). Script: `tools/analysis/e026_picks.py` (same
commit). Nothing new was run: the script reads the config A blocks of E-023 (v06c) and E-025 (v06d).

**Result in one line: no shared pick was found. The largest overlap is loop 3 in round 2 for 4 of the 7 weak decks,
which chance alone gives about one time in four; this look could only have detected a pick shared by 5 of 7. No
secondary statistic is significant either, and two of the four predictions missed.**

## 1. What was read

- v06c: `e023-a-s1.txt`, `e023-a-s2.txt` and the five ChaCha20 blocks; reference 141.1, 64 decks, 3 below, 9 below or
  within 1 bit (`v06c.reference`).
- v06d: `e025-a-s2.txt`, `e025-a-s3.txt` and the five ChaCha20 blocks; reference 141.1, 64 decks, 4 below, 7 below or
  within 1 bit (`v06d.reference`).
- The script accepted every block, found each deck's `picks` line identical in its two searches, and found the weak set
  and the near-set sizes to be the registered ones. It exited 0.
- Checked by hand: the seven weak decks' `picks` lines were pulled from the block files with `grep` and agree with the
  script's output in both searches; deck 7033's chosen-candidate lines agree with its row below.

## 2. The seven weak decks

Lines `weak`, `v06c.ref_candidate`, `v06d.ref_candidate`. Biases are absolute values. "Backward bias" is the confirmed
bias divided by the forward bias, as registered (D1).

| Deck | Table | Cost | Picks, rounds 1–6 | Forward bias | Neutral bits | Confirmed bias | Backward bias |
|---|---|---|---|---|---|---|---|
| 5060 | v06c | 140.5 | 6 1 3 2 4 6 | 0.03031 | 140 | 0.006112 | 0.20165 |
| 5017 | v06c | 140.6 | 6 7 5 1 2 1 | 0.06712 | 140 | 0.005254 | 0.07828 |
| 5014 | v06c | 141.0 | 3 3 7 0 6 4 | 0.06985 | 140 | 0.003937 | 0.05636 |
| 7033 | v06d | 140.3 | 0 3 3 2 2 2 | 0.07899 | 140 | 0.008250 | 0.10444 |
| 7054 | v06d | 140.4 | 6 2 2 1 1 5 | 0.11455 | 140 | 0.006895 | 0.06019 |
| 7031 | v06d | 140.6 | 0 3 0 7 7 6 | 0.08146 | 140 | 0.005426 | 0.06661 |
| 7002 | v06d | 140.7 | 3 3 3 7 7 0 | 0.09262 | 140 | 0.004678 | 0.05051 |
| ChaCha20 reference candidate | – | 141.1 | – | 0.19783 | 140 | 0.003496 | 0.01767 |

The reference candidate is the same in both experiments (seed 5, candidate 2): ChaCha20 does not depend on the table.
Loops 1, 2 and 7 have different rotation sets in v06c and v06d; loops 0, 3, 4, 5 and 6 are the same in both.

## 3. The registered test (T1)

- Largest number of weak decks sharing one loop at one position: **4 of 7** (round 2, loop 3: decks 5014, 7033, 7031
  and 7002), p = 0.265 (`weak.T1`).
- The smallest significant count is 5 of 7, p = 0.025 (`chance n 7 T1`; the registration's own simulation gave 0.024).

**T1 is not significant. No lead is named.** As registered, this is reported as "no shared pick found; this look could
only have detected one shared by 5 of 7". It does not show that the weak decks have nothing in common.

## 4. Secondary statistics

None is significant. p is the chance of a value at least this large for decks with uniform, independent picks.

| Statistic | Weak set (7) | Without 5014 (6) | Near set (16) |
|---|---|---|---|
| T1 shared single pick | 4, p 0.265 | 3, p 0.795 | 6, p 0.390 |
| T2 shared adjacent pair | 2, p 0.790 | 2, p 0.671 | 3, p 0.439 |
| T3 total repeated picks | 13, p 0.260 | 12, p 0.161 | 28, p 0.263 |
| T4 commonest loop | 9 of 42 (loop 3), p 0.509 | 7 of 36, p 0.855 | 16 of 96, p 0.807 |

T6, Kruskal–Wallis test of cost across the 8 loops at each position, 64 decks per table, 50,000 relabellings, Holm over
the 12 tests (`T6`):

| Table | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Round 6 |
|---|---|---|---|---|---|---|
| v06c, p (Holm) | 0.0072 (0.087) | 0.152 (1.00) | 0.450 (1.00) | 0.645 (1.00) | 0.799 (1.00) | 0.513 (1.00) |
| v06d, p (Holm) | 0.461 (1.00) | 0.795 (1.00) | 0.970 (1.00) | 0.902 (1.00) | 0.814 (1.00) | 0.160 (1.00) |

No position has a significant loop effect on cost after the correction. The closest is round 1 under v06c, a forward
position, and v06d shows nothing there (p 0.461).

## 5. Which half of the attack (D1)

For all seven weak decks (`weak`, `weak.backward_side`):

- the forward bias is below the ChaCha20 reference candidate's, by a factor of 0.15 to 0.58;
- the neutral-bit count is 140, the same as the reference candidate's, not above it;
- the confirmed bias is above the reference candidate's, by a factor of 1.1 to 2.4.

The registered count for E26-3 needs both a forward bias no larger than the reference's and *more* neutral bits. The
first holds for 7 of 7 and the second for 0 of 7, so the count is 0 of 7.

## 6. Predictions and how they came out

| ID | Prediction (as registered) | Measured | Outcome |
|---|---|---|---|
| E26-1 | T1 not significant: no loop shared at one position by 5 or more of the 7 weak decks. | largest 4 of 7 | met |
| E26-2 | At most 2 of the 7 weak decks pick loop 5 in round 5. | 0 of 7 | met |
| E26-3 | For at least 6 of 7, forward bias no larger than the reference candidate's and a neutral-bit count above it. | 0 of 7 | **missed** |
| E26-4 | Some backward position (round 4, 5 or 6) has a significant loop effect on cost after Holm in at least one table. | none significant | **missed** |

Outcomes are copied from the script's last four lines (PASS is met, FAIL is missed).

## 7. What this does and does not show

Fixed in the pre-registration:

- T1 could only detect a strong pattern. With seven decks, a pick shared by four of them is unremarkable.
- Only T1 is a registered test. T2 to T6 carry no family-wide error rate.
- Keys 5000–5063 and 7000–7063 are now spent: no table or rule built from this look may be evaluated on them.
- v06c and v06d are not edited.

Limits:

- T6 has 64 decks spread over 8 loops per position, about 8 decks per group. A loop effect of moderate size would not
  be found. "No position effect found" is not "the picks do not matter": the picks fix the deck's cost completely, and
  the costs range from 140 to 200.
- The seven decks come from two tables that differ in three loops, so pooling them assumes those loops are not the
  cause.

Post hoc observations, marked as such:

- *Post hoc:* E26-3 was a poorly posed prediction. The attack tries a fixed list of neutral-bit set sizes (… 132, 136,
  140, 144, 148 …), and in `e025-a-s2.txt` no deck candidate's best set is larger than 140. So "more neutral bits than
  ChaCha20" could hardly have been met, and the 0 of 7 says little.
- *Post hoc:* the breakdown still points one way. Each weak deck starts from a forward bias well below ChaCha20's and
  ends with a confirmed bias above it, at the same number of neutral bits. Its backward bias is 2.9 to 11.4 times the
  reference candidate's. The weak decks therefore gain on ChaCha20 in the inverted rounds 4–6, through bias and not
  through the number of neutral bits. No test was registered for this reading, and it is seven decks.
- *Post hoc:* loop 3, shared in round 2 by four decks, has the same rotation set {8, 11, 16, 14} in both tables. Three
  of the four also pick loop 3 in round 1 or round 3 (5014: 3 3; 7033: 3 3 in rounds 2–3; 7002: 3 3 3). Decks 7031 and
  7002 both pick loop 7 in rounds 4 and 5. Each of these is within what T1 and T2 give by chance.
- *Post hoc:* the old v0.5 lead is absent: no weak deck picks loop 5 in round 5, and loop 5 appears twice among the 42
  picks (5017 in round 3, 7054 in round 6).

## 8. What follows

Per the registration, no lead is named, so nothing here is a basis for a new table, a change to one loop or a dealing
rule. What to do next is the owner's decision.
