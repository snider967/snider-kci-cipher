# E-025 pre-registration: held-out evaluation of the frozen v06d table

Drafted 2026-12-16; registered 2026-12-18, when the owner said to proceed with the draft. This file and the scripts were
committed and pushed before the run started, so the commit time is the registration time. Not to be edited after the run:
corrections go in a dated amendment at the end.

## Question

Does the frozen rotation table v06d (D-070, `docs/data/v06d-frozen.txt`, sha256 `e6e06e40…f7ea8e`) meet the v0.6
acceptance rule on keys and seeds it was never tuned on? The rule, as in E-023: *no sampled deck is cheaper than ChaCha20
when each deck takes its cheapest of several differentials.* (Supervisor point 3: freeze the revised table before
evaluating it "on a separate set of keys, seeds, and attack configurations". E-023 found v06c failing the rule.)

## What v06d was tuned on

The v06d search (D-067 to D-069) scored tables by this attack:

- Stage 1 (`tools/analysis/v06d_search.py`, commit 3a6ee2c): screen settings `pnbtopk 6 3 20 12 8`, `--seedx 1`,
  keys 6000–6015. 642 candidates tried.
- Stage 2 (`tools/analysis/v06d_confirm.py`, commit c6311f0): full settings `pnbtopk 6 3 24 12 8`, `--seedx 1`,
  keys 6000–6031, for five tables. v06d had the highest worst deck, 144.8.

So keys 6000–6031, seed 1 and the attack `pnbtopk 6 3 · 12 8` (8 differentials per deck) were used for tuning. Point 3
asks for "a separate set of keys, seeds, and attack configurations". How far each part of this test meets that:

- Keys: all separate. Keys 7000–7063 have never been run under any table.
- Seeds: all separate. The deck searches use seeds 2, 3 and 4, never run on v06d. The ChaCha20 reference keeps
  seeds 1–5, as in E-023: ChaCha20 was not tuned.
- Attack configuration: separate only in config C. Config A, the primary test, uses the tuning attack on purpose, so
  that it is the same test v06c failed in E-023. Config B changes the target (5 rounds), not the attack. Config C
  changes the attack: 16 differentials per deck instead of 8, a stronger search the table was never tuned against. Under v06d a key deals a different deck than under v06c or v0.5, because the
deal depends on the table (`deal_deck_table`).

Winner's curse: v06d is the best of five tables on the same 32 decks, and those five were the best of 642 on 16 of them.
Its tuning costs are therefore biased upwards, and the held-out costs are expected to be lower (prediction E25-3).

## Held-out set

| | Config A (primary) | Config B | Config C |
|---|---|---|---|
| Rounds R, forward rounds r | 6, 3 | 5, 3 | 6, 3 |
| Command | `kci_compare --table v06d --seedx S pnbtopk R 3 24 12 K LIST` | same | same |
| Differentials per deck (K) | 8 strongest, cheapest kept | 8 | 16 |
| Bias samples (logn), neutrality samples (logg) | 2^24, 2^12 | 2^24, 2^12 | 2^24, 2^12 |
| Decks | key indices 7000..7063 (64) | 7000..7031 (32) | 7000..7031 (32) |
| Searches per deck | 2 (`--seedx 2`, `--seedx 3`) | 1 (`--seedx 2`) | 1 (`--seedx 4`) |
| ChaCha20 reference | `pnbtopk ... chacha` at `--seedx 1..5`, rerun for this experiment | same | same, at K 16 |

Two searches per deck in config A, as in E-023: a deck's cost is the lower of the two, the harsher test. Each search's
result on its own is reported too (`a.search_s2_only`, `a.search_s3_only`). In E-023, 12 of 64 decks moved more than
3 bits between two searches, so a third search could lower some decks further: the two-search minimum is still only
an estimate of what this attack can do.

**Seen before registration:** nothing on keys 7000–7063 under any table. The ChaCha20 reference is rerun with the
registered binary, though E-023 measured it at these settings (141.1 at R 6, 136.1 at R 5).

Run order, so that an interrupted night still leaves the primary result: A ChaCha20, A decks search 1, B ChaCha20, B decks,
A decks search 2, C ChaCha20, C decks. About 12.5 h in all; config C is the last 3.5 h. The script refuses to start
with uncommitted changes under `tools/` or `tests/`. Script: `tools/analysis/run_e025.sh`, which first checks that the binary's v06d is the frozen record.
Outputs in this folder: `e025-a-chacha-s1..s5.txt`, `e025-a-s2.txt`, `e025-b-chacha-s1..s5.txt`, `e025-b-s2.txt`,
`e025-a-s3.txt`, `e025-c-chacha-s1..s5.txt`, `e025-c-s4.txt`. Machine: x86-64 under WSL, 8 threads.

## Analysis (fixed now)

Scorer: `tools/analysis/e025_score.py`, which applies E-023's rules (`e023_score.py`) to these blocks.

- A deck's cost in one search is its `topk ... min` line. In config A a deck's cost is the lower of its two searches.
  A deck with no measurable cost in any search is *unmeasurable*: counted as not below ChaCha20 and reported separately.
- The ChaCha20 reference for a configuration is the **median** of its five seeded costs. Results are also reported
  against the five-seed minimum and maximum.
- **Acceptance (primary, config A):** v06d passes if no held-out deck's cost is below the reference (strictly less, as
  printed to 0.1 bit), as in E-023.
- Uncertainty, reported alongside: for each deck below or within 1 bit of the reference, a 95% interval from the chosen
  candidate's confirm bias (`pnb_ci.py`, the E-022 method), and one-sided tests against the reference with a Holm
  correction over the decks tested.
- A pass on point estimates where some deck's 95% interval reaches the reference is reported as "pass on point
  estimates; N decks not distinguishable from the reference", with N.
- If no deck is below: the 95% upper bound on the fraction of decks below ChaCha20 under this attack is 1 − 0.05^(1/64)
  = 4.6%.
- Every cost is an estimate of the cost of one attack we ran: up to estimation error, an upper bound on the cheapest
  attack, never a lower bound on what any attacker could do. A pass means "no weaker deck found in this sample under
  these attacks", not "no weaker deck exists".

The bar is E-023's, so the two tables are judged alike. A 1-bit margin (9 of v06c's 64 decks were in that band) is
scored as prediction E25-4 rather than used as the bar.

## Predictions

| ID | Prediction |
|---|---|
| E25-1 | Config A: v06d passes, 0 of 64 decks below the reference. |
| E25-2 | Config A: ChaCha20 spread over the five seeds (max − min) ≤ 2.0 bits. |
| E25-3 | Config A: the cheapest held-out deck costs less than v06d's worst tuning deck, 144.8 (winner's curse). |
| E25-4 | Config A: the cheapest held-out deck costs at least the reference + 1 bit. |
| E25-5 | Config B: 0 of 32 decks below the config B reference. |
| E25-6 | Config A: fewer decks within 3 bits of the reference (cost < reference + 3) than v06c had in E-023, 15 of 64. |
| E25-7 | Config C (16 differentials per deck): 0 of 32 decks below the config C reference. |

## If it fails

The failure is reported with the decks, costs and intervals. v06d is not edited. Whether to retune again (a new table,
v06e, frozen before its own new held-out set) or to word the paper to the measured margin is the owner's decision.
