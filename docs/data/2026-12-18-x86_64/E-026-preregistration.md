# E-026 pre-registration: what the decks below ChaCha20 have in common

Drafted 2026-12-18 and accepted by the owner as written the same day. This file, the script and its tests were
committed and pushed before any `picks` line of keys 5000–5063 or 7000–7063 was read, so the commit time is the
registration time. Not to be edited after the look: corrections go in a dated amendment at the end.

Between the accepted draft and this registration, three things the draft left open were fixed, all before any pick
was read: how T6's p-values are computed, the exact scoring rules of E26-3 and E26-4, and the output file's name.

## Question

Seven held-out decks cost less than the ChaCha20 reference at 6 rounds: 5060, 5017 and 5014 under v06c (E-023), and
7033, 7054, 7031 and 7002 under v06d (E-025). Do they share loop picks, and which half of the attack makes them cheap:
the forward rounds 1–3 or the inverted rounds 4–6?

This is a look at data that already exists. Nothing new is run.

## Data

| | v06c (E-023) | v06d (E-025) |
|---|---|---|
| Folder | `docs/data/2026-12-14-x86_64/` | `docs/data/2026-12-16-x86_64/` |
| Config A blocks (6 rounds, 8 differentials) | `e023-a-s1.txt`, `e023-a-s2.txt` | `e025-a-s2.txt`, `e025-a-s3.txt` |
| Keys | 5000–5063 | 7000–7063 |
| ChaCha20 reference | 141.1 | 141.1 |

Each deck block holds, per deck: one `deck NAME picks p1 … p6` line (the first six picks; later picks do not enter a
6-round attack), per candidate differential a `sweep NAME_cK … id … od … eps_d …` line and a
`sweep NAME_cK best pnbs N log2_time T confirm_eps E confirm_log2_time C` line, and one
`topk NAME min COST cand K id … od …` line (COST is the lowest `confirm_log2_time` over the candidates).
`e023-a-s1.interrupted.txt` is not used, as in E-023. Configs B and C are not used.

A deck's cost is the one the registered scorers gave it: the lower of its two searches.

## Seen before registration

- Every deck's cost, and which decks are below the reference (both results notes).
- That each v06d weak deck reaches its low cost through a different differential in each search (E-025 note, post hoc).
- **Not seen:** any `picks` line for keys 5000–5063 or 7000–7063. Both results notes say the picks were not examined,
  and the session that drafted this did not open a deck block. The picks are in committed files, so this is a statement
  of what was done, not a technical barrier.
- Leads from the v0.5 table, all post hoc there: loop 5 picked in round 5 by 13 of 41 weak decks (E-013; E-021's C2
  met for one prefix and missed for the other); deck start 5 0 5 below ChaCha20 for 467 of 512 backward triples
  (E-021 Part C); worst backward triple (5, 5, 5) (E-022). Loop 5's rotation set has changed since v0.5.
- v06c and v06d differ in loops 1, 2 and 7 only. A pick of one of those loops is not the same rotation set in the two
  tables.

## Sets

- **Weak set (primary):** the 7 decks named above.
- **Weak set without 5014:** 6 decks. Deck 5014's interval covers the reference, so every count is also given without it.
- **Near set:** every deck the two results notes list as below or within 1 bit of the reference (9 under v06c,
  7 under v06d: 16 decks).
- **All decks:** 64 per table.

## Analysis (fixed now)

Script: `tools/analysis/e026_picks.py`, written and tested on made-up blocks only
(`tests/analysis/test_e026_picks.py`) and committed with this file. It reads the blocks through the E-023 scorer's
checks, and stops if a deck's `picks` line differs between its two searches or if the blocks do not give exactly the
weak set and near-set sizes named here. Its unedited output goes to `e026-picks.txt` in this folder.

Positions are rounds 1–6. Rounds 1–3 are the forward half, rounds 4–6 the backward half.

