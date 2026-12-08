# Design-phase raw output, 2026-12-05 / 06 (v0.3 → v0.5 rotation table)

Raw output of the runs behind the rotation table in specification section 4 and the v0.5 choice. Each file starts with the command,
tool version and machine (WSL Ubuntu, 8 threads, AVX2). Files are kept as produced, including incomplete runs, which say so in their
first line. "D-034" and "D-035" are the project's internal names for the two retune rules tried after v0.4 (D-034: keep ρ3 = 16 when
retuning loop 4; D-035: ρ1 = 8 and ρ3 = 16 in every loop, which became v0.5).

| Files | Tool | What they show |
|---|---|---|
| `rotsearch-14.txt`, `rotsearch-14-tol110.txt`, `rotsearch-v03-starts-16.txt`, `rotsearch-verify-16.txt` | `tools/analysis/kci_rotsearch.c` | v0.3/v0.4 search and check against ChaCha20's 3-round bias bar |
| `rotsearch-retune-d034.txt`, `rotsearch-retune-d035.txt` | `kci_rotsearch retune`, `retune2` | the two retunes; D-035 gives the v0.5 table |
| `rotsearch-verify-d035.txt`, `v05-rotsearch-verify-14.txt` | `kci_rotsearch verify-d035`, `verify` | 4-round bias check of the v0.5 table, v0.4 alongside |
| `trails-1r-*`, `trails-2r-*`, `trails-3r-*`, `trails-4r-*` | `tools/analysis/kci_trails.py` (pysat, CaDiCaL) | SAT minimum trail weights; `trails-3r-d035-all512-{diff,lin}.txt` are all 512 three-loop starts of the v0.5 table (12 differential, 6 linear). `*-partial.txt` hit the time limit and give lower bounds only |
| `trails-3r-loop4-candidates.txt`, `bias-3r-loop4-candidates.txt`, `trails-3r-full-loop4-starts.txt`, `trails-3r-retune-*`, `trails-3r-rho1-switch.txt` | `kci_trails.py`, `kci_rotsearch` | why v0.4's loop 4 was weak and why ρ1 = 8 in the middle round matters |
| `diffbias-*.txt`, `v04-diffbias-18.txt`, `v05-diffbias-18.txt` | `tools/analysis/kci_diffbias.c` | single-bit differential bias by round count, ChaCha20 alongside: biased at 2–3 rounds, none detected from 4 rounds on |
| `deckstats-24.txt`, `v04-deckstats-22.txt`, `v05-deckstats-22.txt` | `tools/analysis/kci_deckstats.c` | deck distribution (uniform; related-key decks independent) |
| `v05-bench-vs-v04.txt` | `kci bench` | v0.5 vs v0.4 speed, alternated runs |

This is evidence, not proof: the bias runs are sampled, and the trail bounds cover the deck starts and round counts stated in each file.
