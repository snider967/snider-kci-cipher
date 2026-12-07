---
title: "KCI-20 Evaluation"
subtitle: "Measured against ChaCha20 and AES: where KCI-20 differs, where it is level, where it is behind"
date: "2026-12-07"
---

# KCI-20 Evaluation

> **Read this first.** These are measurements of an unreviewed hobby cipher, made by its own authors. They can show that KCI-20 behaves like a sound ARX cipher in the tests we ran, and where it is faster or slower, but they **cannot show that KCI-20 is secure**. No test here replaces outside cryptanalysis. For real data, use ChaCha20-Poly1305 or AES-GCM.

Every number below is computed by `tools/analysis/compare_report.py` from the raw outputs in `docs/data/2026-12-07-x86_64/` (and, for ARM64, `bench/perf/results/`). The predictions were written down before the runs (section 9 scores them). Specification: [KCI-20 Specification](KCI-20-Specification.md).

## 1. Summary

| Property | KCI-20 | ChaCha20 | Comparison |
|---|---|---|---|
| Round function per key | one of 2⁶⁰, dealt from the key | one, fixed | **unique to KCI-20** |
| Distinct schedules among 1,000,000 keys | 1,000,000 | 1 | **unique to KCI-20** |
| Rounds until a one-bit key change is invisible (bias test) | 3 | 4 | **KCI-20 one round ahead** |
| Rounds until a counter/nonce bit change is invisible, random keys | 3 | 4 | KCI-20 ahead on average over keys (section 4) |
| Best 3-round distinguisher, attacker picks the best pair for one schedule | 0.131 (worst of 32 decks) | 0.198 (every key) | KCI-20 lower |
| Same distinguisher used on other keys | 0.0005 (noise: 0.0029) | 0.197 | **only ChaCha's carries over** |
| Rounds before the statistical battery passes | 3 | 3 | level |
| 3-round minimum trail weight (SAT), differential / linear | 12 / 6 for every deck start | 12 / 6 | level |
| Forgeries accepted (AEAD) | 0 of 2,237,143 | — | as required |
| AEAD time vs OpenSSL ChaCha20-Poly1305, x86-64, 16 B / 1 MiB | 0.96 × / 1.10 × | 1 × | faster for tiny messages, 10% slower for bulk |
| AEAD speed vs AES-256-GCM without AES hardware, x86-64, 1 MiB | 8.1 × faster | — | **KCI-20 faster** |
| AEAD time vs OpenSSL ChaCha20-Poly1305, ARM64 (gcc), 16 B / 1 MiB | 0.83 × / 1.47 × | 1 × | faster for tiny messages, 47% slower for bulk |

**In one paragraph.** KCI-20's defining difference is real and measurable: each key gets its own round function, a one-bit key change re-deals most of the schedule, and a reduced-round distinguisher tuned to one key's schedule does not carry over to other keys, while ChaCha20's carries over to every key. On the standard measures of an ARX core (rounds to randomness, trail weights, statistical tests) KCI-20 is level with ChaCha20, as designed, not better. In speed it matches or beats OpenSSL's ChaCha20-Poly1305 for very short messages and is behind for bulk data (about 10 % on x86-64 with AVX2, about 45 % on ARM64), where OpenSSL uses hand-written assembly. On a CPU without AES instructions it is several times faster than AES-256-GCM.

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

**Limits.** This is single-bit, first-order and forward only. Multi-bit differences, linear approximations, the backward (PNB) direction and attacks that recover the deck first were not measured. Whether deck secrecy adds real security against a determined attacker is open.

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

**Reading it.** Full KCI-20, ChaCha20 and AES pass; the control fails; KCI-20 and ChaCha20 both fail at 1–2 rounds and pass from 3. These tests are a sanity check only: they cannot tell a good cipher from a merely well-mixed one (3 rounds already pass, while section 4 shows 3 rounds are not random for a fixed key).

