# KCI-20 runtime and performance study

`kci_perf.c` measures KCI-20 against the industry-standard ciphers **on the same machine, in the same process, with the same
timer**. The baselines are the system's OpenSSL 3 and libsodium, loaded at run time with `dlopen` (no development headers
needed; nothing to download). Results and the write-up: `results/<date>/summary.md`.

```
sh bench/perf/build.sh                      # 4 builds: {gcc, clang} x {AVX2 dispatch, portable -DKCI_NO_SIMD}, -O2 (project default)
sh bench/perf/run_study.sh 2026-12-06       # the full study (~1 h on an i7-9700); keep the machine idle
python3 -I bench/perf/analyze.py bench/perf/results/2026-12-06
```

Before/after comparisons of a library change use the same harness and protocol: `sh bench/perf/ab_poly1305.sh TAG BASE`
builds this tree and the BASE commit against `kci_perf.c` and interleaves them, then
`python3 -I bench/perf/ab_analyze.py bench/perf/results/TAG` writes `summary.md`, with the predictions checked at the end
(first use: `results/2026-12-06-poly1305-avx2/`, the AVX2 Poly1305).
`CCS=gcc` limits the study to the compilers installed, `EXP=E-002` picks the pre-registered criteria `ab_analyze.py` checks, `TITLE`
names the summary (second use: `results/2026-12-07-poly1305-gcc-spills/`, gcc only).

## What is measured
| Library | Operations |
|---|---|
| KCI (this repo) | KCI-20 raw stream, KCI-20-Poly1305 AEAD encrypt and decrypt, SHA-256, PBKDF2-HMAC-SHA256 (600 000 iterations) |
| KCI engine in ChaCha mode | ChaCha20 stream and ChaCha20-Poly1305 run through the **same KCI code** with ChaCha's rotations, constants and no round constants (the spec §11 kernel cross-check). KCI-20 vs this isolates the **cost of the KCI-20 design**; this vs OpenSSL isolates the **engineering gap**. |
| OpenSSL 3 | ChaCha20, ChaCha20-Poly1305, AES-128-GCM, AES-256-GCM, AES-128-CTR, SHA-256, PBKDF2 |
| libsodium | ChaCha20 (IETF), ChaCha20-Poly1305 (IETF), AES-256-GCM |

Message sizes: 16, 64, 256, 1024, 1500 (Ethernet MTU), 4096, 16 KiB, 64 KiB, 1 MiB, 16 MiB (beyond the 12 MiB L3 cache).
Each message is a complete operation with the key already set up: a fresh nonce/IV setup, the whole message, and the tag
(the way `openssl speed -evp` and SUPERCOP/eBACS count). No additional data (AAD).

## Correctness first
`kci_perf check` runs before any timing: the KCI-20 known-answer block (spec §11); ChaCha20 and ChaCha20-Poly1305 on the
KCI engine must be **bit-identical** to OpenSSL's and libsodium's output at every size; AES-256-GCM OpenSSL = libsodium; every
decryptor must round-trip and must reject a flipped tag; SHA-256 and PBKDF2 KCI = OpenSSL. A failure stops the study.

## Timing protocol
- Timer: `CLOCK_MONOTONIC_RAW` (ns) and `rdtsc` with `lfence` (invariant TSC, 3.0 GHz on the i7-9700).
- Core clock: turbo cannot be turned off under WSL, so each round first measures the core clock with a chain of dependent
  1-cycle `add`s; core cycles/byte = ns x that clock. TSC "cycles" are reference cycles and are reported separately.
- Batches: every (operation, size) cell is calibrated once so one batch takes >= 4 ms (16 MiB cells: one message, 3–80 ms);
  a sample is the batch time / messages. Every output byte is consumed (`volatile` sink) so nothing is optimised away.
- **Randomised interleaved block design:** each round times every cell once, in a fresh random order (seeded per run).
  Slow drift (temperature, background load, frequency) then hits every cell alike instead of biasing one, and two cells of the
  same round are measured seconds apart, so their per-round ratio is a **paired** comparison.
  Pairing mainly guards against bias; it adds little precision on this machine. In E-001 the per-round correlation of the
  KCI-20 and ChaCha20 stream times is only 0.13–0.40, and the IQR of the per-round ratio is 0.62–1.41 times that of the raw
  times. The precision comes from the 300 samples per cell.
- Replication: 5 independent process runs x 60 rounds per build = 300 samples per cell; the 4 builds' runs are interleaved
  with a rotating order. 1 s warm-up before calibration.
- Statistics (`analyze.py`, standard library only): medians with distribution-free 95 % order-statistic CIs; paired
  per-round ratios with sign tests, Holm-adjusted over all comparisons; IQR, run-to-run spread and outlier share (outliers are
  kept); a least-squares fit time = a + b·n for per-message overhead and per-byte cost.

## Other experiments
- **KDF:** PBKDF2-HMAC-SHA256 at 600 000 iterations, KCI vs OpenSSL, alternating in random order, 3 runs x 7 reps per compiler.
- **Multi-core:** 1/2/4/8 threads each encrypting 1 MiB messages for 1 s, total MB/s, 2 runs x 5 reps in random order.
- **Constant time (dudect, Reparaz et al., DATE 2017):** class 0 = fixed input (all-zero key, or equal buffers), class 1 =
  random input, chosen at random per measurement; all inputs are prepared before timing in the same memory layout for both
  classes. Welch's t on the raw timings and after cropping at the 99.9/99/95/90/75/50th percentiles (thresholds from a
  discarded warm-up chunk). 5 000 000 measurements per target. |t| > 4.5: leak likely; > 10: leak. Targets: key setup (deck
  shuffle), one block with a fixed vs random expanded key (key-selected rotations), the 8-block AVX2 stream, a 64-byte AEAD,
  `kci_ct_memcmp`, and plain `memcmp` as the **positive control** that the test must flag.
- **Legacy:** the 2023 Python v2 cipher (`legacy/python/`), if numpy is installed.

## Limits (read before quoting a number)
- One machine: Intel Core i7-9700 (Coffee Lake, AVX2, AES-NI, no AVX-512, no SHA-NI), WSL2 on Windows 11. Turbo and the
  Windows host cannot be fully controlled; the randomised design, run replication and the measured core clock address this
  but do not remove it. Not measured: ARM, AVX-512 CPUs, other OSes, cold-cache behaviour.
- Throughput is single-message, hot cache, no AAD. The OpenSSL/libsodium numbers are their own assembly, not compiled here.
- dudect can show a leak; failing to find one is evidence, not proof, of constant-time behaviour on this CPU.
