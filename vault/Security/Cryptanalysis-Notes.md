# Cryptanalysis Notes

Back to [[00-Index]]

Owner chose a redesign (D-007/D-009): **every weakness below is a requirement for the new design to fix**, see [[KCI-Primitive-Design]].
This is a hobby cipher and should not protect real data in its current form.

## v1
- **Repeating-key XOR.** Every block is XORed with the same `h/8`-byte key ("ECB" with XOR has no diffusion). Equal
  plaintext blocks give equal ciphertext blocks. One known-plaintext block reveals the block key, and that decrypts
  everything under the same password.
- **Small effective keyspace.** gen_key is a degree ≤ 3 polynomial in n with tiny coefficients, picked by
  (s, 5 bools). Many inputs collide after `mod (2^128−1)`. The final SHA-256 hides structure but adds no entropy.
- In practice security comes down to SHA-256(password) → block key. The KCI step is a deterministic remap.

## v2
- **First keystream block is invertible.** For a 64-bit key, n < 2⁵⁶, so `R ≈ c₂·n² + c₁·n + 2` stays < 2¹²⁸ with **no
  modular reduction**. Given 16 bytes of known plaintext, try the 8 values of s and 32 bool combinations, solve the
  integer quadratic for n, and the key is recovered almost instantly.
- **Deterministic chain** with no nonce/IV: the same key always gives the same keystream (two-time-pad risk).
- **Degenerate cycles** (see [[Known-Issues-and-Quirks]] #2).
- `dec` needs the keystream, so the real secret is as long as the message (one-time-pad key handling, without OTP security).

## If a redesign is wanted (ideas, not decisions)
- Use the KCI step only as a creative KDF component, then key a vetted stream cipher (ChaCha20) or a counter-mode
  construction with a nonce.
- At minimum, add a nonce and counter mode so blocks can be computed in parallel and keystreams are never reused.

## KCI-20 v0.2 (Session 02)
- **Mode downgrade (file format v1):** raw and AEAD modes share their keystream and ciphertext (D-021), so flipping the header mode byte
  turns an AEAD file into a raw file, which has no check. **Fixed in v0.3** by mode domain separation (D-024), and the CLI still requires an
  explicit `--raw` (D-023). Tested both ways: a downgraded file decrypts to garbage, and an upgraded one fails authentication. See [[KCI-Primitive-Design]] §5.
- No cryptanalysis of the KCI-20 permutation yet; see the roadmap in [[KCI-Primitive-Design]] §12.

## KCI-20 v0.3: first empirical analysis (Session 02, 2026-11-27, spec §12 items 1–3)
Tools: `tools/analysis/kci_diffbias.c` and `tools/analysis/kci_deckstats.c` (`make analysis`), run against the real C core. Every
run is deterministic. Raw output is in `vault/Security/results/`. **This is evidence, not proof**, and it is not a substitute for the SAT/MILP trail bounds.

### Single-bit differential bias through reduced rounds (§12 items 1 and 2)
Method (Aumasson et al., FSE 2008, the test behind the Salsa/ChaCha PNB attacks): flip one counter or nonce bit (128 attacker-controlled bits),
run r rounds of the permutation without feed-forward, random key words every sample, and measure eps = 2·Pr[output-bit difference] − 1 for all
512 output bits. "Biased" means max |eps| is above 6/√N; noise alone stays below about 4.6/√N.

| Schedule | 3 rounds, max \|eps\| (N = 2²⁰) | 4 rounds |
|---|---|---|
| ChaCha rotations {16,12,8,7} (baseline) | 0.198 | clean (≤ 0.0041 at 2²⁰; ≤ 0.0021 at 2²²) |
| loop 0 ×20 {24,4,8,13} | **0.546** | clean (≤ 0.0018 at 2²²) |
| loop 1 ×20 {8,11,16,25} | 0.123 | clean |
| loop 2 ×20 {8,5,16,10} | 0.051 | clean |
| loop 3 ×20 {16,3,24,31} | 0.124 | clean |
| loop 4 ×20 {8,29,24,10} | **0.357** | clean |
| loop 5 ×20 {24,25,16,18} | 0.205 | clean |
| loop 6 ×20 {16,21,24,30} | 0.071 | clean |
| loop 7 ×20 {8,22,16,27} | 0.220 | clean |
| all 64 alternating pairs (s, t, s, t, …) | biased | clean at 4 for every pair (screening, 16 input bits) |
| 400 random decks from the real key setup | biased in most | clean at 4 for all 400 (screening) |
| worst of those decks (4,4,7,2,3,…) | **0.654** | clean (≤ 0.0022 at 2²²) |

Findings:
1. **Rounds to randomness: the same as ChaCha.** Every schedule tested, including the worst decks, shows no single-bit bias after 4 rounds,
   which is also where ChaCha's rotations stop showing one at this precision. By this measure, 20 rounds leave KCI-20 the same nominal
   margin as ChaCha20. That is not a security level: the best published ChaCha attacks reach 7 rounds with multi-bit differences, linear
   combinations and probabilistic neutral bits, none of which this tool tries.
2. **The 3-round bias varies 10× between loops** (0.05 to 0.55, ChaCha 0.20), and it is set by the first three loops of the deck. Loops 0
   and 4 are the weakest; with a bad start (4, 4, 7) a deck reaches 0.65, about 3.3× ChaCha's. A larger 3-round bias is the starting point
   of the 6- and 7-round PNB attacks on ChaCha, so keys with such decks are likely somewhat easier to attack at reduced rounds. The attacker
   does not know the deck (3 secret bits per round), which works against them, but that has not been quantified.
3. **Improvement within the core principles (proposal, Q20):** keep the 8 key-selected loops and the structure, and re-run the rotation search
   with a real filter: 3-round max single-bit bias no worse than ChaCha's (≤ 0.20). That would replace loops 0 and 4 (and maybe 5 and 7, which
   are level with ChaCha). It is a spec change (v0.4) with new KATs, so it waits for the owner.