| ID | Statistic | On | Role |
|---|---|---|---|
| T1 | Largest number of decks that share one loop at one position (48 cells) | weak set | **primary** |
| T2 | Largest number of decks that share one pair of loops at adjacent positions (5 × 64 cells) | weak set | secondary |
| T3 | Total repeated picks: for each deck, 6 minus the number of different loops, summed | weak set | secondary |
| T4 | Count of the commonest loop among all picks of the set, any position | weak set | secondary |
| T5 | T1 to T4 again | near set; weak set without 5014 | secondary |
| T6 | Kruskal–Wallis test of cost across the 8 loops, per position and per table (12 tests, Holm) | all decks | secondary |
| D1 | For each weak deck's chosen differential: forward bias, neutral-bit count and backward bias (`confirm_eps / eps_d`), beside the ChaCha20 reference candidate's (median seed) | weak set | descriptive |

T1 to T5 are judged against chance for decks with uniform, independent picks (the evaluation report found the loops
evenly used at every position). Only T1 is the registered test. T2 to T6 are reported with their chance levels and
labelled secondary, with no claim of a family-wide error rate. The full pick table of the 7 weak decks is printed.

T6's p-values come from 50,000 random relabellings of the decks with a fixed seed, not from the chi-square
approximation: each loop has only about 8 decks at a position. Holm is taken over all 12 tests together.

## Chance levels (computed before any pick was read)

200,000 simulated sets of uniform decks; no experiment file was read. The script recomputes these with a fixed seed.

| Statistic | 7 decks | 6 decks | 16 decks |
|---|---|---|---|
| T1 shared single pick: smallest count with p < 0.05 | 5 (p 0.024) | 5 (p 0.008) | 8 (p 0.015) |
| T2 shared adjacent pair | 3 (p 0.039) | 3 (p 0.022) | 4 (p 0.029) |
| T3 total repeated picks (chance mean 1.59 per deck) | 16 (p 0.021) | 14 (p 0.024) | 32 (p 0.032) |
| T4 commonest loop | 12 of 42 (p 0.033) | 11 of 36 (p 0.028) | 22 of 96 (p 0.026) |

So T1 can only detect a strong pattern: five of the seven weak decks picking the same loop in the same round. Four of
seven happens by chance about one time in four (p 0.26).

## Predictions (drafted by Claude; the owner may change them before registration)

| ID | Prediction |
|---|---|
| E26-1 | T1 is not significant: no loop is shared at one position by 5 or more of the 7 weak decks. |
| E26-2 | The v0.5 lead is gone: at most 2 of the 7 weak decks pick loop 5 in round 5 (3 or more has chance 0.046). |
| E26-3 | The weak decks lose in the backward half: for at least 6 of 7, the chosen differential has a forward bias no larger than the ChaCha20 reference candidate's and a neutral-bit count above it. |
| E26-4 | T6: at least one position has a significant loop effect on cost after Holm in at least one table, and it is a backward position (round 4, 5 or 6). |

Scoring. E26-1 is met if T1 on the weak set is at most 4. E26-3 compares the forward bias in absolute value, as
printed to five decimals, and a deck with a missing value does not count towards the 6. E26-4 is met if some backward
position has a Holm-adjusted p below 0.05 in either table, whatever the forward positions show; it is missed if none
does.

## What a result means

- T1 significant: a **lead**, not a finding. It names a pick that a v06e, a change to one loop or a dealing rule could
  be designed against, and it is tested first on fresh keys under its own pre-registration (decks dealt with and
  without the pick, costs predicted in advance).
- T1 not significant: reported as "no shared pick found; this look could only have detected one shared by 5 of 7".
  It does not show that the weak decks have nothing in common.
- E26-3 met: the cause is to be looked for in rounds 4–6. Missed: in rounds 1–3, or in neither half alone.
- Any secondary result is a lead of lower standing, to be named as secondary wherever it is cited.
- Whatever the outcome, v06c and v06d are not edited, and keys 5000–5063 and 7000–7063 are spent: no table or rule
  built from this look may be evaluated on them.

## Not in this experiment

- No new attack run. A replay arm (each weak deck with its forward or its backward half swapped for random picks, to
  see which half carries the weakness) needs `pnbtopk` to take picks instead of key indices and about 6 to 12 hours of
  machine time. The owner chose not to add it now; it would be its own registration.
- Bit puncturing (E-024) and multi-bit differential-linear attacks.
