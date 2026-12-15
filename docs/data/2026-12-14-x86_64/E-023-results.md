# E-023 results: held-out evaluation of the frozen v06c table

> **Outline, written before any held-out result was read** (2026-12-14, while block a-s2 was still running). The
> sections, tables and scoring rules below are fixed. Every `[ ]` in sections 2–6 is filled from `e023_score.py`'s
> output and nothing else; the line it comes from is named (e.g. `a.reference`). Sections 1 and 8 are copied from the
> block files' headers and `topk ... min` lines and are descriptive only. The wording for both outcomes is chosen now; on filling in, the sentence that does not apply is
> deleted, and no new interpretation is added without marking it as post hoc.

Pre-registration: [E-023-preregistration.md](E-023-preregistration.md) (commit a8af978). Scoring script:
`tools/analysis/e023_score.py` (commit 8349015, written before the held-out results were read). Supervisor point 3.

## 1. What ran

| Block | File | Instances | Complete (`# done`) | Finished |
|---|---|---|---|---|
| A ChaCha20, seeds 1–5 | `e023-a-chacha-s1..s5.txt` | 1 each | [ ] | [ ] |
| A decks, search 1 | `e023-a-s1.txt` | 64 (5000–5063) | [ ] | [ ] |
| B ChaCha20, seeds 1–5 | `e023-b-chacha-s1..s5.txt` | 1 each | [ ] | [ ] |
| B decks | `e023-b-s1.txt` | 32 (5000–5031) | [ ] | [ ] |
| A decks, search 2 | `e023-a-s2.txt` | 64 (5000–5063) | [ ] | [ ] |

Run notes, to be stated as facts:

- The first attempt at block a-s1 was interrupted and the run restarted; the partial output is kept as
  `e023-a-s1.interrupted.txt` and is **not** used. Blocks that had already finished were skipped on the restart. [Time
  of interruption and cause: ]
- The script checks every file's parameters, seed and instance list against the registration and refuses an
  incomplete block. [Script exit status: ]
- Excluded as seen before registration: decks 4096 and 4097, and seed 0 for ChaCha20 at R 5 and R 6. [Confirm none
  appear in any registered file: ]
- Binary and commit stamped in each file's header: [ ]. Machine: x86-64 under WSL, 8 threads, gcc 15.2.

## 2. ChaCha20 reference

Lines `a.chacha`, `a.reference`, `b.chacha`, `b.reference`.

| Config | Seed 1 | Seed 2 | Seed 3 | Seed 4 | Seed 5 | Median (reference) | Min | Max | Spread |
|---|---|---|---|---|---|---|---|---|---|
| A (R 6, r 3) | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| B (R 5, r 3) | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |

For comparison only (not part of the analysis): the excluded seed-0 runs gave 141.3 (R 6) and 136.1 (R 5).

## 3. Config A (primary): 64 held-out decks at 6 rounds

- Decks: [ ]; measurable (in at least one search) [ ]; unmeasurable [ ] (`a.decks`).
- Measured deck cost (lower of the two searches): minimum [ ], median [ ], maximum [ ] (`a.measured_cost`).
- Decks below the reference: **[ ] of 64**. Below the five-seed minimum: [ ]. Below the five-seed maximum: [ ]
  (`a.below_reference`).
- Cheapest deck: [ ]; minus reference: [ ] bits (`a.cheapest`).

Decks below or within 1 bit of the reference (`a.near_reference`, `a.near`; empty if none):

| Deck | Search used | Costs in searches 1, 2 | Exact cost | 95% interval | p (one-sided) | Holm-adjusted p |
|---|---|---|---|---|---|---|
| [ ] | | | | | | |

The full per-deck table is in section 8 (descriptive).

**If 0 decks are below:** the 95% upper bound on the fraction of decks cheaper than ChaCha20 under this attack is
1 − 0.05^(1/n) = [ ] with n = 64 (`a.upper95_fraction_below`). This is a statement about this attack on
this sample, not a proof that no weaker deck exists.

**If one or more decks are below:** v06c fails the acceptance rule as registered. The decks, costs and intervals are
reported; v06c is not edited, and any retune is a new table (v06d) with its own new held-out set (D-062).

## 4. Search-to-search variation (config A)

- Decks measurable in both searches: [ ]; in only one: [ ] (`a.searches_measurable_both`).
- |search 1 − search 2|: median [ ], maximum [ ] bits; more than 3 bits: [ ] of [ ] (`a.search_move`).
- This spread, with the ChaCha20 seed spread in section 2, is the main uncertainty on any single cost.

## 5. Config B: 32 held-out decks at 5 rounds

- Measurable: [ ] of 32 (`b.decks`). Measured cost: minimum [ ], median [ ], maximum [ ] (`b.measured_cost`).
- Decks below the config B reference: **[ ] of 32** (`b.below_reference`). Cheapest: [ ] (`b.cheapest`). Within 1
  bit: [ ], with intervals and tests as in section 3 (`b.near`).
- Config B has one search per deck, so it is the weaker of the two checks.

## 6. Predictions and how they came out

| ID | Prediction (as registered) | Measured | Outcome |
|---|---|---|---|
| E23-1 | Config A: v06c passes, 0 of 64 decks below the reference. | [ ] | [met / missed] |
| E23-2 | Config A: ChaCha20 spread over the five seeds ≤ 2.0 bits. | [ ] | [met / missed] |
| E23-3 | Config A: ≥ 10% of decks measurable in both searches move by > 3 bits. | [ ] | [met / missed] |
| E23-4 | Config A: the cheapest held-out deck costs ≥ reference + 2 bits. | [ ] | [met / missed] |
| E23-5 | Config B: 0 of 32 decks below the config B reference. | [ ] | [met / missed] |

Outcomes are copied from the script's last five lines: PASS is written "met", FAIL "missed". A prediction whose block
is missing or refused is NOT SCORED.

## 7. What this does and does not show

Fixed now:

- Every cost is from an attack that was run, so it is an upper bound on the true cost of attacking that deck. A pass
  means no weaker deck was found in this sample under this attack (PNB with up to 8 differentials per deck, 3 forward
  rounds); it is not a lower bound and not a proof.
- The decks are a random sample of 64 key indices. They say nothing direct about the worst deck over all keys; the
  512-start worst case in the specification (§4.3) is a separate measure.
- Only the key-recovery attack measured here is covered. Bit puncturing (E-024) and multi-bit differential-linear
  attacks are not.
- Config A is the registered primary test. Config B and the uncertainty measures are secondary and are reported, not
  used to overturn the primary result.

Post hoc observations, if any, go here and are marked as such: [ ]

## 8. Appendix: all config A decks (descriptive)

Copied from each deck's `topk ... min` line in `e023-a-s1.txt` and `e023-a-s2.txt`, sorted by cost; not used in scoring.

| Deck | Search 1 | Search 2 | Cost | Below reference |
|---|---|---|---|---|
| [ ] | | | | |

## After filling in

- `docs/KCI-20-Evaluation.md`: add E23-1 to E23-5 to section 9, and a short held-out paragraph to section 5.2.
- The paper's acceptance claim is worded to the measured result (pass: with the upper bound; fail: with the decks).
- Lab notebook: an E-023 results entry; supervisor tracker: point 3.
- Rebuild the docs PDFs (`python3 -I tools/docs/build_pdf.py`).
