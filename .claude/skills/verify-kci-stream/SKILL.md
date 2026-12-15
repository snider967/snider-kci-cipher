---
name: verify-kci-stream
description: Exhaustive bounded check that kci_stream_xor (src/core/kci_stream.c) uses every keystream byte exactly once and in order, never lets the 32-bit block counter wrap, and refuses exactly the calls that would run past it — across call splits, the AVX2, NEON and portable paths, and start counters near 2^32. Use before landing any change to src/core/kci_stream.c, to the SIMD sizes or kci_simd_* helpers in src/core/kci_internal.h, or to the kci_avx2_xor / kci_neon_xor contract.
---

# verify-kci-stream

**Property.** Over any sequence of `kci_stream_xor` calls on one stream, output byte *p* is input byte *p* XOR keystream byte *p* mod 64 of block *ctr0* + *p*/64. No block counter at or past 2^32 is ever computed. A call returns `KCI_ERR_LIMIT` exactly when it would run past the last counter, and then writes nothing.

**Harm if broken.** Keystream reuse is a two-time pad: XOR of two ciphertexts gives XOR of two plaintexts. Wrapping the counter does the same at 256 GiB, a length no unit test reaches.

## Does my change need this?

Run it if the diff touches any of:
- `src/core/kci_stream.c` (all of it: `kci_stream_init`, `kci_raw_init`, `kci_stream_xor`);
- in `src/core/kci_internal.h`: `KCI_SIMD_GROUP_BYTES`, `KCI_SIMD_MIN_BYTES`, `KCI_SIMD_TAIL_SCALAR`, `kci_simd_available`, `kci_simd_xor`, the `kci_avx2_xor` / `kci_neon_xor` / `kci_block_words` comments (their contracts are modelled), or the `kci_stream` struct;
- `src/simd/kci_avx2.c` or `src/simd/kci_neon.c` in a way that changes how many blocks they compute or what goes into `last[]` (the check assumes their documented contract; the KAT and SIMD-vs-portable tests in `tests/test_kci.c` check the kernels themselves).

Quick test: `git diff --stat <base> -- src/core/kci_stream.c src/core/kci_internal.h src/simd/`.

## Run

```sh
sh tests/formal/run.sh        # from the repo root; needs gcc; about 2 minutes on one core
```

On Windows run it inside WSL: `wsl -e sh tests/formal/run.sh`. Exit 0 = pass, 1 = a property failed, 2 = setup problem (build failed, or the scaling guard below tripped).

## What it checks, and the bounds

`tests/formal/stream_enum.c` `#include`s the real `src/core/kci_stream.c` and runs it unchanged over every case in four configurations:

| Config | Block | SIMD group / min / scalar tail | Call lengths (3 calls) |
|---|---|---|---|
| SCALED x86-64 | 4 B | 8 blocks / 1 block+1 / 0 | every triple, total ≤ 25 blocks |
| SCALED NEON | 4 B | 4 blocks / 2 blocks+1 / 2 blocks | every triple, total ≤ 25 blocks |
| REAL x86-64 | 64 B | 512 / 65 / 0 (library values) | all triples of 0,1,63,64,65,127,128,129,255,256,257,511,512,513 |
| REAL NEON | 64 B | 256 / 129 / 128 (library values) | same |

All four configurations use start counters ctr0 = 0, 1 and 2^32−40 … 2^32−1. On x86-64 they cover SIMD available and not available, where "not available" is also the portable build; NEON is always on. The NEON configurations model the AArch64 build on an x86 host: `kci_simd_*` and `KCI_HAVE_NEON` are redefined in the harness.

Why this covers more than it looks:
- **Data values.** `kci_stream_xor` branches only on lengths, counters and the SIMD choice, never on data. Four passes tag each keystream byte, then each input byte, with the low and high byte of its own stream position, so any byte taken from the wrong place shows.
- **Start counter.** ctr0 is used only in comparisons with 2^32. Below 2^32−40, every stream in scope behaves as it does at ctr0 = 0.
- **Scaling.** The scaled configurations are sound only because `kci_stream.c` takes every size from the named constants. `run.sh` refuses to run (exit 2) if a numeric literal other than 0, 1, 3, 4 or 32 appears in that file's code.

**Not covered:**
- The ChaCha-style block function and the AVX2/NEON kernels. They are replaced by their documented contracts in `kci_internal.h`; `tests/test_kci.c` (KATs, SIMD vs portable) covers them.
- More than 3 calls, or more than 25 blocks scaled / 3 × 513 bytes real.
- Concurrency (a `kci_stream` is single-owner).
- Wiping of `scratch`/`ks`, since `kci_wipe` is a no-op here.
- AEAD (`kci_aead.c`), which has its own SIMD path (`KCI_SIMD_SHORT_MIN`).

## Reading a failure

Each failing configuration prints up to 10 lines like:

```
FAIL P2 block counter at or past 2^32 computed: pass 1, simd 1, ctr0 2^32-7, lengths 0 0 5, call 3
```

Read it as: start the stream at counter 2^32−7 with SIMD on, call `kci_stream_xor` with lengths 0, 0, 5. On call 3 the code computed a block counter ≥ 2^32. In the SCALED configurations a block is 4 bytes. To get the real-size case, write each length as whole blocks plus a remainder and use 64-byte blocks (5 = 1 block + 1 → 65 bytes); check that case with the REAL config or a unit test.

- `P1 …wrong keystream or input byte` means keystream reuse, skip or misplacement. `pass 1/2` means keystream positions; `pass 3/4` means input positions.
- `P3 call within the limit refused` / `call past the last counter not refused` / `refused call wrote output` means the length check at the top of `kci_stream_xor` is wrong.

**Real bug or modelling error?** First check whether the change legitimately altered a contract. For example, a new SIMD group size or tail rule must be reflected in the `#if MODEL_NEON` block of `stream_enum.c`, and a kernel that now computes a different number of blocks needs `simd_contract`. If the harness matches the documented contract and it still fails, it is a bug in `kci_stream.c`: report the case. Never widen the bounds or loosen a check to make it pass.

## Keeping it in step

Coverage record:
- **Checked code:** `src/core/kci_stream.c` — `kci_stream_init`, `kci_stream_xor` (all paths).
- **Modelled contracts:** `kci_block_words`, `kci_avx2_xor`, `kci_neon_xor`, `kci_simd_available`, `kci_simd_xor`, SIMD sizes. All are in `src/core/kci_internal.h`.
- **Sync commit:** `279cd87` (last change to `kci_stream.c` / `kci_internal.h`; harness confirmed against it on 2026-12-14).

When either file changes after the sync commit, reread the diff against the modelled contracts and update `stream_enum.c` if a contract changed. Run the check, and move the sync commit forward only once the harness describes the code at the new commit. `/maintain-formal-verification-skill` walks through this.

Each property has been seen to fail on a broken `kci_stream.c` (2026-12-14):
- **P1:** `next_ctr += n / KCI_BLOCK_BYTES` after the SIMD call, which drops the round-up.
- **P2:** `<= KCI_CTR_END + gb` in the SIMD-tail guard.
- **P3:** `len >= avail` in the limit check.
