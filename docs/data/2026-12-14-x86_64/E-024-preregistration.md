# E-024 pre-registration: bit-puncturing key recovery on v06c

Written 2026-12-14 and approved by the owner as written (D-066), before the tool exists and before any E-023 deck result
was read. E-024 uses E-023's decks. Committed and pushed before any run, so the commit time is the registration time.
Not to be edited after that; corrections go in a dated amendment at the end. The amendment required after Stage 1 (see
below) is part of the plan, not a correction.

Decisions behind it:

- D-064: method C, a trail-enumeration puncturing tool calibrated on published ChaCha numbers.
- D-065: three attackers; 6 and 7 rounds; E-023's 64 decks.
- D-066: this text, predictions included, accepted as written.

Source: Flórez-Gutiérrez & Todo, ePrint 2025/437 (CC BY). Line numbers below refer to a `pdftotext -layout` extraction
of the author PDF.

## Question

Against the strongest published key recovery for ChaCha (bit puncturing, Flórez-Gutiérrez & Todo, ePrint 2025/437),
is any v06c deck's key-recovery stage cheaper than ChaCha20's? And what does the deck cost an attacker who doesn't
know it? There are three attackers (supervisor points 1 and 2):

- **Open decklist:** the deck is known.
- **Closed decklist, scouting:** guess each pick the key-recovery map actually touches, 3 bits each.
- **Closed decklist, metagame:** puncture each touched pick, averaging the map over the 8 loops. Unknown picks are paid
  for in data instead of time.

## Scope: what E-024 measures and what it doesn't

E-024 measures the **key-recovery half** of a differential-linear (DL) attack: from the distinguisher's output mask
back through the inverted rounds to the keystream. It does not measure the distinguisher itself.

- At 6 rounds the paper's 2.5-round DL part has autocorrelation 2^−8.3, which can be measured per deck. That is
  reported as a secondary result, not part of any prediction.
- At 7 rounds (2^−39.2) the distinguisher cannot be measured, so the cost model assumes it equals ChaCha20's for every
  deck. For an unknown deck it also assumes the attacker has a distinguisher valid for that deck.
- Both assumptions favour the attacker, so every KCI cost below is attacker-favourable on the distinguisher side.

## The tool (built before registration, unscored)

`tools/analysis/kci_puncture.c` (new). Given a cipher (ChaCha20, or KCI-20 v06c with a deck), a round count, the
distinguisher's output mask Γ and a set of guessed key bits, it:

