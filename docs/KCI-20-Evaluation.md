---
title: "KCI-20 Evaluation"
subtitle: "Measured against ChaCha20 and AES: where KCI-20 differs, where it is level, where it is behind"
date: "2026-12-07, updated 2026-12-08"
---

# KCI-20 Evaluation

> **Read this first.** These are measurements of an unreviewed hobby cipher, made by its own authors. They can show that KCI-20 behaves like a sound ARX cipher in the tests we ran, and where it is faster or slower, but they **cannot show that KCI-20 is secure**. No test here replaces outside cryptanalysis. For real data, use ChaCha20-Poly1305 or AES-GCM.

Every number below is computed by `tools/analysis/compare_report.py` from the raw outputs in `docs/data/2026-12-07-x86_64/` (and, for ARM64, `bench/perf/results/`). The 256-deck row of section 5.2, sections 5.3 and 5.4, the TestU01 and PractRand parts of section 6 and the 2026-12-08 parts of section 8 come from `docs/data/2026-12-08-x86_64/` and the CI logs in `docs/data/` (named after their GitHub Actions run). These 2026-12-08 parts were written by hand from those raw files and checked against them; `compare_report.py` does not yet generate them, so re-running it reproduces only the 2026-12-07 report. The predictions were written down before the runs (section 9 scores them). Specification: [KCI-20 Specification](KCI-20-Specification.md).

## 1. Summary

| Property | KCI-20 | ChaCha20 | Comparison |
|---|---|---|---|
| Round function per key | one of 2⁶⁰, dealt from the key | one, fixed | **unique to KCI-20** |
| Distinct schedules among 1,000,000 keys | 1,000,000 | 1 | **unique to KCI-20** |
| Rounds until a one-bit key change is invisible (bias test) | 3 | 4 | **KCI-20 one round ahead** |
| Rounds until a counter/nonce bit change is invisible, random keys | 3 | 4 | KCI-20 ahead on average over keys (section 4) |
| Best 3-round distinguisher, attacker picks the best pair for one schedule | 0.131 (worst of 32 decks) | 0.198 (every key) | KCI-20 lower |
| Same distinguisher used on other keys | 0.0005 (noise: 0.0029) | 0.197 | **only ChaCha's carries over** |
| Best 3-round bias, multi-bit output masks (column pairs) | 0.135–0.415 on 8 known decks; 0.050 with the deck unknown | 0.508 | KCI-20 lower, but a small deck-independent bias exists at 3 rounds; nothing at 4 for either (section 5.3) |
| ... but can the deck be recovered from reduced-round output? | 3 rounds: yes, 9 deck bits for 94% of keys; 4 rounds: no (6 of 32 right, chance 4) | no deck | **limits the row above** (section 5.1) |
| PNB key recovery, 6 rounds (log2 time; post-hoc optimised) | deck known: 136.4–200.8 over 256 decks (median 176.8); deck unknown: ≥ 154.4 | 141.5 | **16 % of known decks a few bits cheaper, most far ahead; the deck adds 3 bits per round** (section 5.2) |
| Rounds before the statistical battery passes (NIST-style, SmallCrush / PractRand 16 GB) | 3 / 4 | 3 / 4 | level |
| Related keys: 1- and 2-bit key flips keep the first 3 picks | 2⁻⁹ (as for independent keys) | — | no related-key deck structure found (section 5.4) |
| 3-round minimum trail weight (SAT), differential / linear | 12 / 6 for every deck start | 12 / 6 | level |
| Forgeries accepted (AEAD) | 0 of 2,237,143 | — | as required |
| AEAD time vs OpenSSL ChaCha20-Poly1305, x86-64, 16 B / 1 MiB | 0.96 × / 1.10 × | 1 × | faster for tiny messages, 10% slower for bulk |
| AEAD speed vs AES-256-GCM without AES hardware, x86-64, 1 MiB | 8.1 × faster | — | **KCI-20 faster** |
| AEAD time vs OpenSSL ChaCha20-Poly1305, ARM64 (gcc), 16 B / 1 MiB | 0.83 × / 1.47 × | 1 × | faster for tiny messages, 47% slower for bulk; our NEON code, not the design (section 8) |
| Password KDF (PBKDF2, 600 000 iterations), ARM64 | 0.074 s | 0.138 s (OpenSSL PBKDF2) | uses the CPU's SHA-256 instructions (section 8) |
| Constant-time tests (dudect), x86-64 and ARM64 | no leak detected in any target | — | as required (section 8) |

**In one paragraph.** KCI-20's defining difference is real and measurable: each key gets its own round function, a one-bit key change re-deals most of the schedule, and a reduced-round distinguisher tuned to one key's schedule does not carry over to other keys, while ChaCha20's carries over to every key. That advantage is shallow, though: where 3-round output is visible, an attacker can recover the deck's first picks and then use a deck-specific distinguisher (section 5.1). Against key recovery with probabilistic neutral bits the deck does add cost: every inverted round needs its exact pick (3 bits each), and with the deck known, 16 % of 256 sampled decks estimate a few bits cheaper than ChaCha20 at 6 rounds (cheapest 2^136.4 against 2^141.5), while the median deck costs far more (2^176.8); with the deck unknown the cheapest is 2^154.4 (section 5.2). On the standard measures of an ARX core (rounds to randomness, trail weights, statistical tests) KCI-20 is level with ChaCha20, as designed, not better. In speed it matches or beats OpenSSL's ChaCha20-Poly1305 for very short messages and is behind for bulk data (about 10 % on x86-64 with AVX2, about 45 % on ARM64), where OpenSSL uses hand-written assembly. On a CPU without AES instructions it is several times faster than AES-256-GCM.

## 2. What was compared, and how

