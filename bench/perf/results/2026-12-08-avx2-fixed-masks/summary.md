# E-016: fixed d-rotation masks in the AVX2 kernel (2026-12-08). Tested, not adopted

**Idea.** Since spec v0.5 every loop has ρ1 = 8 and ρ3 = 16, so the 40 per-round byte-shuffle masks of the AVX2 kernel never depend on the key. Yet each SIMD call built them in constant time and wiped them afterwards. The patch (`avx2-fixed-masks.patch`, originally commit `ac06641`) checks once per call whether all d rotations are 8/16. This is true for every KCI-20 key and false for ChaCha mode, so the branch is per mode, never per key. When true, the kernel runs with two loop-invariant mask registers, and the mask part of the schedule is neither built nor wiped. All tests pass with the patch (1370 + 72).

**Method (pre-registered before the run).** Quiet machine (load 0.6), i7-8700T, gcc -O2 with AVX2 dispatch. Both builds are `c3-sha256-hw` 9249ae9, one with the patch and one without. Both harnesses pinned to CPU 3 (`taskset -c 3`), old and new alternated 5 × `kci_perf breakdown 20000`. Raw output: `breakdown-ab.txt`. Medians of 5, cycles:

| Metric | Old | New | New / old | Prediction | Verdict |
|---|---|---|---|---|---|
| AEAD 16 B | 1921 | 1761 | 0.917 | ≤ 0.93 (C1-2) | met |
| AEAD 64 B | 1659 | 1556 | 0.938 | ≤ 0.93 (C1-1) | missed |
| stream 64 KiB | 84381 | 86149 | 1.021 | 0.98–1.02 (C1-3) | missed by 0.001 |
| AEAD 64 KiB | 121883 | 123623 | 1.014 | 0.98–1.02 (C1-3) | met |
| stream fit intercept, 512 B–8 KiB | 548 | 479 | −69 cycles | −120 to −350 (C1-4) | missed |

The pre-registered rule was to keep the change only if C1-1, C1-3 and the dudect check all held. C1-1 and C1-3 missed, so the change was **not adopted**, and dudect (C1-6) was not run.

**Reading it.** The saving is real but small: 70–160 cycles per call, 6–8 % of a short AEAD. The new build's five runs spread more (up to 3.8 % against 0.6 %), so a 1–2 % bulk change cannot be told apart from noise with 5 runs. A retry would need more runs, pinned frequency and the dudect check. The patch is kept here so it can be re-tested.
