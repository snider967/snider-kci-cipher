# E-023 pre-registration: held-out evaluation of the frozen v06c table

Written 2026-12-14, before any registered run. Committed and pushed before the run starts, so the commit time is the
registration time. Not to be edited after the run: corrections go in a dated amendment at the end.

## Question

Does the frozen v0.6 rotation table v06c (D-062, `docs/data/v06c-frozen.txt`) meet the v0.6 acceptance rule on keys,
seeds and attack configurations it was never tuned or tested on? The rule, in the paper's wording: *no sampled deck is
cheaper than ChaCha20 when each deck takes its cheapest of several differentials.* (Supervisor point 3.)

## What v06c was tuned on

`kci_rotsearch retune3` (2026-12-10, `docs/data/2026-12-10-design/retune3.txt`) chose each loop's rotation set by the
3-round forward bias over all 512 pick starts and a backward-diffusion proxy over all 512 triples. It used no keys, no
dealt decks and no PNB attack. The v0.5 PNB studies (E-012, E-013, E-021, E-022) used deck indices 0..255 under the
v0.5 table. So every PNB measurement of v06c below is new; the deck indices are also new.

## Held-out set

| | Config A (primary) | Config B |
|---|---|---|
| Rounds R, forward rounds r | 6, 3 | 5, 3 |
| Command | `kci_compare --table v06c --seedx S pnbtopk R 3 24 12 8 LIST` | same |
| Differentials per deck (K) | 8 strongest, cheapest kept | 8 |
| Bias samples (logn), neutrality samples (logg) | 2^24, 2^12 | 2^24, 2^12 |
| Decks | key indices 5000..5063 (64) | 5000..5031 (32) |
| Searches per deck | 2 (`--seedx 1`, `--seedx 2`) | 1 (`--seedx 1`) |
| ChaCha20 reference | `pnbtopk ... chacha` at `--seedx 1..5` | same |

`--seedx S` (added for this experiment) XORs `S << 40` into every search and sweep seed, as `pnbrepeat` does; without
it the output is byte-identical to before (checked against the previous binary for v05, v06c and no flag).

**Seen before registration (excluded from the registered set):** while timing the run, deck 4096 under v06c at R 6
(cost 183.9), deck 4097 (output discarded unread), ChaCha20 at R 6 with seed 0 (141.3) and ChaCha20 at R 5 with seed 0
(136.1). Neither seed 0 nor decks 4096/4097 enter the analysis.

Run order (so that an interrupted night still leaves the primary result): A ChaCha20, A decks search 1, B ChaCha20,
B decks, A decks search 2. Script: `tools/analysis/run_e023.sh`. Outputs in this folder:
`e023-a-chacha-s1..s5.txt`, `e023-a-s1.txt`, `e023-b-chacha-s1..s5.txt`, `e023-b-s1.txt`, `e023-a-s2.txt`. Machine: x86-64 under WSL, 8 threads, gcc 15.2.

## Analysis (fixed now)

- A deck's cost in one search is its `topk ... min` line (cheapest confirmed cost over its 8 differentials). In config A
  a deck's cost is the lower of its two searches. A deck with no measurable cost in any search is *unmeasurable*:
  counted as not below ChaCha20 and reported separately.
- The ChaCha20 reference for a configuration is the **median** of its five seeded `topk chacha min` costs. Results are
  also reported against the five-seed minimum and maximum.
- **Acceptance (primary, config A):** v06c passes if no held-out deck's cost is below the reference.
- Uncertainty, reported alongside: for each deck below or within 1 bit of the reference, a 95% interval from the
  chosen candidate's confirm bias (the E-022 method, `tools/analysis/pnb_ci.py`), and one-sided tests against the
  reference with a Holm correction over the decks tested. The spread across searches (ChaCha20 max − min over five
  seeds; per-deck |search 1 − search 2|) is reported as the main uncertainty.
- If no deck is below: the 95% upper bound on the fraction of decks below ChaCha20 under this attack is
  1 − 0.05^(1/n) (4.6% for n = 64). Under v0.5's tail rate (41 of 256, 16%) the chance of seeing 0 of 64 is about 1e-5,
  so the test can tell the two apart.
- Every cost is the cost of an attack we ran, an upper bound on the true attack cost, never a lower bound. A pass means
  "no weaker deck found in this sample under this attack", not "no weaker deck exists".

## Predictions

| ID | Prediction |
|---|---|
| E23-1 | Config A: v06c passes, 0 of 64 decks below the reference. |
| E23-2 | Config A: ChaCha20 spread over the five seeds (max − min) ≤ 2.0 bits. |
| E23-3 | Config A: at least 10% of the decks measurable in both searches move by more than 3 bits between searches. |
| E23-4 | Config A: the cheapest held-out deck costs at least the reference + 2 bits. |
| E23-5 | Config B: 0 of 32 decks below the config B reference. |

## If it fails

The failure is reported with the decks, costs and intervals. v06c is not edited. A retune is a new table, v06d, frozen
before its own new held-out set (D-062).