- **Machine (analysis and x86 speed):** Intel(R) Core(TM) i7-8700T CPU @ 2.40GHz, 12 threads, Linux 6.8.0-151-generic x86_64, gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0. Code: `6ad08a9d04afcb883edead99d7c3548c62ce1e47 + working tree`.
- **ARM64 speed:** NEON byte-table rotations, 8 blocks per pass, NEON Poly1305 (GitHub ubuntu-24.04-arm runner), 2026-12-07.
- **ChaCha20 baseline:** the same C core with ChaCha's rotations (16, 12, 8, 7), no round constants and ChaCha's constants. That is exactly ChaCha20 (the test suite checks it against RFC 8439 and OpenSSL), so both ciphers run through identical code and only the schedule differs.
- **AES baselines:** the system OpenSSL 3. "No AES-NI" masks OpenSSL's AES-NI and PCLMULQDQ paths (`OPENSSL_ia32cap`), which models a CPU without AES instructions: many microcontrollers and older or low-end processors. OpenSSL then uses its constant-time vector-permute AES.
- **Tools:** `tools/analysis/kci_compare.c` (analysis), `bench/perf/kci_perf.c` (speed, constant time), `tools/analysis/run_evaluation.sh` (runs everything).

## 3. The key chooses the loops: a schedule per key

KCI-20 deals each key a deck of 20 loop picks (3 bits each), so there are 2⁶⁰ round functions. Among 1,000,000 random keys every deck was different (1,000,000 distinct; a repeat would be expected about once in 2³⁰ such samples). The 8 loops are used evenly at every round position (χ² = 149.97 df 140 p 0.2670).

Flipping a single key bit changes the loop of **17.499 of the 20 rounds** on average (sd 1.477, over 512,000 flips). If the two decks were independent, the expected value would be 17.5. Nearby keys therefore get unrelated round functions. ChaCha20 and AES have no key-dependent structure, so this property has no counterpart there.

![Measured share of key-bit flips by number of rounds whose loop changes, against the binomial distribution for independent decks.](img/schedule-avalanche.svg)

## 4. Diffusion per round

One input bit is flipped and the change in the 512 output bits is measured after r rounds (no feed-forward), with a fresh random key for every sample, 2²⁰ samples for each of 16 input bits. "Biased" means some output bit flips with probability measurably different from ½ (|eps| > 0.0059, i.e. 6/√N).

| Rounds | KCI-20 mean flip | KCI-20 max \|eps\| | KCI-20 biased pairs | ChaCha20 mean flip | ChaCha20 max \|eps\| | ChaCha20 biased pairs |
|---|---|---|---|---|---|---|
| 1 | 0.0390 | 1.0000 | 8161 | 0.0415 | 1.0000 | 8048 |
| 2 | 0.3419 | 0.9862 | 7430 | 0.3161 | 1.0000 | 6847 |
| 3 | 0.5000 | 0.0041 | 0 | 0.4995 | 0.1564 | 739 |
| 4 | 0.5000 | 0.0039 | 0 | 0.5000 | 0.0040 | 0 |
| 5 | 0.5000 | 0.0038 | 0 | 0.5000 | 0.0037 | 0 |
| 6 | 0.5000 | 0.0043 | 0 | 0.5000 | 0.0039 | 0 |

_Counter/nonce bit flipped (8192 input-output pairs per row)._

![Worst output-bit bias per round when a counter or nonce bit is flipped (random key per sample).](img/diffusion-input.svg)

**Reading it.** Up to 2 rounds both ciphers are far from random. At 3 rounds ChaCha20 still has hundreds of biased pairs; KCI-20, averaged over random keys, has none. That is the schedule at work: each deck spreads differences along different paths, so a bias at a given output bit for one deck is absent or reversed for another. It does **not** mean a single KCI-20 key is random after 3 rounds: with the deck fixed, 3 rounds are biased (section 5). From 4 rounds on, both are clean. KCI-20 runs 20 rounds, like ChaCha20.

| Rounds | KCI-20 mean flip | KCI-20 max \|eps\| | KCI-20 biased pairs | ChaCha20 mean flip | ChaCha20 max \|eps\| | ChaCha20 biased pairs |
|---|---|---|---|---|---|---|
| 1 | 0.4363 | 0.1595 | 8102 | 0.0528 | 1.0000 | 8004 |
| 2 | 0.4978 | 0.0224 | 2911 | 0.3590 | 1.0000 | 6445 |
| 3 | 0.5000 | 0.0041 | 0 | 0.4997 | 0.2504 | 646 |
| 4 | 0.5000 | 0.0041 | 0 | 0.5000 | 0.0037 | 0 |
| 5 | 0.5000 | 0.0040 | 0 | 0.5000 | 0.0039 | 0 |
| 6 | 0.5000 | 0.0040 | 0 | 0.5000 | 0.0039 | 0 |

_Key bit flipped. For KCI-20 the flip also re-deals the deck, as it would for a real key._

![Worst output-bit bias per round when a key bit is flipped.](img/diffusion-key.svg)

**Reading it.** A key-bit change spreads faster in KCI-20: after one round 44% of the output bits flip against 5% for ChaCha20, and KCI-20 has no biased pair from round 3 while ChaCha20 needs round 4. This is the one standard diffusion measure where KCI-20 is ahead, and it follows directly from the design: the key changes the round function itself, not only the state.

## 5. Do precomputed distinguishers carry over between keys?

Reduced-round attacks on ChaCha-like ciphers start from a biased (input bit, output bit) pair found offline. For ChaCha20 that pair is the same for every key. For KCI-20 an attacker who knows (or guesses) one key's deck can search that deck, but the pair is then tied to the deck. Measured at 3 rounds, all 128 counter/nonce bits × 512 output bits, 2²² samples per input bit, 32 random decks:

| Measurement | \|eps\| |
|---|---|
| ChaCha20: best pair (8,408 biased pairs in all) | 0.1977 |
| ChaCha20: the same pair re-measured with fresh keys | 0.1975 |
| KCI-20: best pair of one deck, mean over 32 decks | 0.0540 |
| KCI-20: best pair of one deck, worst deck | 0.1314 |
| KCI-20: biased pairs per deck, mean | 1181 |
| KCI-20: that deck's best pair, re-measured with fresh keys (mean / max) | 0.0005 / 0.0013 |
| KCI-20: best pair when every sample has its own random key (0 biased pairs) | 0.0026 |
| noise limit (6/√N) | 0.0029 |