## 7. Trail bounds (from the design work)

SAT models of the round function (`tools/analysis/kci_trails.py`) bound the minimum weight of any differential and linear trail. At 3 rounds every one of the 512 possible deck starts has minimum differential weight 12 and linear weight 6, exactly ChaCha20's values; the v0.5 rotation table was chosen so that no start is lighter. 4-round and nonce-only 2-round lower bounds are level with ChaCha20 (time-limited runs). KCI-20 is level here by construction.

## 8. Speed

### x86-64

![AEAD encryption cost by message size on x86-64. Lower is faster.](img/speed-x86.svg)

| Size | KCI-20-Poly1305 | ChaCha20-Poly1305 (OpenSSL) | AES-256-GCM, AES-NI (OpenSSL) | AES-256-GCM, no AES-NI (OpenSSL) |
|---|---|---|---|---|
| 16 B | 91.46 | 95.60 | 58.37 | 131.45 |
| 64 B | 24.01 | 24.28 | 15.25 | 61.85 |
| 256 B | 7.17 | 8.07 | 4.67 | 22.77 |
| 1 KiB | 3.56 | 2.98 | 1.84 | 16.93 |
| 1500 B | 3.18 | 2.88 | 1.60 | 16.93 |
| 4 KiB | 2.25 | 1.98 | 1.11 | 15.59 |
| 16 KiB | 1.95 | 1.75 | 0.95 | 15.22 |
| 64 KiB | 1.87 | 1.69 | 0.89 | 15.13 |
| 1 MiB | 1.86 | 1.68 | 0.88 | 15.13 |
| 16 MiB | 2.01 | 1.83 | 0.95 | 15.19 |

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

### Constant time

dudect-style timing tests (Welch t over two input classes; |t| > 4.5 would indicate a leak; `memcmp` is a deliberately leaky control):

| Target | Measurements | max \|t\| | Verdict |
|---|---|---|---|
| aead1500 | 1,000,000 | 0.98 | no leak detected |
| aead1k | 1,000,000 | 1.39 | no leak detected |
| aead64 | 1,000,000 | 1.51 | no leak detected |
| memcmp | 1,000,000 | 8091.84 | leak detected (control, expected) |

## 9. Predictions and how they came out

Written before the runs (the statistics battery had one exploratory run first; the table scores the confirmatory run).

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
| E8-7 | x86: 1.5–3 × its time from 1 KiB | **missed in KCI-20's favour** (1 KiB 1.20, 1500 B 1.10, 4 KiB 1.13, 16 KiB 1.11, 64 KiB 1.11, 1 MiB 1.10, 16 MiB 1.10) |
| E8-7 | at least 1.5 × faster than AES-256-GCM without AES-NI at 1 MiB | met (8.13 × faster) |

## 10. What this evaluation does not show

- **Security.** Passing these tests is necessary, not sufficient. Ciphers that passed every test like these have later been broken.
- **Deck secrecy as a security margin.** Section 5 shows precomputed single-bit distinguishers do not transfer, but not that an attacker cannot recover the deck, nor that deck-independent attacks do not exist. Key-dependent components (as in Blowfish or Twofish) complicate analysis; they have also hidden weaknesses before.
- **Reduced-round key recovery.** No PNB-style or other key-recovery attack was attempted. ChaCha20's best published attacks reach about 7 of 20 rounds; KCI-20's equivalent is unknown.
- **Platforms.** Speed was measured on one x86-64 CPU and one cloud ARM64 core; microcontrollers were not measured.

## Appendix: reproducing

```
make analysis
sh tools/analysis/run_evaluation.sh docs/data/<name>
python3 -I tools/analysis/compare_report.py docs/data/<name> bench/perf/results/<ARM64 study>/summary.md
python3 -I tools/docs/build_pdf.py
```

All seeds are fixed in the tools, so the analysis numbers reproduce exactly on the same build; speed numbers vary by machine.