1. Extends Γ through the following half-round wherever the correlation is 1, as in Fig. 4/5.
2. Splits the parity into one function per resulting target bit (the paper's linear decomposition). Neighbouring bits
   are handled together when the paper's cancellation rule applies.
3. For each function whose path crosses more than one modular subtraction, enumerates linear trails backwards one
   addition at a time with Lemma 2. Trails with |correlation| < 2^−18 are dropped, as in the paper (l. 1503). The
   tool returns the punctured spectrum and ρ² = Σ of the squared kept coefficients.
4. Handles every other function by partitioning with a d-bit tail (6 rounds: d = 2; 7 rounds: d = 3), at probability
   (1 − 2^−d) per function.

KCI-20 specifics: the per-round rotation set comes from the deck pick. RC(r, s) is XORed into S[r mod 4] before each
round, which enters every trail through that word as a known sign. Feed-forward and the z̄ notation are as in ChaCha
(spec §4).

**Key-bit selection is automatic and identical for ChaCha20 and every deck.** It is the paper's greedy rule (l. 1588):

1. Start with every key bit punctured.
2. Add the single key bit that improves ρ² most, if the gain is at least 2^0.5.
3. Repeat until no bit gains 2^0.5.

The paper's hand-tuned ChaCha attacks are used only for calibration. **The KCI-vs-ChaCha comparison is always
automatic against automatic**, never hand-tuned ChaCha against automatic KCI.

**Cost model (per deck and round count).** Let ρ²_total be the product of every function's puncturing correlation and
partitioning probability, and G the number of guessed key bits. The key-recovery cost is

> KR = −2·log2 ρ²_total + G   (bits added to log2 time, with the distinguisher's N′ held equal)

KR is the paper's phase-1 form, N = N′·ρ_total^−4 pairs tried against 2^G guesses. It does not model the distillation
table, which lowers both ciphers' costs. Lower KR means cheaper key recovery for the attacker. KR is a cost-model
estimate from the trails the tool kept. It is neither a lower bound nor an attack that was run.

**Picks touched.** A pick is *touched* if any kept trail passes through that round's ρ2 or ρ4 rotation, or through the
word that round's RC is XORed into. An untouched pick needs neither scouting nor averaging.

- Scouting arm: KR_scout = KR_known + 3 × (number of touched picks in the inverted rounds).
- Metagame arm: each touched pick is punctured over the 8 loops (pick bits as extra punctured inputs). The tool
  recomputes ρ²_total; KR_meta uses the new ρ²_total and the same G.
- A mixed strategy (scout some picks, average others) is reported as the minimum over the 2^(touched) choices.

## Stage 1: calibration on the paper's ChaCha numbers (gate)

Targets, all ChaCha20 with the paper's own masks and key-bit choices (published values):

| ID | Target | Paper's log2 ρ² |
|---|---|---|
| C1 | Example 1: a″[12], domain of Table 2 (l. 761–835) | −6.17 |
| C2 | Example 2 (l. 842–851) | −4.37 |
| C3 | Example 3 (l. 852–858) | −4.28 |
| C4 | Example 4: a″[12] ⊕ b″[0], cancellation (l. 904–912) | −3.94 |
| C5 | Example 5 (l. 913–916) | −3.33 |
| C6–C9 | 6 rounds, f2 = v0^5.5[8], Table 3 end1–end4 (l. 1137–1150) | −2.74, −1.74, −1.38, −1.23 |
| C10 | 6 rounds, f1 = v10^4.5[7], Table 4 end (l. 1188–1206) | −2.31 |
| C11–C13 | 7 rounds, Table 5: f2, f3, f5 (l. 1513–1537) | −2.39, −2.57, −1.74 |
| C14 | 7 rounds, Table 5: f1 and f4, through Prop. 5 (reported, not gating) | −7.14, −3.07 |

**Gate:** the tool's log2 ρ² is within **0.2 bits** of the paper's value for at least 12 of C1–C13. For each of C1–C13
we also check independently of the paper:

- Build g's truth table and measure its correlation with the exact map on 2^24 random inputs (keys, keystream).
- The prediction passes if the measured value lies within the 95% interval of the tool's ρ².
- 2^24 resolves correlations down to about 2^−10; targets below that are checked on the DL product with more samples,
  or reported as unchecked.

If the gate fails, **Stage 2 does not run.** The failure is reported, and any fix to the tool gets its own dated
amendment before Stage 2.

After Stage 1, and before any KCI deck is run, an amendment records:

- the automatic ChaCha20 baseline (KR at 6 and 7 rounds);
- the per-function time and memory caps, from timing ChaCha20 and the excluded decks 4098 and 4099. Decks 4096 and
  4097 are already excluded from E-023.

## Stage 2: KCI-20 v06c, held-out decks

| | 6 rounds (primary) | 7 rounds |
|---|---|---|
| Distinguisher output mask Γ | the paper's single-bit Γ^3.5 (sec. 5.1, i = 0), applied to each deck | the paper's Γ^5 = (v2[0], v6[19,7], v10[12], v14[0]) (sec. 6.1) |
| Decks | key indices 5000..5063 (E-023's 64), v06c (`--table v06c`) | same 64 |
| Arms | open, scouting, metagame, mixed | same |
| Reference | automatic ChaCha20 KR (Stage 1 amendment) | same |
| Secondary | per-deck 2.5-round DL autocorrelation of the paper's (Δ¹, Γ^3.5) over rounds 2–4.5, 2^28 pairs | none |

Using ChaCha's Γ on KCI asks: "if a KCI deck had a distinguisher ending in the same mask, would its key recovery be
cheaper?" A deck's best distinguisher could end in a different mask. Searching distinguishers per deck is outside E-024
and is listed as a limitation.

Run order (an interrupted run still leaves the primary result): Stage 1, amendment, 6 rounds open/scouting, 6 rounds
metagame/mixed, 6-round secondary autocorrelation, then 7 rounds. A function that hits its cap is reported as
*capped*, with the ρ² of the trails kept so far.

- A capped value covers fewer trails, so it is a lower bound on ρ² and makes that deck look *more expensive*.
- A deck with any capped function therefore never counts as "not cheaper than ChaCha20"; it is reported separately.

The machine and compiler go in each output header (`kci_compare`'s format).

## Analysis (fixed now)

- **Primary (6 rounds, open decklist):** the number of decks with KR_known < KR_ChaCha. ρ² from enumeration is
  deterministic, so this count has no sampling noise. For each deck within 1 bit of the reference or below it:
  - measure the real correlation of the punctured map against the exact map on 2^24 samples;
  - give a 95% interval;
  - test one-sided against ChaCha's measured value, Holm-corrected over the decks tested (the E-022/E-023 method,
    `tools/analysis/pnb_ci.py`).
- If no deck is below: the 95% upper bound on the fraction below is 1 − 0.05^(1/64) = 4.6%.
- Scouting and metagame: per deck, KR_scout − KR_known, KR_meta − KR_known, and the count of touched picks.
  Reported against the "+3 bits per inverted round" assumption of E-013.
- Every KR is a cost-model estimate for this attack. A deck that is "not cheaper" means not cheaper under this attack
  and this mask, not secure.

## Predictions

| ID | Prediction | Why this number |
|---|---|---|
| E24-1 | Stage 1 passes the gate: ≥ 12 of C1–C13 within 0.2 bits, with empirical agreement. | The method is fully specified and was verified by experiment in the paper. A miss means our tool is wrong, not ChaCha. |
| E24-2 | 6 rounds, open decklist: at most 6 of 64 decks (≤ 10%) have KR below ChaCha20's. | v06c was tuned on forward bias, not on key recovery, so some decks could be cheaper. v0.5 had 16% below under PNBs. The guess is that v06c's tuning roughly halves that. Weak prior. |
| E24-3 | 6 rounds: every deck's map touches at least 2 of its 3 inverted-round picks. | Most target bits cross a b-rotation (ρ2/ρ4) within 2.5 inverted rounds. |
| E24-4 | 6 rounds: for at least 90% of decks, metagame averaging costs at least as much as scouting (KR_meta ≥ KR_scout). | Averaging 8 different maps should give ρ² near 1/8 per pick, so data rises by about 6 bits against 3 bits for guessing. |
| E24-5 | 6 rounds, closed decklist (min of scouting, metagame, mixed): no deck below ChaCha20's KR. | The deck's guess or averaging cost (≥ 6 bits if E24-3 holds) exceeds the spread expected in E24-2. |
| E24-6 | 7 rounds, open decklist: at most 6 of 64 decks below ChaCha20's KR. | As for E24-2. |

## If it fails

Every result is reported, with decks, KR values, touched picks and intervals. v06c is not edited. A retune would be a
new table, v06d, frozen before its own new held-out set (D-062). If E24-5 fails, the paper's deck-unknown claim is
reworded to the measured margin.

## Authorship of the predictions

Claude (AI assistant) drafted the predictions and their reasons. The owner accepted them, the 0.2-bit / 12-of-13
calibration gate and the 6-round secondary measurement as written. E24-2 and E24-6 rest on a weak prior; they are
recorded as guesses, not derived bounds.

## Amendment 1 (2026-12-14): C1 used during development

Approved by the owner on 2026-12-14. Written before any of C2–C14 was run.

The engine (`tools/analysis/puncture.py`, commit 9f0f853 on branch `e024-tool`) was built and debugged against C1,
the paper's Example 1. Its unit tests check C1's two intermediate states and its final value. So C1 is not a blind
check of the tool.

What changes: nothing in the gate, the targets or the predictions. E24-1 is still scored as registered (at least 12 of
C1–C13 within 0.2 bits). The Stage 1 report adds one line: the result on the 12 blind targets C2–C13 on their own,
with C1 marked as a development target.

Also recorded before the blind runs: at C1's final state the tool keeps 9,024 non-zero coefficients, of which 128 are
above 2^−16, against the paper's 768. The registered quantity is log2 ρ², which agrees (−6.170 against −6.17), so the
count is reported but not scored.