![Best 3-round distinguisher, found on one schedule, then measured on fresh keys.](img/portability.svg)

**Reading it.** ChaCha20's distinguisher is a property of the cipher, so it works on every key. A KCI-20 distinguisher is a property of one deck: on fresh keys it falls to the noise floor, and even on its own deck it is weaker than ChaCha20's. An attacker must first learn the deck (60 secret bits), or use only biases common to all decks, of which none were found at 3 rounds. At 4 rounds nothing is measurable for either cipher (ChaCha20 best 0.0040, KCI-20 worst deck 0.0049, noise limit 0.0059).

**Limits.** This is single-bit, first-order and forward only. Multi-bit output masks are measured in section 5.3; attacks that recover the deck first (section 5.1) and the backward, key-recovery direction (section 5.2) follow.

### 5.1 Can the deck be recovered?

Section 5's advantage holds only while the deck is unknown. So we attacked the deck directly. The attacker chooses counters and nonces under one unknown key and sees the R-round output with feed-forward, using the 256 output bits it can un-mask (words 0–3 and 12–15, whose inputs are public). At R rounds only the first R picks matter. Offline, without the key, it builds a reference profile (the bias of every input bit/output bit pair) for each candidate value of some picks, with the other picks random. Online, it measures the target's profile and takes the closest candidate. Success = the true picks rank first. Predictions were written down before each round of runs; the second round (E10) switched the primary score from a dot product to squared distance, which the first round showed works better. Both scores are reported.

| Rounds | Picks attacked | Candidates | Pairs per input bit online / offline | Right (distance) | Right (dot product) | Chance | Prediction | Outcome |
|---|---|---|---|---|---|---|---|---|
| 2 | all 2 | 64 | 2<sup>10</sup> / 2<sup>12</sup> | 50 of 50 | **46 of 50** | 1.6 % | E9-1: ≥ 95 % | missed |
| 3 | all 3 | 512 | 2<sup>14</sup> / 2<sup>12</sup> | 26 of 50 | **22 of 50** | 0.2 % | E9-2: ≥ 90 % | missed |
| 3 | all 3 | 512 | 2<sup>14</sup> / 2<sup>16</sup> | 44 of 50 | 18 of 50 | 0.2 % | post hoc: — | not registered |
| 3 | all 3 | 512 | 2<sup>12</sup> / 2<sup>16</sup> | **40 of 50** | 13 of 50 | 0.2 % | E10-4: ≥ 50 % | met |
| 3 | all 3 | 512 | 2<sup>16</sup> / 2<sup>16</sup> | **47 of 50** | 20 of 50 | 0.2 % | E10-4: ≥ 95 % | missed |
| 3 | first | 8 | 2<sup>12</sup> / 2<sup>16</sup> | 7 of 50 | **7 of 50** | 12.5 % | E9-3: ≥ 90 % | missed |
| 3 | first | 8 | 2<sup>14</sup> / 2<sup>18</sup> | **18 of 50** | 18 of 50 | 12.5 % | E10-5: chance (≤ 25 %) | missed |
| 3 | last | 8 | 2<sup>14</sup> / 2<sup>18</sup> | **18 of 50** | 15 of 50 | 12.5 % | E10-1: ≥ 50 % | missed |
| 3 | last 2 | 64 | 2<sup>14</sup> / 2<sup>16</sup> | **13 of 50** | 10 of 50 | 1.6 % | E10-2: ≥ 50 % | missed |
| 4 | first | 8 | 2<sup>20</sup> / 2<sup>20</sup> | 6 of 32 | **3 of 32** | 12.5 % | E9-4: chance (≤ 25 %) | met |
| 4 | last | 8 | 2<sup>21</sup> / 2<sup>22</sup> | **6 of 32** | 7 of 32 | 12.5 % | E10-3: chance (≤ 25 %) | met |

_Bold = the score the prediction was registered on. Online data is 128 × pairs per input bit, all under one key; offline data is per candidate and key-independent (computed once for every key)._

**Reading it.**

- **2 rounds:** the first two picks are recovered for 50 of 50 keys from 2<sup>17</sup> chosen-nonce pairs.
- **3 rounds:** the first three picks (9 deck bits) are recovered for 47 of 50 keys (mean rank 1.06 of 512) from 2<sup>23</sup> pairs online, after an offline table of 512 profiles (about 2<sup>33</sup> three-round evaluations, once for all keys). With the deck known, section 5's deck-specific distinguisher applies. **So at 3 rounds, deck secrecy costs an attacker about 9 bits of work, not a security margin.**
- **One pick at a time** works only weakly at 3 rounds: the first pick alone is right for 18 of 50 keys and the last pick alone for 18 of 50 (chance 6). Picks are much easier to recover together than one by one.
- **4 rounds:** nothing is recovered, from the front or the back: the last pick is right for 6 of 32 keys (chance 4) with 2<sup>28</sup> pairs. Deck recovery stops where single-bit distinguishing stops (section 4).

**What this means.** Deck secrecy does not make reduced-round KCI-20 harder to attack than ChaCha20 in the range where either can be distinguished. Beyond 4 rounds, neither the deck nor any bias is measurable by these methods for either cipher. Whether the deck adds cost to key recovery is measured in section 5.2. 7 of the 10 registered deck-recovery predictions missed, in both directions: the first round underrated what a better score could do at 3 rounds, and wrongly expected single picks to be either easy (E9-3, E10-1) or impossible (E10-5) to recover.

### 5.2 Does the deck add cost to key recovery?

The best published reduced-round attacks on ChaCha use probabilistic neutral bits (PNBs; Aumasson et al., FSE 2008): a forward differential over r rounds, then for each guess of the m significant key bits the n = 256 − m neutral bits are set to anything, the last R − r rounds are inverted from the output, and the bias of the differential's output bit is tested. Time ≈ 2^m·N + 2^(256−α), minimised over α. For KCI-20 the inversion needs the exact loop of every inverted round, and the deck comes from a separate key-setup block, so guessed key bits do not reveal it. `kci_compare pnb` (E-011, pre-registered) and `kci_compare pnbsweep` (E-012, post hoc) measure this for ChaCha20, for KCI-20 with a known deck (8 random decks) and with a fresh random deck per sample.

