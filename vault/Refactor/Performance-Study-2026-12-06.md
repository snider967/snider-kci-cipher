# KCI-20 runtime and performance study (2026-12-06)

Back to [[00-Index]] · [[Performance-Notes]] · [[KCI-Primitive-Design]]

**What:** KCI-20 v0.5 (commit `17c01ac`, branch `v05-rotation-table`) against the industry-standard ciphers, measured on the same machine,
in the same process, with the same timer. The owner asked for the study on 2026-12-06 ("run full runtime and performance analysis and compare
them to the industry standards … scientifically rigorous").
**Data:** `bench/perf/results/2026-12-06/` (raw CSV, `summary.md` with every table, `cells.csv` with every cell's CI). **Method and
limits:** `bench/perf/README.md`. **Tools:** `bench/perf/kci_perf.c`, `run_study.sh`, `analyze.py`.

## Set-up in one paragraph
Intel Core i7-9700 (8 cores, AVX2, AES-NI; no AVX-512, no SHA-NI), WSL2 on Windows 11, High-performance power plan; core clock measured every
round, 3.70–4.50 GHz, median 4.42 GHz (turbo). Baselines: **OpenSSL 3.5.5** and **libsodium 1.0.18** (system packages, their own
assembly), loaded at run time. Four KCI builds: gcc 15.2 and clang 21.1, each with the AVX2 path and the portable C path, `-O2`.
Before any timing, the harness checks that ChaCha20 and ChaCha20-Poly1305 run through the KCI engine are **bit-identical** to OpenSSL's
and libsodium's at every size, plus the KCI-20 known-answer block, round trips, forgery rejection, SHA-256 and PBKDF2: **0 failures** in all
four builds.

**Design:** 21 operations × 10 message sizes (16 B … 16 MiB, including 1500 B, the Ethernet MTU). Every round times every cell once, in a
fresh random order, as one batch of ≥ 4 ms; 60 rounds × 5 separate process runs per build = **300 samples per cell, 560 cells, 168 000
timed batches**. Medians with distribution-free 95 % CIs; comparisons inside a build are **paired per round** (sign test, Holm-adjusted over
300 tests). Measurement noise: median IQR 2.5 % of the median, median run-to-run spread 1.8 % (max 9.4 %, OpenSSL at 16 MiB); typical
CI half-width under 0.5 %.

## 1. Bulk throughput (1 MiB messages, gcc build unless noted)
| Algorithm | Library | MB/s | Core cycles/byte | KCI-20 time ratio (95 % CI) |
|---|---|---|---|---|
| **KCI-20-Poly1305** (AEAD) | KCI, AVX2 | 1 316 (clang 1 369) | 3.35 (clang 3.23) | — |
| ChaCha20-Poly1305 | OpenSSL | 2 602 | 1.70 | 1.98 (1.97–1.98) |
| ChaCha20-Poly1305 | libsodium | 1 807 | 2.44 | ≈ 1.37 |
| AES-256-GCM | OpenSSL | 4 972 | 0.89 | ≈ 3.8 |
| AES-128-GCM | OpenSSL | 6 819 | 0.65 | ≈ 5.2 |
| AES-256-GCM | libsodium | 2 427 | 1.81 | ≈ 1.8 |
| **KCI-20** (raw stream) | KCI, AVX2 | 3 028 (clang 3 567) | 1.45 (clang 1.24) | — |
| ChaCha20 | OpenSSL | 3 768 | 1.17 | 1.24 (1.24–1.25) |
| ChaCha20 | libsodium | 3 307 | 1.33 | ≈ 1.09 |
| AES-128-CTR | OpenSSL | 6 994 | 0.63 | ≈ 2.3 |
| KCI-20-Poly1305 | KCI, portable C | 311 (clang 348) | 14.2 (clang 12.7) | — |
| KCI-20 | KCI, portable C | 358 (clang 412) | 12.3 (clang 10.8) | — |

At 1 MiB, KCI-20's **raw keystream** is within 6 % (clang) to 24 % (gcc) of OpenSSL's hand-written ChaCha20 assembly, and faster per byte than
libsodium 1.0.18's ChaCha20 with clang. **The AEAD is about half OpenSSL's ChaCha20-Poly1305**: the gap is Poly1305 (section 3).
AES-GCM with AES-NI + PCLMULQDQ remains the fastest AEAD on this x86 CPU, as for every software ChaCha-family design.

## 2. The cost of the KCI-20 design is zero
The same KCI code was run with ChaCha20's fixed rotations, constants and no round constants (the spec §11 cross-check mode). KCI-20 / ChaCha20
time ratio, paired per round, every size from 16 B to 16 MiB:

| Build | Stream: range of the 10 medians | AEAD: range of the 10 medians | Unadjusted 95 % CIs excluding 1 (of 20) |
|---|---|---|---|
| gcc AVX2 | 0.996 – 1.003 | 0.997 – 1.006 | 2 (0.996, 1.006) |
| gcc portable | 0.998 – 1.004 | 0.996 – 1.002 | 2 (1.004, 0.996) |
| clang AVX2 | 0.996 – 1.003 | 0.997 – 1.003 | 2 (0.996, 1.003) |
| clang portable | 0.999 – 1.006 | 0.997 – 1.002 | 1 (1.006) |

7 of 80 unadjusted intervals exclude 1 (about 4 expected by chance), in both directions, all within 0.6 %; after the Holm correction only
one remains (gcc AVX2, 256 B AEAD, 1.006, p = 0.01), at the noise floor. **Key-selected loops (the deck), round constants and the v0.5 rotation table cost nothing measurable**, in AVX2 and in portable C.
This confirms the Session 02 prototype result on the real library: the d rotations stay byte shuffles, the b rotations use variable shifts at the
same throughput, and the round constant is one XOR. In MtG terms: the deck is not the problem; the pilot is.

## 3. Where the gap to OpenSSL comes from (engineering, not design)
ChaCha20 on the KCI engine vs OpenSSL, paired ratios (gcc AVX2):

| Size | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| Stream | 2.04 | 2.28 | 4.41 | 4.78 | **5.59** | 2.24 | 1.50 | 1.31 | 1.24 | 1.23 |
| AEAD encrypt | 2.07 | 2.16 | 3.01 | 3.67 | **4.28** | 2.59 | 2.16 | 2.02 | 1.98 | 1.85 |

(All CIs ± 0.01; Holm p < 1e-80.) Three separate causes:
1. **Medium messages (256 B – 4 KiB):** the AVX2 path only takes groups of 8 blocks (512 B); everything else runs one block at a time in scalar
   code. 1500 B = 2 groups + a 476-byte scalar tail, which is why 1500 B is *slower* than 1 KiB per byte (stream 506 vs 688 MB/s). OpenSSL
   has 1-, 2- and 4-block SIMD paths. A 4-block SSE/AVX2 path for tails would close most of this.
2. **Poly1305:** KCI's AEAD costs 3.35 cpb against 1.45 cpb for its stream, so Poly1305 takes ≈ 1.9 cpb (scalar, 44-bit limbs). OpenSSL's
   AVX2 Poly1305 takes ≈ 0.5 cpb (1.70 − 1.17). A vectorised Poly1305 (already the "next step" in [[Performance-Notes]]) would move the AEAD
   from ≈ 1 300 to an estimated ≈ 2 200 MB/s.
3. **Bulk keystream:** 1.24 × with gcc, 1.06 × with clang — compiler scheduling of intrinsics versus hand-written assembly. Small.

**Per-message cost** (16-byte message, median): KCI-20-Poly1305 ≈ 615 ns (≈ 2 700 cycles) vs OpenSSL ChaCha20-Poly1305 ≈ 300 ns,
AES-256-GCM ≈ 130 ns. KCI decrypt is two-pass (authenticate, then decrypt, so nothing is released before the tag check): +15 % at 16–64 B,
+2–4 % at 1–4 KiB, no measurable cost from 16 KiB.

## 4. Builds
| Comparison (time ratio) | 64 B | 1 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|
| portable / AVX2, AEAD, gcc | 1.00 | 1.57 | 4.14 | 4.23 | 4.05 |
| portable / AVX2, stream, gcc | 0.99 | 1.94 | 8.08 | 8.46 | 7.80 |
| clang / gcc, AVX2 stream | 0.83 | 0.94 | 0.85 | 0.85 | 0.88 |
| clang / gcc, AVX2 AEAD | 0.88 | 0.96 | 0.96 | 0.96 | 0.98 |
| clang / gcc, portable stream | 0.84 | 0.88 | 0.87 | 0.87 | 0.87 |

The AVX2 path is 8–8.5 × the portable code for bulk keystream (8 blocks per pass) and 4 × for the AEAD (Poly1305 is not vectorised).
**clang is 4–17 % faster than gcc** for KCI in every configuration; the project's CI and default build use `cc` (gcc on Linux).

## 5. Multi-core scaling (1 MiB AEAD messages, independent per thread)
| | 1 thread | 8 threads | Efficiency |
|---|---|---|---|
| KCI-20-Poly1305, AVX2 | 1 329 MB/s | **10 141 MB/s** | 0.95 |
| KCI-20-Poly1305, portable | 315 | 2 452 | 0.97 |
| OpenSSL ChaCha20-Poly1305 | 2 599 | 19 387 | 0.93 |
| OpenSSL AES-256-GCM | 5 034 | 37 676 | 0.94 |
| libsodium ChaCha20-Poly1305 | 1 833 | 13 845 | 0.94 |

KCI scales linearly (no shared state between messages); efficiency below 1 is the lower all-core turbo, the same for every library.

## 6. Password KDF and SHA-256
PBKDF2-HMAC-SHA256 at 600 000 iterations (the CLI default), 21 paired repetitions per compiler:
KCI **0.452 s** (gcc; clang 0.438 s) vs OpenSSL **0.214 s**: KCI takes **2.11 ×** (95 % CI 2.108–2.116; clang 2.05 ×). KCI's SHA-256 is
2.6 × slower than OpenSSL's for long inputs (20.3 vs 7.7 cpb; OpenSSL uses SIMD message scheduling; this CPU has no SHA-NI).
**Security meaning:** an attacker with OpenSSL-class code tests a password guess in 0.21 s of CPU, while the user waits 0.45 s, so the
600 000 iterations give the work of ≈ 285 000 iterations from the attacker's side. The OWASP 2023 figure for PBKDF2-HMAC-SHA256 is 600 000
iterations of *efficient* code. Options (owner decision): a faster SHA-256 (AVX2 message schedule / SHA-NI where present), or more
iterations to compensate, or a memory-hard KDF (Argon2id / scrypt) in a later file format.

## 7. Constant time (dudect)
Welch's t between a fixed-input class and a random-input class, 5 000 000 measurements per target, raw and 6 percentile crops
(threshold |t| > 4.5):

| Target | AVX2 build max abs t | Portable build max abs t |
|---|---|---|
| Key setup (deck shuffle + expansion): all-zero key vs random keys | 2.66 | 1.77 |
| One block, fixed vs random expanded key (key-selected rotations) | 1.74 | 2.06 |
| 512-byte stream (AVX2 8-block path), fixed vs random key | 2.44 | 1.61 |
| 64-byte AEAD, fixed vs random key | 2.64 | 1.67 |
| `kci_ct_memcmp`, 4 KiB, equal vs differing buffers | 2.25 | 2.36 |
| **Positive control:** C library `memcmp`, same classes | **17 392** | **17 647** |

No leak detected in any KCI target; the control is flagged at |t| ≈ 17 000, so the test has the power to see a timing difference far smaller
than an early-exit compare. This is evidence, not proof, on this CPU (dudect cannot prove absence; other CPUs may differ; variable-count
rotates and shifts are on Intel's list of data-operand-independent-timing instructions).

## Conclusions
1. **The KCI-20 design has no runtime cost over ChaCha20** (ratio 1.000 ± 0.006 at every size, every build). The key-dependent loop
   selection is free.
2. **KCI-20's bulk keystream is in the industry range** (1.24–1.45 cpb vs OpenSSL ChaCha20 1.17, libsodium 1.33).
3. **KCI-20-Poly1305 is about half the speed of OpenSSL's ChaCha20-Poly1305** and 1.4 × slower than libsodium's, entirely from
   implementation: scalar Poly1305, and no SIMD path for 1–7-block tails (worst at 1500 B: 4.3 ×). Neither touches the cipher's design.
4. **The password KDF is 2.1 × slower than OpenSSL**, which halves its effective strength against an optimised attacker.
5. **No timing leaks found**, with a working positive control.
6. Measurement quality: 300 samples per cell, CI half-widths mostly < 0.5 %, 0 correctness failures.

**Candidate follow-ups (owner decisions, none started):** AVX2 Poly1305; a 1–4-block SIMD tail path; SHA-256 speed for the KDF or a
KDF change; building releases with clang; repeat the study on ARM64 (CI runners are free, D-025) and on an AVX-512 machine if one is
available. Not measured here: the 2023 Python cipher (needs numpy; not installed), cold-cache and AAD-heavy workloads.