### Deck statistics and related keys (§12 items 2 and 3), 2²⁴ random keys
- **Uniform:** every position and every adjacent pair of positions is uniform over the loops (largest chi-square z = 2.37 and 1.91).
- **Weak-looking decks occur at the ideal rate:** long runs of one loop and decks with few distinct loops match a uniform source exactly
  (for example, a run of ≥ 7 equal loops: 754 observed against 799 expected in 2²⁴ keys). The longest run seen was 9. Since the run tests above found
  no deck that needs more than 4 rounds, **no deck constraint is needed** on this evidence.
- **Related keys:** flipping one key bit leaves 2.5002 of the 20 deck positions equal on average (independent decks: 2.5), the worst of the 256 key bits
  has z = 2.58, the histogram matches Binomial(20, 1/8), and none of 67 million flips kept the deck. The setup block makes decks of
  related keys look independent.
- **Structured keys** (zero, all-ones, every single-bit key, every repeated-byte key, 00 01 … 1f): decks look random (loop-count z = 0.76).
- **Full block under related keys:** flipping one key bit gives no measurable bias in any output bit (max |eps| 0.0169, noise level 0.019; 2¹⁶ keys per bit).

### Not done yet
- SAT/MILP differential and linear **trail bounds** (§12 item 1 proper): needs a solver (none installed; a PyPI install is free under D-025 but needs the owner's OK).
- Multi-bit input differences, linear correlations, PNB attack estimates for 6–7 rounds.
- PractRand / TestU01 on the keystream (§12 item 4).

### v0.4: rotation search over all deck starts (Q20, adopted as D-027)
- Key observation: the 3-round bias depends only on the first three loops, so the 512 starts (s0, s1, s2) cover all 8²⁰ decks for this statistic.
- v0.3 at N = 2¹⁶: **58 of 512 starts** weaker than ChaCha (0.203); worst (3, 3, 7) = 0.683. Every loop is in at least one weak start.
- `tools/analysis/kci_rotsearch.c` searches for a table where every start is no weaker than ChaCha (details in [[KCI-Primitive-Design]] §13).
  Result: 6 loops retuned, loops 1 and 2 kept. At N = 2¹⁶: 2 of 512 starts above ChaCha, at 1.02× (noise level); worst 0.208. 4 rounds stay clean.
- Raw output: `vault/Security/results/rotsearch-*.txt`.
- **Adopted as v0.4 (D-027)** and re-measured on the implemented library: worst random deck at 3 rounds 0.201 (v0.3 0.654, ChaCha 0.197), all schedules clean at
  4 rounds, deck statistics unchanged (uniform, related-key decks independent). Output: `vault/Security/results/v04-*.txt`.

## Differential trail bounds, SAT (Session 03, 2026-12-05; spec §12 item 1, D-026, D-032)
Tool: `tools/analysis/kci_trails.py` (pysat 1.9.dev25, CaDiCaL 1.9.5, project `.venv`). Run from the repo root:
`.venv/bin/python -I tools/analysis/kci_trails.py selftest | best ROUNDS DECK | table ROUNDS [DECK ...]`.

**Model.** XOR differences through the permutation (no feed-forward); modular additions by Lipmaa–Moriai, XOR and rotations exact,
round constants drop out. Additions are treated as independent (the usual Markov assumption), so a weight is a model value, and the
tool samples the real rounds (`kci_ref.perm`) to check trails light enough to sample. Two input settings: `full` (any nonzero
difference in the state; the usual permutation bound) and `nonce` (difference only in S12–S15, what an attacker controls).

**Validation (verified).** `selftest`: the addition encoding matches exhaustive DP for every (α, β, γ) on 3-, 4- and 5-bit words
(0 mismatches of 37 376); every 1- and 2-round optimal trail (ChaCha and all 8 loops) occurs on the real rounds at the predicted rate.
No published table of provably optimal ChaCha trail weights was found to compare against (search 2026-12-05; published ChaCha trail
work found is greedy, not optimal).

**Results** (raw output: `vault/Security/results/trails-*.txt`):

| Setting | ChaCha | v0.4 loops (each loop on every round) |
|---|---|---|
| 1 round, nonce input | 3 | all 3 (sampled ok) |
| 3 rounds, full input | 12 (6, 0, 6) | loops 0, 1, 2, 3, 5, 6, 7: 12 · **loop 4: 10 (5, 0, 5)**, sampled 0.00112 vs 2⁻¹⁰ = 0.00098 |
| 4 rounds, full input | ≥ 18 (1000 s) | incomplete: loops 0–2 ≥ 18, loops 3–6 ≥ 19, loop 7 ≥ 21 (lower bounds only; no trail found) |
| 2 rounds, nonce input | ≥ 28 (alone, 1500 s, no trail found) | incomplete: ≥ 7 … ≥ 11 after 15 min with 9 runs in parallel; loop 7 alone reached ≥ 26 in 280 s, and ≥ 28 in 1500 s with Matsui bounds (no trail found) |

**Reading.**
- Loops 3 and 7 (the small ρ4 = 2 and 1, flagged in §13) are **not** weaker than ChaCha in these bounds.
- **Loop 4 (KCI, Trawler ×2, Myr, Mox; ρ = 8, 14, 24, 17) is the only one below ChaCha**: its best 3-round trail is 4× more likely. This
  is the free-input setting and only for decks that play loop 4 three rounds running; it is a margin note, not a break. Put to the
  owner with MtG-based options (D-032).
- The nonce-only 2-round search is too slow with a plain cardinality bound. Next: Matsui-style per-round bounds (Sun et al. 2021),
  fewer parallel runs, and mixed 3-loop starts.

### Follow-up (same session): loop 4 in mixed starts, and linear trails
**Loop 4 in mixed 3-loop starts** (D-033; all 22 starts with loop 4 at least twice, full input; `results/trails-3r-full-loop4-starts.txt`):
- Weight **10** whenever loop 4 is played on rounds 0 and 2 (the two column rounds of the start), whatever the middle loop is, except loop 0
  in the middle (11). Also (0, 4, 4) gives 10: loop 0 in a column round can also be the light end of a trail.
- Every other start with loop 4 twice gives **11**. ChaCha is 12.
- So the light trail is a property of loop 4 in a **column round**: its best trails cost 5 there instead of 6. In a random deck a given
  3-round window has loop 4 on both column rounds with probability 1/64.

**Linear trails** (`--kind lin`, Wallen's rule; selftest: 0 mismatches against exhaustive correlations on 3- and 4-bit words; 2-round
trails of ChaCha and loops 3, 4, 7 sampled ok; `results/trails-3r-lin.txt`):
- 3 rounds, full input mask: ChaCha and **every** v0.4 loop have weight 6 (|correlation| 2⁻⁶). Loop 4's trail sampled at |cor| 0.021 over
  2²⁰ (model 0.0156; the hull adds a little).
- So loop 4's weakness is differential only; linearly it matches ChaCha.

**Why loop 4: the byte rotations.** Loop 4's rotation search sequence (candidates 26–36; `results/trails-3r-loop4-candidates.txt`) splits cleanly:
every set whose byte rotations are **ρ1, ρ3 = 8 and 24** (either order) has a 3-round weight of **10**; every set that includes **16** has **12**
(ChaCha's value). Loop 4 (8, 14, 24, 17) is the only v0.4 loop without a 16 among ρ1/ρ3, which explains the finding. Candidates 28–30 and
33–35 include 16 and reach 12, but none has been checked against the v0.4 3-round bias criterion (`kci_rotsearch`), so none is proposed yet.

**Bias check of those candidates** (`results/bias-3r-loop4-candidates.txt`; the v0.4 table with only loop 4 swapped, all 512 starts at
N = 2¹⁴ against ChaCha's 0.2072): **none passes strictly**. Starts over the bar: 27: 37 · 28: 57 · **29 (8, 10, 16, 1): 1** (start (5,4,2),
0.2124, 2.5 % over, inside sampling noise) · 30: 20 · 31: 2 · 32: 6 · 33: 61 · 34: 11 · 35: 5 · 36: 9.
- Candidate 29 is the only one that is both at ChaCha's trail weight (12) and essentially at the bias bar. It fails the strict rule by one start.
- The comparison is not fully fair to the candidates: the real search picked loops 5–7 *with* v0.4 loop 4 in place, so swapping loop 4
  alone can break starts that a re-search of loops 4–7 would avoid. A real retune means re-running the search from loop 4 with an extra rule.
- So the two criteria pull apart: the search's bias rule accepted loop 4 = candidate 26, and the trail rule would have rejected it.
  Whether to add a trail rule (or "ρ1/ρ3 must include 16") to the search is a design choice for the owner (D-033).

### D-034 retune, and the ρ1 switch (same session)
**Retune** (owner: 16 rule, D-034; `results/rotsearch-retune-d034.txt`): `kci_rotsearch retune 14` gives loop 4 = (8, 10, 16, 1), loop 5 = (8, 3, 16, 30),
loops 0–3, 6, 7 kept; 0 of 512 starts above ChaCha's 3-round bias. New loops 4 and 5: weight 12 (differential) and 6 (linear) alone and in every
(L, m, L) start except m = 0 (`results/trails-3r-retune-loops45.txt`). Not adopted into the spec yet.

**New finding, already in v0.4: the ρ1 switch** (`results/trails-3r-retune-mid0.txt`, `results/trails-3r-rho1-switch.txt`):
- Every start (x, 0, y) with x ≠ 0 has a 3-round trail of weight **10**; (0, 0, y) has 12. Loops 1–3, 6, 7 are unchanged by the retune, so v0.4 had this.
- Cause (synthetic middle sets): weight 10 exactly when round 0 has **ρ1 = 8** and round 1 has **ρ1 = 16**; ρ2–ρ4 do not matter. ChaCha → loop 0
  is 12 (both 16). The reverse switch (loop 0 first, a ρ1 = 8 loop next) gives **11**. Sampled: (1, 0, 1) at 0.000965 vs 2⁻¹⁰.
- Loop 0 (KCI, Trawler, Myr Retriever ×2, Mox Opal; (16, 3, 24, 27)) is the only loop with ρ1 = 16. In a random deck about 7 of 64 three-round
  windows give 10 and 7 of 64 give 11 — more often than the old loop 4 case (1 of 64). Margin note, not a break (2² at 3 rounds).
- Options go to the owner (MtG-framed): keep; retune loop 0 with "ρ1 = 8 for every loop"; change the combo.

### D-035 retune: ρ1 = 8 for every loop (same session, night of 2026-12-05/06)
**Search** (owner: D-035; `results/rotsearch-retune-d035.txt`, `kci_rotsearch retune2 14`): loop 0 → (8, 13, 16, 14), its first candidate meeting
the rules; loops 1–7 keep their D-034 sets. Every loop is now (8, ρ2, 16, ρ4). 0 of 512 starts above ChaCha's 3-round bias (worst (5,0,5) 0.2009
vs 0.2072); 441 starts under 0.1 (D-034 table: 387).

**All 512 three-loop starts, trails** (`results/trails-3r-d035-all512-{diff,lin}.txt`): differential **12** for every start, linear **6** for every
start — ChaCha's values everywhere, no start lighter. (v0.4 had starts at 10 and 11: loop 4 on the column rounds, and the ρ1 switch.)

**4-round bias** (`results/rotsearch-verify-d035.txt`, `verify-d035 14` with `verify 14` on the same machine): worst 3-round start (5,0,5) at 4 rounds,
N = 2²⁰: 0.0040 (ChaCha 0.0041, noise threshold 0.0059; v0.4's worst start 0.0045). Constant decks at 4 rounds: 0.031–0.036 for every loop
(ChaCha 0.0336, threshold 0.0469); loop 0 drops from 0.0389 (v0.4) to 0.0352. All at noise level.

**Overnight trail bounds, D-035 constant decks** (`results/trails-4r-full-d035.txt`, `trails-4r-lin-d035.txt`, `trails-2r-nonce-d035.txt`; three runs
sharing 8 threads, every case hit its time limit, so these are proven **lower bounds only**, no trail found):

| Setting (time per case) | ChaCha | D-035 loops 0–7 |
|---|---|---|
| 4 rounds, full input, differential (2.5 h) | ≥ 25 | ≥ 24 (loops 1, 4, 7), ≥ 25 (others) |
| 4 rounds, full input, linear (1.5 h) | ≥ 16 | ≥ 15 (loops 0, 1, 2, 6), ≥ 16 (others) |
| 2 rounds, nonce input, differential (2.5 h) | ≥ 34 | ≥ 34 … ≥ 36 |

A one-point gap at a time limit says how far the solver got, not that a loop is weaker; nothing here shows a D-035 loop below ChaCha. The
optimum at 4 rounds (and 2-round nonce-only) stays open; it needs a faster model (e.g. per-round bounds or a dedicated search), not more time.

## Confirmed on the implemented v0.5 (2026-12-06, D-036; compiled table, branch `v05-rotation-table`)
Re-runs of the Session 02/03 tools against the C library built with the v0.5 table (`results/v05-*.txt`):
- **Rotation verify** (`v05-rotsearch-verify-14.txt`, `kci_rotsearch verify 14`): identical to the D-035 candidate run — 0 of 512 starts above ChaCha's
  3-round bias (worst (5,0,5) 0.2009 vs 0.2072), worst start at 4 rounds 0.0040 (ChaCha 0.0041), constant decks at 4 rounds 0.031–0.036 (ChaCha 0.0336).
- **Single-bit differential bias, N = 2¹⁸** (`v05-diffbias-18.txt`; v0.4 in `v04-diffbias-18.txt`): every constant deck, alternating pair and random
  deck is at noise level from round 4, as in v0.4. Round 3 improves where the table changed: loop 0 constant deck 0.2026 → **0.1302**, loop 4
  0.1306 → 0.1415 (both below ChaCha's 0.1973), loop 5 0.0818 → 0.0978. Random decks from real keys: clean at round 3 in **108 of 400** (v0.4: 46);
  worst random deck at round 3 0.1269 (v0.4: 0.2011).
- **Deck statistics, 2²² keys** (`v05-deckstats-22.txt`): uniform (largest z 1.69 / 2.06); related keys mean 2.5005 equal positions (ideal 2.5),
  worst key bit z = −3.17 over 256 bits (inside the |z| < ~3.5 expected for the maximum of 256); no identical decks after a 1-bit key change; full-block
  related-key max |eps| 0.0343 under the 0.0383 noise level. Same picture as v0.4.
- **Speed** (`v05-bench-vs-v04.txt`): AEAD 1 292–1 333 MB/s vs v0.4 1 330–1 341 on alternating runs, within noise.
Nothing new to decide: v0.5 behaves as measured before adoption.