**A wrong pick kills the bias.** With the correct key but a wrong pick at any one inverted round (or all of them), the bias was at most 0.0021 against a noise limit of 0.0059, for every deck, round and configuration, where the right pick gives up to 0.99. So an attacker must guess the picks of every round it inverts: 3 bits per round, and the forward picks too unless it uses a bias common to all decks (one exists at r = 2, |eps_d| = 0.987; none was found at r = 3).

**Cost with the deck known.** The pre-registered run fixed the neutrality threshold at γ ≥ 0.5. That makes every estimate at least 2^n (the n PNBs are brute-forced last), and read that way KCI-20 looked cheaper than ChaCha20; we first reported that as a weakness, wrongly. The post-hoc sweep chooses the PNB set size n for each cipher (most neutral bits first) and re-measures the cheapest set with a fresh seed. This attack cannot go below about 2^128 (time ≥ max(2^m, 2^n), m + n = 256).

| Rounds R | Forward r | Samples | ChaCha20 | KCI-20, deck known (range) | measurable | KCI-20, deck unknown: weakest / mean (+3R) | KCI-20, deck-independent (+3(R−r)) |
|---|---|---|---|---|---|---|---|
| 5 | 2 | 2<sup>22</sup> | 174.8 | 136.7–175.2 | 8 of 8 | 151.7 / 179.2 | 176.4 |
| 5 | 3 | 2<sup>22</sup> | 136.1 | 136.5–140.1 | 8 of 8 | 151.5 / 152.7 | — |
| 6 | 3 | 2<sup>24</sup> | 141.5 | 141.9–200.7 | 8 of 8 | 159.9 / 195.2 | — |
| 6 | 3 | 2<sup>24</sup> | 141.5 | 256 decks (E-013): 136.4–200.8, median 176.8 | 235 of 256 | 154.4 / — | — |
| 7 | 3 | 2<sup>26</sup> | — | — | 0 of 4 | — | — |

_log2 of the estimated time; — = no measurable bias at that sample size (bias ≤ 6/√N). Mean = mean of log2 times. Post hoc: the PNB set was tuned after the pre-registered run; a first threshold-only version was replaced after seeing one ChaCha20 result, before any KCI-20 result._

**Reading it.**

- The ChaCha20 6-round estimate, 2^141.5, is close to the published 2^139 (Aumasson et al.), which calibrates the tool.
- With the deck known, the first 8 decks cost 2^141.9 to 2^200.7 at 6 rounds, the weakest level with ChaCha20.
- **The 256-deck run (E-013, pre-registered) corrects that.** 41 of 256 decks (16 %) estimate below ChaCha20's 2^141.5, the cheapest at 2^136.4 (6 below 2^138.5); 63 (25 %) are within 5 bits; the median is 2^176.8 and 21 decks (8 %) had no measurable bias. So with the deck known, some decks are a few bits cheaper than ChaCha20 at 6 rounds. Two predictions missed: we expected no deck below 2^138.5, and we expected the cost to track the 3-round forward bias (rank correlation −0.21, not ≤ −0.6). Caution: each figure is one sweep with 4096-sample neutrality estimates; the cheapest of 256 noisy estimates is biased low against ChaCha20's single one, and the gaps are 1 – 5 bits. A re-measurement of the cheap decks is the next step and is not run.
- With the deck unknown, the attacker also guesses the 6 picks (18 bits): the cheapest of the 256 decks then costs 2^154.4 at 6 rounds, against 2^141.5 for ChaCha20 (the first 8 decks: ≥ 2^159.9). For the weakest decks that margin is just the deck guess.
- At 7 rounds nothing is measurable at 2<sup>26</sup> samples for either cipher, so this tool says nothing about 7 rounds.
- 20-round KCI-20 and ChaCha20 are both far beyond any known attack; this compares reduced-round margins, it does not prove security.

### 5.3 Multi-bit output masks (differential-linear)

Section 5 used one output bit. `kci_compare dlbias` (E-015, pre-registered) flips one nonce bit (all 128 are tried) and measures the bias of 1904 output masks after R rounds: every single bit (512), adjacent bit pairs in a word (496), the same bit in two words of one column (768), and the parity of one bit across a whole column (128). The strongest (input bit, mask) per cipher instance is re-measured with 4 × the samples and a fresh seed. 3 rounds: 2<sup>20</sup> pairs per input bit, noise limit 0.0059 (0.0029 for the confirmation). 4 rounds: 2<sup>22</sup>, noise limit 0.0029 (0.0015).

| Rounds | Instance | Best mask | Bias (confirmed) | Best single bit | Ratio |
|---|---|---|---|---|---|
| 3 | ChaCha20 | word 8 ⊕ word 12, bit 0 | 0.508 | 0.199 | 2.6 |
| 3 | KCI-20, 8 known decks | a column pair w<sub>c</sub> ⊕ w<sub>c+4</sub> (c = 8…11), bit 0, for every deck | 0.135 – 0.415 (median 0.31) | 0.017 – 0.097 | 1.4 – 24 |
| 3 | KCI-20, deck unknown | word 8 ⊕ word 12, bit 0 | 0.050 | 0.004 | 12 |
| 4 | ChaCha20, 8 known decks, deck unknown | none: every instance's best is below the noise limit | unmeasurable (all \|bias\| ≤ 0.00034 at 2<sup>24</sup>, noise 0.0015) | – | – |

**Reading it.**

- Column-pair masks on bit 0 (the one bit no carry reaches) are 1.4 – 24 × stronger than the best single bit, for both ciphers. Single-bit studies (sections 4, 5, 5.1, 5.2) therefore under-measured both ciphers at 3 rounds, by the same mechanism.
- Every known deck stays below ChaCha20 (worst 0.415 against 0.508), as in the single-bit case.
- **New:** with the deck unknown, a small bias common to all decks remains at 3 rounds (0.050, confirmed). Section 5 found none with single bits. It is 10 × weaker than ChaCha20's, but it is a deck-independent 3-round distinguisher, and it is the starting point a deck-independent key-recovery attack would use.
- At 4 rounds nothing is measurable for either cipher (E-015 part 2: 2<sup>22</sup> pairs per input bit in the search, 2<sup>24</sup> in the confirmation). The strongest search values (0.0021 – 0.0026) are what noise alone gives over 2.4 × 10<sup>5</sup> (input bit, mask) tests, and none confirmed. The deck-independent 3-round bias does not survive a fourth round at this sample size; larger samples were not run.
- **PNB with a column-pair output mask (E-019, pre-registered).** We reran the 6-round PNB attack of section 5.2 with the strongest 3-round mask from this section as the output mask, for ChaCha20 and the same 8 decks. Every instance picked a bit-0 column pair. It made ChaCha20's attack *more* expensive, 2^186.0 against 2^141.5 with one output bit: the mask depends on more key bits when the last rounds are undone, so far fewer bits are neutral (the best set fell from 140 to 96 bits), which outweighs the stronger bias. For the decks it was mixed: four got cheaper by up to 16.4 bits, three dearer, cheapest 2^169.3; with the deck unknown nothing was measurable. Taking each deck's cheaper attack of the two leaves the 8-deck minimum at 2^141.9. Three of five predictions missed (we expected 2 – 10 bits cheaper for ChaCha20, decks changing similarly, and no deck more than 5 bits below ChaCha20's new cost). This chose the mask by forward bias alone; published multi-bit attacks choose it for bias and neutrality together, and that was not tested.

### 5.4 Related keys: does a small key change keep the deck?

The deck is dealt from the key by a separate setup block. If flipping one or two key bits often kept the first picks, a related-key attacker could reuse deck knowledge across keys. `kci_compare relkey` (E-017, pre-registered) flips each of the 256 key bits (and 2-bit pairs) on 2<sup>18</sup> random keys and counts how often each pick, and each prefix of picks, stays the same.

| | 1-bit flips | 2-bit flips | Independent keys |
|---|---|---|---|
| worst (key bit, pick) equality rate of 5 120 cells | 0.1224 (z = −4.1) | 0.1277 (z = +4.2) | 0.125 |
| first 3 picks unchanged | 0.001955 | 0.001961 | 0.001953 (2<sup>−9</sup>) |
| worst single key bit, first 3 picks | 1.14 × | 1.13 × | 1 × |
| first 6 picks unchanged (of 2<sup>26</sup>) | 242 | 258 | 256 expected |

**Reading it.** A one- or two-bit key change re-deals the deck like an independent key: no pick or prefix survives more often than chance (the largest |z| is what 5 120 cells give by chance). A related-key attacker gets no shared-deck shortcut. Not tested: a related-key differential through the cipher for the rare key pairs whose decks do coincide.

## 6. Statistical tests on the keystream

A battery in the style of NIST SP 800-22 (10 tests: frequency, block frequency, runs, longest run, byte χ², serial, approximate entropy, cumulative sums, autocorrelation at lags 1 and 8) on 1000 keystreams of 2²⁰ bits each per generator. A test passes when the share of streams with p ≥ 0.01 is inside the NIST acceptance band and the p-values are uniform. A 64-bit LCG (low 32 bits) is the positive control.

| Generator | Rounds | Result | Tests failed |
|---|---|---|---|
| KCI-20 | 1 | FAIL | 10 of 10 |
| KCI-20 | 2 | FAIL | 10 of 10 |
| KCI-20 | 3 | PASS | 0 of 10 |
| KCI-20 | 4 | PASS | 0 of 10 |
| KCI-20 | 20 | PASS | 0 of 10 |
| ChaCha20 | 1 | FAIL | 10 of 10 |
| ChaCha20 | 2 | FAIL | 10 of 10 |
| ChaCha20 | 3 | PASS | 0 of 10 |
| ChaCha20 | 4 | PASS | 0 of 10 |
| ChaCha20 | 20 | PASS | 0 of 10 |
| AES-128-CTR (OpenSSL) | 10 | PASS | 0 of 10 |
| LCG (control) | — | FAIL | 9 of 10 |

**TestU01 SmallCrush** (2026-12-08, E-018, pre-registered; `tools/analysis/run_batteries.sh small`, raw keystream from `kci_keystream`, one key per seed):

| Rounds | ChaCha20 | KCI-20, key 1 | KCI-20, key 2 | KCI-20, key 3 |
|---|---|---|---|---|
| 1, 2 | fail | fail | fail | fail |
| 3, 4, 6 | pass | pass | pass | pass |
| 5 | pass | 1 of 15 statistics at p = 3.3·10<sup>−4</sup> | pass | pass |

The smallest passing round count is 3 for both ciphers. The single R = 5 value is within chance for the 360 statistics in the table (about 0.7 expected outside [0.001, 0.999]); the same key passes at 4 and 6 rounds.

**PractRand** (pre-0.95, `RNG_test stdin32 -tlmax 16GB`; same keystreams; the test stops at its first FAIL):

| Rounds | ChaCha20 | KCI-20, key 1 | KCI-20, key 2 | KCI-20, key 3 |
|---|---|---|---|---|
| 1, 2 | FAIL at 128 MB | FAIL at 128 MB | FAIL at 128 MB | FAIL at 64–128 MB |
| 3 | FAIL at 2 GB (BRank) | FAIL at 16 GB (BRank) | FAIL at 2 GB (BRank) | FAIL at 16 GB (BRank) |
| 4, 5, 6 | 16 GB, no FAIL | 16 GB, no FAIL | 16 GB, no FAIL | 16 GB, no FAIL |

Nothing worse than "unusual" (at most 3 per 16 GB run, as expected by chance) from 4 rounds on. The smallest round count that reaches 16 GB is 4 for both ciphers; at 3 rounds both fail the binary-rank test (a linear-algebra test that 3 ARX rounds do not yet pass), KCI-20 no earlier than ChaCha20 for each key. Full-round (20) runs to 256 GB and TestU01 Crush are pending.

**Reading it.** Full KCI-20, ChaCha20 and AES pass; the control fails; KCI-20 and ChaCha20 both fail at 1–2 rounds and pass from 3. These tests are a sanity check only: they cannot tell a good cipher from a merely well-mixed one (3 rounds already pass, while section 4 shows 3 rounds are not random for a fixed key).

## 7. Trail bounds (from the design work)

SAT models of the round function (`tools/analysis/kci_trails.py`) bound the minimum weight of any differential and linear trail. At 3 rounds every one of the 512 possible deck starts has minimum differential weight 12 and linear weight 6, exactly ChaCha20's values; the v0.5 rotation table was chosen so that no start is lighter. 4-round and nonce-only 2-round lower bounds are level with ChaCha20 (time-limited runs). KCI-20 is level here by construction.

## 8. Speed

### x86-64

![AEAD encryption cost by message size on x86-64. Lower is faster.](img/speed-x86.svg)

| Size | KCI-20-Poly1305 | ChaCha20-Poly1305 (OpenSSL) | AES-256-GCM, AES-NI (OpenSSL) | AES-256-GCM, no AES-NI (OpenSSL) |
|---|---|---|---|---|
| 16 B | 91.46 | 95.60 | 58.37 | 131.45 |
| 64 B | 24.01 | 24.28 | 15.25 | 61.85 |
| 256 B | 7.17 | 8.07 | 4.67 | 22.77 |
| 1 KiB | 3.56 | 2.98 | 1.84 | 16.93 |
| 1500 B | 3.18 | 2.88 | 1.60 | 16.93 |
| 4 KiB | 2.25 | 1.98 | 1.11 | 15.59 |
| 16 KiB | 1.95 | 1.75 | 0.95 | 15.22 |
| 64 KiB | 1.87 | 1.69 | 0.89 | 15.13 |
| 1 MiB | 1.86 | 1.68 | 0.88 | 15.13 |
| 16 MiB | 2.01 | 1.83 | 0.95 | 15.19 |

_Cycles per byte, median of the samples (one process per column set; OpenSSL 3, AES masked in a second process)._

**Reading it.** KCI-20-Poly1305 is faster than OpenSSL's ChaCha20-Poly1305 for the smallest messages (0.96 × the time at 16 B), where per-message overhead dominates, and 10% slower for bulk data (1.10 × the time at 1 MiB): OpenSSL uses hand-scheduled assembly, while KCI-20 is portable C with intrinsics and pays for its key-chosen rotations with variable shifts. AES-256-GCM with AES-NI is far ahead for bulk. Without AES hardware the order flips: KCI-20-Poly1305 is 8.1 × faster than AES-256-GCM at 1 MiB, and faster at every size. That is the case KCI-20, like ChaCha20, is built for: fast and constant-time with only add, xor and rotate.

### ARM64

From the ARM64 before/after study (NEON byte-table rotations, 8 blocks per pass, NEON Poly1305 (GitHub ubuntu-24.04-arm runner)). KCI-20-Poly1305 time divided by OpenSSL ChaCha20-Poly1305 time, same process, paired per round:

| Compiler | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| gcc | 0.83 | 0.93 | 1.09 | 1.32 | 1.27 | 1.41 | 1.44 | 1.46 | 1.47 | 1.49 |
| clang | 0.76 | 0.78 | 0.96 | 1.25 | 1.20 | 1.38 | 1.42 | 1.43 | 1.43 | 1.45 |

gcc: KCI-20-Poly1305 5.17 cycles/byte at 1 MiB, OpenSSL ChaCha20-Poly1305 3.51.

clang: KCI-20-Poly1305 5.03 cycles/byte at 1 MiB, OpenSSL ChaCha20-Poly1305 3.51.

Below 1 = KCI-20 faster. The pattern matches x86-64: ahead for tiny messages, behind for bulk.

**Where the ARM64 time goes** (2026-12-08, GitHub `ubuntu-24.04-arm` runner, Neoverse-V3 at 3.2 GHz, gcc 13, `kci_perf breakdown`; median core cycles, 20 000 interleaved rounds; NEON column: median of 3 runs, which agree within 0.1 % for bulk rates and within 2.4 % for fixed costs; portable column: 1 run; this runner is a newer CPU than the study above):

| Component | gcc, NEON | gcc, portable C |
|---|---|---|
| key setup | 1 048 cycles | 1 047 cycles |
| keystream, bulk (fit over 512 B – 8 KiB) | 3.48 cycles/byte + 152 cycles per call | 6.19 cycles/byte + 157 per call |
| Poly1305, 64 KiB | 1.30 cycles/byte | 1.87 cycles/byte |
| AEAD encrypt, 16 B / 64 KiB | 1 035 cycles / 4.79 cycles/byte | 1 047 cycles / 8.07 cycles/byte |

At 64 KiB the keystream is 73 % of AEAD time and Poly1305 27 %. Against OpenSSL on the same runner (`kci_perf speed`): keystream 3.83 vs 2.47 cycles/byte (1.55 ×), AEAD 5.12 vs 3.51 (1.46 ×). KCI-20's ChaCha mode runs through the same NEON code at exactly the same speed (3.83), so the gap is our implementation, not the key-chosen rotations: the 8-block NEON kernel keeps more values live than the 32 vector registers hold, and gcc and clang emit 241 and 273 stack spills in it. KCI-20's keystream is faster than libsodium's ChaCha20 (5.55) on this CPU.

**SHA-256 and the password KDF.** The first ARM64 breakdown showed the library's portable SHA-256 13 × slower than OpenSSL's (20.4 vs 1.57 cycles/byte), because OpenSSL uses the CPU's SHA-256 instructions. The password mode runs PBKDF2-HMAC-SHA256 with 600 000 iterations, so a legitimate user paid many times what an attacker with the same instructions pays. The library now uses ARMv8 SHA-2 and x86 SHA-NI instructions when the CPU has them (checked at run time; portable C otherwise; output unchanged, all test vectors pass), and the PBKDF2 loop no longer copies HMAC states. On the Neoverse-V3 runner, same process, before and after: SHA-256 of 64 bytes 2 824 → 524 cycles; PBKDF2 600 000 iterations **0.532 s → 0.074 s**, against 0.138 s for OpenSSL's PBKDF2. The x86-64 machine used for the tables above has no SHA-NI and keeps the portable path.

### Microcontrollers

The portable library and its test suite cross-compile for Cortex-M3 and Cortex-M4 (`tools/mcu/build_qemu.sh`, `arm-none-eabi-gcc 13.2 -Os`, newlib) and pass under QEMU (mps2-an385 / an386): 1 324 checks, 0 failures on each (the 2 checks not run need a 64-bit `size_t`). Library code 6.6 KB, no static data; largest stack frame 752 bytes (`kci_aead_decrypt`). QEMU gives correctness and size, not speed, and not constant time: on Cortex-M3 the multiply used by the 32-bit Poly1305 is not constant-time (specification section 8).

### Constant time

dudect-style timing tests (Welch t over two input classes; |t| > 4.5 would indicate a leak; `memcmp` is a deliberately leaky control):

| Target | Measurements | max \|t\| | Verdict |
|---|---|---|---|
| aead1500 | 1,000,000 | 0.98 | no leak detected |
| aead1k | 1,000,000 | 1.39 | no leak detected |
| aead64 | 1,000,000 | 1.51 | no leak detected |
| memcmp | 1,000,000 | 8091.84 | leak detected (control, expected) |

ARM64 NEON paths (2026-12-08, Neoverse-V3 runner, gcc, fixed vs random key or input; the first constant-time test on ARM64):

| Target | Measurements | max \|t\| | Verdict |
|---|---|---|---|
| keysetup | 1,000,000 | 0.85 | no leak detected |
| block | 1,000,000 | 2.35 | no leak detected |
| stream512 | 1,000,000 | 1.69 | no leak detected |
| aead64 | 1,000,000 | 1.75 | no leak detected |
| aead1k | 1,000,000 | 1.64 | no leak detected |
| poly1k | 1,000,000 | 1.45 | no leak detected |
| ctmemcmp | 1,000,000 | 0.63 | no leak detected |
| memcmp | 1,000,000 | 22,019 | leak detected (control, expected) |

## 9. Predictions and how they came out

Written before the runs (the statistics battery had one exploratory run first; the table scores the confirmatory run). Deck-recovery predictions (E-009, E-010) are scored in section 5.1. E-012 was designed after E-011's result and is post hoc. The 2026-12-08 rows were each registered before their run; C3-2 (SHA-256 at 64 KiB) was not measured as registered and is left out.

| # | Prediction | Outcome |
|---|---|---|
| E8-1 | no repeated deck; loops balanced; 17.5 ± 0.05 rounds changed per key-bit flip | met (17.499) |
| E8-2 | both ciphers biased at r = 1–3, clean at r = 4 (attacker bits) | **missed in KCI-20's favour**: KCI-20 clean from r = 3 over random keys; ChaCha20 clean at r = 4 |
| E8-3 | key-bit flips: KCI-20 clean at least one round before ChaCha20 | met (r = 3 vs 4) |
| E8-4 | ChaCha's pair transfers; KCI's does not; universal KCI pair below ChaCha | met |
| E8-4 (original) | worst KCI deck above ChaCha's best | missed: 0.131 vs 0.198 (prediction used a v0.3 figure; corrected before the run, next row) |
| E8-4 (amended) | worst KCI deck within ±10 % of ChaCha's best | missed: 0.131 vs 0.198; the 512-start worst case (0.201, spec §4.3) was not hit by 32 random decks |
| E8-5 | no forgery accepted | met |
| E8-6 | statistics: fail at r ≤ 2, pass at r ≥ 3 for both; AES pass; control fail | met |
| E8-7 | x86: faster than OpenSSL ChaCha20-Poly1305 at 16 and 64 B | met (0.96 ×, 0.99 ×) |
| E8-7 | x86: 1.5–3 × its time from 1 KiB | **missed in KCI-20's favour** (1 KiB 1.20, 1500 B 1.10, 4 KiB 1.13, 16 KiB 1.11, 64 KiB 1.11, 1 MiB 1.10, 16 MiB 1.10) |
| E8-7 | at least 1.5 × faster than AES-256-GCM without AES-NI at 1 MiB | met (8.13 × faster) |
| E11-1 | ChaCha20 R = 5, r = 3: at least 120 PNBs, bias measurable | met (235 PNBs) |
| E11-2 | KCI-20, deck known, R = 5, r = 3: PNB count within ±25 % of ChaCha20's; time 0–10 bits above ChaCha20's | PNBs met; time missed (KCI-20 lower at γ ≥ 0.5, an artefact of the fixed threshold, see E-012) |
| E11-3 | wrong backward pick, correct key: bias ≈ 0 for every round and deck | met |
| E11-4 | r = 2 deck-independent bias ≥ 0.1 | met (0.987) |
| E11-5 | R = 6, r = 3: ChaCha20 measurable at 2^24; KCI-20 PNBs within ±25 % | missed (both parts) |
| E12-1 (post hoc) | ChaCha20 R = 5 time ≤ 2^100; R = 6 measurable, 2^120–2^170 | R = 5 missed (136.1; this attack cannot go below ≈ 2^128); R = 6 met (141.5) |
| E12-2 (post hoc) | KCI-20 known deck R = 6: below ChaCha20 by ≥ 5 bits for most decks | **missed, reversed**: all 8 decks at or above ChaCha20 |
| E13-0 | 256 decks: decks 0–7 reproduce E-012 | met |
| E13-1 | Rank correlation of forward bias and cost ≤ −0.6 | **missed** (−0.21) |
| E13-2 | No deck below 2^138.5 | **missed** (min 136.4; 6 decks below 138.5, 41 below ChaCha20's 141.5) |
| E13-3 | 5 – 25 % of decks within 5 bits of ChaCha20 | met (24.6 %) |
| E13-4 | Deck unknown (+18 bits): every deck ≥ 2^155 | **missed narrowly** (154.4) |
| E13-5 | Median cost 165 – 195 | met (176.8) |
| E13-6 | ≤ 15 % of decks unmeasurable | met (8.2 %) |
| E12-3 (post hoc) | KCI-20 mean R = 6 time + 3R within ±10 bits of ChaCha20 | **missed in KCI-20's favour** (195.2 vs 141.5) |
| E12-4 (post hoc) | R = 7, r = 3 at 2^26: nothing measurable | met |
| E12-5 (post hoc) | KCI-20 best PNB-set size within 32 of ChaCha20's | R = 5 met; R = 6 missed (5 of 8 decks) |
| E15-1 | R = 3: best mask multi-bit and ≥ 1.5 × the best single bit, for ChaCha20 and ≥ 6 of 8 decks | met (ChaCha20 2.6 ×; 7 of 8 decks, the eighth 1.4 ×) |
| E19-1 | PNB, multi-bit output mask: a multi-bit mask wins for ChaCha20 and ≥ 6 of 8 decks | met (all) |
| E19-2 | ChaCha20 R = 6 cost improves by 2 – 10 bits | **missed** (44.5 bits worse: 186.0) |
| E19-3 | Deck median change within ±5 bits of ChaCha20's | **missed** (−0.45 vs +44.5) |
| E19-4 | No deck more than 5 bits below ChaCha20's new cost | **missed as written** (169.3 vs 186.0; every deck still ≥ 27.8 bits above ChaCha20's best, 141.5) |
| E19-5 | Deck unknown: unmeasurable at 2<sup>24</sup> | met |
| E15-2 | R = 4: ChaCha20 has a confirmed measurable bias at 2<sup>24</sup> in these families | **missed** (unmeasurable) |
| E15-3 | R = 4: ≥ 6 of 8 known decks no stronger than ChaCha20 (unmeasurable if ChaCha20 is) | met (all 8 unmeasurable) |
| E15-4 | R = 4, deck unknown: unmeasurable | met |
| E15-5 | R = 3, deck unknown: best bias ≤ 0.05 | **missed narrowly** (0.050, confirmed 0.050) |
| E17-1 | related keys: worst \|z\| of pick equality ≤ 5.0 | met (4.1, 4.2) |
| E17-2 | related keys: 3-pick prefix rate within ±5 % of 2<sup>−9</sup>; worst key bit ≤ 1.3 × | met (+0.1 %, +0.4 %; 1.14 ×) |
| E17-3 | related keys: 6-pick prefix hits 192–320 (expected 256) | met (242, 258) |
| E18-1 | PractRand: smallest round count reaching 16 GB without FAIL equal for both ciphers (or one lower for KCI-20) | met (4 for both) |
| E18-5 | PractRand at 3 rounds: KCI-20 fails no earlier than ChaCha20 for ≥ 2 of 3 keys | met (3 of 3: 16 GB, 2 GB, 16 GB vs 2 GB) |
| E18-2 | SmallCrush: smallest passing round count equal for both ciphers (or one lower for KCI-20) | met (3 for both) |
| A6-1…5 | ARM64: timer ≥ 0.9 GHz; Poly1305 ≥ 35 % of AEAD at 64 KiB; keystream ≥ 60 %; per-call fixed cost ≤ 1 500 cycles; no NEON leak with the control detected | met except A6-2 (Poly1305 27 %) |
| E20-1…3 | ARM64 kernel: ≥ 20 stack spills; OpenSSL ChaCha20 ≤ 1.8 cycles/byte (gap ≥ 1.9 ×); 4-way within ±15 % of 8-way | E20-1, E20-3 met; E20-2 missed (2.47 cycles/byte, gap 1.55 ×) |
| C3-1, C3-3 | SHA instructions taken and all tests pass on CI x86 and ARM64; ARM64 PBKDF2 within 1.5 × of OpenSSL | met (0.074 s vs 0.138 s) |
| M-1…3 | Cortex-M3/M4: all checks pass; code 6–10 KB; largest frame ≤ 800 B | met (1 324 checks; 6.6 KB; 752 B) |

## 10. What this evaluation does not show

- **Security.** Passing these tests is necessary, not sufficient. Ciphers that passed every test like these have later been broken.
- **Deck secrecy as a security margin.** Section 5.1 shows the deck can be recovered wherever 3-round output is visible, and nothing beyond; section 5.2 shows it adds 3 bits per round to a PNB attack. It does not show that deck-independent attacks do not exist: section 5.3 found a small deck-independent bias at 3 rounds (gone at 4 at the sample sizes used). Key-dependent components (as in Blowfish or Twofish) complicate analysis; they have also hidden weaknesses before.
- **Reduced-round key recovery.** Only single-differential PNB attacks were measured: with one output bit (section 5.2) and with a column-pair output mask chosen by forward bias alone (section 5.3, E-019), which made the attack more expensive, not cheaper; all with 4096-sample neutrality estimates. The 41 decks that estimate below ChaCha20 at 6 rounds (section 5.2) have not been re-measured, so how much of their 1 – 5 bit gap is noise is open; published ChaCha attacks optimise much further (multiple differentials, linear approximations, better PNB selection) and reach 7 rounds. KCI-20 was not tested against those, and nothing was measurable at 7 rounds for either cipher.
- **Platforms.** Speed was measured on one x86-64 CPU and cloud ARM64 cores; microcontrollers were tested for correctness and size under QEMU only (no speed, no constant-time measurement).

## Appendix: reproducing

```
make analysis
sh tools/analysis/run_evaluation.sh docs/data/<name>
python3 -I tools/analysis/compare_report.py docs/data/<name> bench/perf/results/<ARM64 study>/summary.md
python3 -I tools/docs/build_pdf.py
```

2026-12-08 runs (raw output in `docs/data/2026-12-08-x86_64/`): `kci_compare pnbtail 6 3 24 0 256` (E-013, summarised by `tools/analysis/pnbtail_stats.py FILE 141.5 6`), `kci_compare dlbias 3 20 8` and `dlbias 4 22 8` (E-015), `kci_compare pnbmask 6 3 24 8` (E-019), `kci_compare relkey 262144` (E-017), `tools/analysis/run_batteries.sh` (E-018); ARM64 runs come from `.github/workflows/study.yml`.


All seeds are fixed in the tools, so the analysis numbers reproduce exactly on the same build; speed numbers vary by machine.

