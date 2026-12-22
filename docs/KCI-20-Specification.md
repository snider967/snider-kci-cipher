---
title: "KCI-20 Specification"
subtitle: "Version 0.6 — a stream cipher whose key chooses the loops it plays"
date: "2026-12-22"
---

# KCI-20 Specification, version 0.6

> **Warning.** KCI-20 is an original cipher. It has had no outside review. It is a research and hobby design: do not use it to
> protect real data. Use ChaCha20-Poly1305 or AES-GCM for that.

| Item | Value |
|---|---|
| Version | 0.6 (file format 4) |
| Date | 2026-12-22 |
| Reference implementation | portable C11 library `libkci` in this repository, plus AVX2 (x86-64) and NEON (AArch64) paths |
| Independent check | `tools/kci_ref.py` (pure Python; reproduces every test vector in section 11) |
| Evaluation | [KCI-20 Evaluation](KCI-20-Evaluation.md): measurements against ChaCha20 and AES |
| License | Apache License 2.0 |

## 1. Overview

KCI-20 is a 256-bit-key stream cipher built from add-rotate-xor (ARX) operations on a 4 × 4 matrix of 32-bit words. It is named
after the Magic: The Gathering card *Krark-Clan Ironworks* (KCI) and its artifact "loops". It began as a 2023 Python cipher whose key
picked which combo to run.

**The key chooses the loops.** There are 8 loops. Each loop has its own rotation amounts and its own round constant. During key setup,
the key deals a secret **deck**: one loop for each of the 20 rounds. That makes 8²⁰ = 2⁶⁰ possible round functions, and each key runs one
of them. A fixed-schedule cipher such as ChaCha20 runs the same round function for every key.

The design keeps that property safe and fast:

- **The loop choice changes data, never code.** Every round runs the same instructions. The deck only decides which rotation counts and
  round constant are loaded. There are no secret branches, secret memory indexes or secret loop bounds (section 8).
- **The deck is dealt once per key, not per block.** Every block under one key uses the same schedule, so SIMD code processes 4 or 8 blocks
  with one shared set of rotation counts.
- **The rotations stay cheap.** The two rotations on the *d* word are whole bytes (8 and 16 bits in every loop). The two rotations on the
  *b* word are key-chosen; the per-lane variable shifts of AVX2 and NEON cost the same as fixed shifts.

The modes are standard: counter-mode encryption, and authenticated encryption (AEAD) with the RFC 8439 Poly1305 composition. A
password front end (PBKDF2-HMAC-SHA256) and a file format complete the design.

**What is borrowed and what is new.** Borrowed from general ARX practice: the 4 × 4 word state, column and diagonal rounds, the
feed-forward and the RFC 8439 AEAD composition. New in KCI-20: the key-chosen loop schedule, the 8 loop rotation sets, the loop round
constants (from the 2023 loop table), the deck-dealing key setup, the state "zones" and constants, the password front end and the file format.

KCI-20 is **not** ChaCha20: its output differs, its structure depends on the key, and ChaCha's security analysis does not carry over
automatically. Section 12 summarises the analysis done so far.

## 2. Notation

| Symbol | Meaning |
|---|---|
| `a + b` | addition modulo 2³² |
| `a ^ b` | bitwise exclusive or |
| `a <<< n` | rotation of a 32-bit word left by n bits |
| `LE32(x)` | the 4-byte little-endian encoding of a 32-bit word; all words are little-endian on every target |
| `S[0..15]` | the 16-word state |
| `‖` | concatenation |

## 3. Parameters

| Item | Value |
|---|---|
| Key | 256 bits (32 bytes) |
| Nonce | 96 bits (12 bytes) |
| Block counter | 32 bits; counter 0 is reserved for the AEAD MAC key, so a message has at most 2³² − 1 blocks (≈ 256 GiB) per (key, nonce). Implementations must refuse longer input. |
| Block | 64 bytes (16 words) |
| Rounds | 20, each playing one key-chosen loop |
| Deck | 20 picks × 3 bits = 60 bits, dealt from the key: 2⁶⁰ round functions |
| AEAD tag | 128 bits |

## 4. The block function

### 4.1 State layout ("zones")

| Row | Words | Zone | Contents |
|---|---|---|---|
| 0 | S0–S3 | Stack | the domain's constants (below) |
| 1 | S4–S7 | Battlefield | key words 0–3 |
| 2 | S8–S11 | Hand | key words 4–7 |
| 3 | S12–S15 | Library | S12 = block counter, S13–S15 = nonce words 0–2 |

Key word *i* is the little-endian word at key bytes 4*i* … 4*i* + 3; nonce words likewise.

Each use of the block function has its own stack constants (ASCII, read as four little-endian words):

| Domain | String | Words |
|---|---|---|
| AEAD (MAC key and message keystream) | `"KCI 256-bit loop"` | `2049434b 2d363532 20746962 706f6f6c` |
| Raw stream mode | `"KCI 256-bit raw!"` | `2049434b 2d363532 20746962 21776172` |
| Key setup (dealing the deck) | `"KCI shuffle deck"` | `2049434b 66756873 20656c66 6b636564` |

### 4.2 Key setup: dealing the deck

Once per key:

1. Run the block function (sections 4.1 and 4.3–4.5) with the **key-setup constants**, counter 0, nonce 0, and the fixed public setup schedule
   s_r = r mod 8 (loops 0…7, 0…7, 0…3). Call the output words W0 … W15.
2. Deal 3 bits per round from W0 and W1: `s_r = (W[r div 10] >> (3 × (r mod 10))) & 7`, for r = 0 … 19. This is the key's **deck**.
3. Expand the deck into a per-key round table: for each round, the rotation set ρ[s_r] and the round constant RC(r, s_r). Read ρ[s_r]
   with a constant-time select (scan all 8 rows and mask), so no memory index depends on the secret.
4. Wipe W and the deck. Keep only the expanded round table, inside the key context.

The key-setup constants differ from both encryption domains, so no keystream block equals the setup block. Key setup costs one block.

### 4.3 The activation A_ρ(a, b, c, d) and the eight loops

The quarter round, called an *activation*, uses the loop's rotation set ρ = (ρ1, ρ2, ρ3, ρ4):

```
a += b;  d ^= a;  d <<<= ρ1        (ρ1 = 8 in every loop)
c += d;  b ^= c;  b <<<= ρ2
a += b;  d ^= a;  d <<<= ρ3        (ρ3 = 16 in every loop)
c += d;  b ^= c;  b <<<= ρ4
```


The normative rotation table (v0.6, table v06d). Each loop is a KCI combo from the 2023 code; `packed[s]` encodes that combo's loop vector
(below the table). The combos and `packed[s]` are unchanged since v0.2; the rotations are new in v0.6 (every loop differs from v0.5).

| Loop s | Pieces | ρ1 | ρ2 | ρ3 | ρ4 | packed[s] |
|---|---|---|---|---|---|---|
| 0 | KCI, Trawler, Myr ×2, Mox Opal | 8 | 11 | 16 | 3 | `0x02253250` |
| 1 | KCI, Trawler, Spine, Mind Stone, Chromatic Star, Mox | 8 | 25 | 16 | 25 | `0x046a0aa1` |
| 2 | KCI, Trawler, Myr, Chromatic Star ×2, Mox | 8 | 13 | 16 | 10 | `0x04593691` |
| 3 | KCI, Trawler, Myr, Chromatic Star, Mox | 8 | 11 | 16 | 14 | `0x03580771` |
| 4 | KCI, Trawler ×2, Myr, Mox | 8 | 5 | 16 | 21 | `0x044a55a0` |
| 5 | KCI, Trawler ×2, Spine, Ichor Wellspring, Mox ×2 | 8 | 13 | 16 | 17 | `0x058d49d2` |
| 6 | KCI, Trawler, Myr, Chromatic Sphere ×2, Mox | 8 | 13 | 16 | 23 | `0x04493690` |
| 7 | KCI, Trawler, Myr, Pyrite Spellbomb, Mox | 8 | 13 | 16 | 31 | `0x04490770` |

Rules every loop meets: ρ1 = 8 and ρ3 = 16; ρ2 and ρ4 are not multiples of 8; at least one of them is odd. (In v0.5 ρ2 and ρ4 also
differed in every loop; loop 1 of v0.6 has ρ2 = ρ4 = 25, and that loop is behind the bias-bar miss recorded below.)

**Where the table comes from.** The v0.5 table came from a deterministic search (`tools/analysis/kci_rotsearch.c`) that accepted a
candidate set only if every possible 3-round deck start (all 8³ = 512) is no weaker than ChaCha20 at 3 rounds: in single-bit differential
bias, and in SAT-proven minimum trail weight (12 differential, 6 linear). Raw output of that search and the trail runs: `docs/data/2026-12-05-design/`.
The v0.6 table is the candidate called v06d. It came from a local search on the estimated cost of the 6-round probabilistic-neutral-bit
key-recovery attack (evaluation report, section 5.2): starting from the first v0.6 candidate (v06c, `kci_rotsearch retune3`, D-061, which
failed its held-out test E-023), one rotation was changed at a time over the ranges `kci_rotsearch` draws its candidates from (ρ1, ρ3 ∈ {8, 16, 24}; ρ2, ρ4 from 1 to 31), with none of the rules it then applies to them and no 3-round bar, and a table scored by its worst tuning deck
(`tools/analysis/v06d_search.py`, `v06d_confirm.py`; D-067 to D-069). The winner was frozen on 2026-12-16 (`docs/data/v06d-frozen.txt`,
D-070) before its held-out evaluation on 64 keys the search had never seen (E-025). It did not meet the acceptance bar registered for v0.6,
no held-out deck below ChaCha20's 6-round cost (D-054): 4 of 64 decks fell below it, by at most 0.8 bits. It was adopted on that record
(D-076, section 13). After adoption it was run through the v0.5 selection bars (E-028, pre-registered, `docs/data/2026-12-19-x86_64/`):
every one of its 512 deck starts proves the trail weights 12 and 6, but 6 of the 512 exceed ChaCha20's 3-round single-bit bias
(worst start (1,1,1), 0.34 against 0.21), every one of them playing loop 1 in round 2 or 3. So v0.6's table meets the trail half of
the rule its predecessor was chosen by and not the bias half; the bias is gone at 4 rounds. The table is not edited on that result;
whether a v0.7 table is searched from both criteria is open (D-078). A pre-registered follow-up on loop 1 alone (E-029,
`docs/data/2026-12-21-x86_64/`) measured v06d with only loop 1 replaced. The miss follows loop 1's ρ2 = 25, with every allowed ρ4 and not
only with the equal pair. With ρ2 = 11 and ρ4 left at 25, the rotations loop 1 had from v0.3 until the v06d search, no start exceeds
ChaCha20's bias at 2¹⁴ or 2¹⁸ samples and the 169 starts that play loop 1 still prove the trail weights 12 and 6 (the other 343 do not
play loop 1 and were proven in E-028); twelve other values of ρ2 also meet the bias bar (their trail weights were not run) and
fourteen miss it. E-029 measured nothing at 6 rounds, and no 6-round figure exists for v06d with that loop 1. E-029 adopted nothing: the
table above is unchanged, and what follows is the owner's decision, still open (D-079 left it to be decided after the result).
**The table itself is normative; the searches document where it came from.**

**The loop vectors behind `packed[s]`.** `packed[s] = cd | mpil<<4 | msil<<8 | nmp<<12 | gat<<16 | tos<<20 | sos<<24`, built from the 2023 cipher's per-iteration loop vector
(cd, mpil, msil, nmp, gat, tos, sos), each entry ≤ 13:

| Loop | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| vector | 0,5,2,3,5,2,2 | 1,10,10,0,10,6,4 | 1,9,6,3,9,5,4 | 1,7,7,0,8,5,3 | 0,10,5,5,10,4,4 | 2,13,9,4,13,8,5 | 0,9,6,3,9,4,4 | 0,7,7,0,9,4,4 |

### 4.4 Round r (r = 0 … 19), playing loop s = s_r

```
S[r mod 4] ^= RC(r, s)
if r is even:  A(0,4,8,12)  A(1,5,9,13)  A(2,6,10,14)  A(3,7,11,15)      column round
if r is odd:   A(0,5,10,15) A(1,6,11,12) A(2,7,8,13)   A(3,4,9,14)       diagonal round
RC(r, s) = packed[s] + (r + 1) × 0x9E3779B9   (mod 2³²)
```

where every activation `A` uses the rotation set of loop s. The `(r + 1) × φ` term (φ = the golden-ratio constant) keeps the round constants
distinct when a deck repeats a loop. The constants are public per (r, s), but which one is used follows the secret deck. They break slide and
rotational symmetries and remove the all-zero fixed point.

### 4.5 Output

```
block(key, counter, nonce) = LE32(P(S_in)[0] + S_in[0]) ‖ … ‖ LE32(P(S_in)[15] + S_in[15])
```

P is the 20 rounds under the key's deck, and S_in is the initial state. The feed-forward (adding the input back) keeps the rounds from being run
backwards from known keystream.

## 5. Raw stream mode

```
keystream = block_raw(key, 1, nonce) ‖ block_raw(key, 2, nonce) ‖ …
ciphertext = plaintext ^ keystream          (decryption is the same operation)
```

`block_raw` is the block function with the raw-mode constants, so the raw and AEAD keystreams never coincide. A final partial block uses the
leading bytes of its keystream block. Counters start at 1, which gives both modes the same length limit.

- **Never reuse a (key, nonce) pair.** With random 96-bit nonces this stays safe for about 2³² messages per key.
- Raw mode has **no integrity**: flipping a ciphertext bit flips the same plaintext bit. Prefer AEAD.

## 6. Password front end

`key = PBKDF2-HMAC-SHA256(password, salt, iterations, 32 bytes)`, then the key deals its deck (section 4.2). Salt: 16 random
bytes per file. Default iterations: 600 000 (stored in the header); decryption refuses fewer than 100 000.

## 7. AEAD mode (the default)

The RFC 8439 composition with KCI-20 in place of ChaCha20:

1. `otk` = the first 32 bytes of `block(key, 0, nonce)` (AEAD constants): the Poly1305 one-time key.
2. Encrypt with the AEAD-domain keystream from counter 1 (as section 5, with the AEAD constants).
3. `tag = Poly1305(otk, AAD ‖ pad16(AAD) ‖ CT ‖ pad16(CT) ‖ LE64(len(AAD)) ‖ LE64(len(CT)))`, where pad16 is 0–15 zero bytes up to a
   multiple of 16.
4. Decryption recomputes the tag, compares it **in constant time**, and releases plaintext only if it matches.

Poly1305 is RFC 8439 section 2.5. Its security rests on the keystream being unpredictable, which is what KCI-20 has to deliver.

This composition is **not key-committing**: a ciphertext can be built that verifies under two different keys. Section 7.1 adds a
commitment for files.

### 7.1 Chunked AEAD, key commitment and file subkey (v0.6)

For long messages (and every format-4 file) the message is split into chunks and each chunk is sealed with section 7 under its own
nonce (the STREAM construction of Hoang, Reyhanitabar, Rogaway and Vizár, 2015):

```
chunk nonce i  = prefix (7 bytes) ‖ BE32(i) ‖ last          last = 0x01 on the final chunk, else 0x00
commitment     = SHA-256("KCI-20 key commitment" ‖ block(key, 0, prefix ‖ FF FF FF FF ‖ 02))     32 bytes
file subkey    = HMAC-SHA256(key, "KCI-20 file subkey" ‖ salt)                                     32 bytes, salt 16 bytes
```

- Chunks are numbered from 0. Every chunk uses the same AAD (in format 4: the whole 72-byte header). A reader opens chunks in order
  and may release each chunk as soon as its tag verifies: a reordered, dropped, duplicated or spliced chunk fails, and so does a
  stream cut at a chunk boundary (only the final chunk carries the last flag).
- The flag byte 0x02 never names a chunk, so the commitment block is never a chunk's Poly1305 key block. The commitment is checked,
  in constant time, before any chunk is opened. Its strength rests on SHA-256 and on block 0 differing between keys; it is not a
  standard ChaCha20 property, and it is the conservative variant of the "zero padding" fix (Albertini et al. 2020).
- Never reuse a (key, prefix) pair. Format 4 makes that automatic: each file is encrypted under its own subkey from a fresh random
  salt, so a prefix collision between two files does not matter. With a password, `key` is the PBKDF2 output of section 6, and the
  same salt is used for both steps (two different functions).
- Limits: 2³² chunks per (subkey, prefix); each chunk is a section-7 message (≤ 2³² − 1 blocks).

## 8. Constant-time requirements

- **Secret:** the key, the deck, the expanded round table, state copies and the one-time key.
- Every round runs the same instructions. The deck only changes values loaded from the key context (shift counts, byte-table indexes,
  round constants). No secret-dependent branch, function pointer, loop bound or memory index.
- Rotation by a secret amount must be constant-time on the target: x86 `rol`/`shlx`/`shrx`/`vpsllvd`, ARM `ROR` by register, NEON `ushl`.
  8- and 16-bit microcontrollers without a barrel shifter are out of scope.
- Poly1305 needs constant-time multiplies: 64 × 64 → 128 bits on x86-64 and ARM64, 32 × 32 → 64 bits elsewhere. Cortex-M3 does not
  qualify (its `UMULL` time depends on the operands).
- Secrets are wiped with a wipe the compiler cannot remove.
- Implementations should be checked with a timing test (dudect style) across keys with different decks; the reference implementation's
  results are in the evaluation report.

## 9. Implementation notes (non-normative)

- **SIMD.** One vector register per state word, one lane per block. The *d* rotations are byte moves: one byte shuffle (AVX2 `vpshufb`,
  NEON `tbl`) with an index vector derived from the rotation count in constant time. The *b* rotations are two per-lane variable shifts and
  an OR. The reference AVX2 path does 8 blocks per call; the NEON path does 8 per pass (two interleaved sets of 4), then 4 for the rest.
- **Short messages.** A one-shot AEAD call of up to 448 bytes may compute block 0 and the message keystream in one SIMD call. On NEON this is
  done only when block 0 fits in a pass the message needs anyway.
- **Poly1305.** The reference uses 44-bit limbs where 128-bit products exist and 26-bit limbs elsewhere, with 4-block AVX2 and NEON paths
  for long inputs. All paths give identical output and are checked against RFC 8439 and OpenSSL.
- **ChaCha mode (test only).** Forcing ChaCha's rotations (16, 12, 8, 7), zero round constants and ChaCha's constants into every round turns
  the same kernel into ChaCha20. The test suite checks that this reproduces RFC 8439 and OpenSSL output. That proves the kernel's plumbing,
  not KCI-20's security.

## 10. File format

File format 4 (KCI-20 v0.6), used by the `kci` command-line tool:

```
offset  size  field
0       4     magic "KCI\x04"        (format 4 = KCI-20 v0.6; formats 1, 2 and 3 are refused with a clear message)
4       1     mode                   0 = AEAD, 1 = raw
5       1     kdf id                 0 = raw key, 1 = PBKDF2-HMAC-SHA256
6       1     chunk size             AEAD: 16 (log2 of 65 536); raw: 0
7       1     reserved               0
8       4     iterations             LE32 (0 when kdf id = 0)
12      16    salt                   AEAD: always random (file subkey, section 7.1). Raw: random with a password, else zeros
28      12    AEAD: chunk-nonce prefix (7 bytes) then 5 zero bytes.  Raw: the 12-byte nonce
40      32    key commitment         (AEAD only; section 7.1, computed with the file subkey)
```

**AEAD body (from offset 72):** chunks of exactly 65 536 bytes of ciphertext, each followed by its 16-byte tag, then one final chunk of
0 … 65 535 bytes plus its tag. A file whose length is a multiple of 65 536 therefore ends with an empty final chunk. The whole
72-byte header is every chunk's AAD, so changing any header field makes decryption fail. The tool checks the commitment first, then
opens the chunks in order; it writes to a temporary file and replaces the output only after the final chunk verified.

**Raw body (from offset 40):** the section-5 ciphertext, no chunks, no commitment, no tag. The tool decrypts raw-mode files only with
an explicit `--raw` flag. Because byte 6 must match the mode, relabelling an AEAD file as raw (or the reverse) is refused as a corrupt
header.

## 11. Test vectors

All values are hex. They are reproduced by the C library (`kci selftest`, `tests/`) and by `tools/kci_ref.py`.

**Key setup and block.** Key `000102…1f` (bytes 0 to 31), nonce `000000090000004a00000000`:

```
deck              5 0 1 6 6 0 7 3 3 6 4 1 2 4 3 1 6 0 7 2
block, counter 1  f9d2cf51230547d92c141edcd771db0cc4af2c4f6760eddebe45c93003d9c444
(AEAD domain)     5ad11ef60206dde30b4b25ba78564ffa88fb4588c63aebb87ac3b14b870f7e98
```

**Raw stream mode,** same key and nonce, first 128 bytes of keystream (counters 1 and 2):

```
17197886223d4c4072e6860dce5fb128484af1c3f1859c39582813c2c9052085
259a1f2f0a5f2e0ead0875f84b46ee771c87a2624785d19a0f2cfe11cd3fa55f
9de95588a19b0cd831ad9435bd77ed8e1ec2c73b06db9fbe6d589884b0129ee3
4982296312a059e5aa4cfd61c924c092698bb835168a5ba769f2181a0aacbe07
```

**AEAD,** same key, nonce `a0a1a2a3a4a5a6a7a8a9aaab`, AAD `"KCI-20 v0.6"` (11 bytes),
plaintext `"Krark-Clan Ironworks: the key chooses the loops."` (48 bytes, ASCII):

```
ciphertext  3a9a870193151e0fa787915f624da904789479997d0cf04eed626ca5e30919e9
            2dcb46237c94afff306e399b838f8fdf
tag         c89d4a9fa2a8415d8a6e71791b207c25
```

**Kernel check (ChaCha mode):** the RFC 8439 section 2.3.2 block and the section 2.8.2 AEAD vector (`tests/kat_vectors.h`).

## 12. Security analysis summary

All results come from the tools in `tools/analysis/`. Details, data and comparisons are in the [evaluation report](KCI-20-Evaluation.md).
Items marked † were measured on the v0.5 rotation table and have not been re-run on the v0.6 table (v06d); the held-out
key-recovery results (E-023, E-025) and their follow-ups (E-026, E-027) are for the v0.6 candidate tables, and the 3-round
selection bars (E-028) were run on v06d (evaluation report, section 1).

- **Rounds to randomness†:** the same as ChaCha20. Single-bit differential bias is gone after 4 of 20 rounds for every deck tested, as it is for ChaCha.
  Differential-linear biases with multi-bit output masks (single bits, adjacent pairs, column pairs, column parities; 2²⁴ samples) are
  also gone after 4 rounds for ChaCha20, 8 known decks and unknown decks. On v06d (E-028): single-bit bias is gone at 4 rounds for
  the worst deck start and the eight constant decks, as for ChaCha20, but at 3 rounds 6 of the 512 deck starts exceed ChaCha20's
  single-bit bias (the bar the v0.5 table was selected by; worst 0.34 against 0.21), all of them through loop 1 (section 4.3).
- **Trail bounds (SAT):** at 3 rounds, every deck start has minimum trail weight 12 (differential) and 6 (linear), equal to ChaCha20,
  on the v0.5 table and on v06d (E-028, proofs within the single-trail model for all 512 starts). 4-round and 2-round nonce-only
  lower bounds are level with ChaCha (time-limited runs, v0.5 table†).
- **Deck quality†:** decks are uniform, and keys that differ in one bit get unrelated decks (17.5 of 20 rounds change on average, as for independent decks).
- **Key diffusion†:** a one-bit key change leaves no measurable single-bit bias after 3 rounds; ChaCha20 needs 4. The key changes the round function, not only the state.
- **Distinguisher portability†:** a 3-round single-bit distinguisher found for one deck falls to the noise floor on other keys, while ChaCha20's
  works on every key. With the deck unknown, no 3-round single-bit bias was found, but a column-pair output mask keeps a small
  deck-independent bias at 3 rounds (0.050, against 0.508 for ChaCha20); it is gone at 4 rounds.
- **Deck recovery†:** where 3-round output is visible, the first three picks (9 deck bits) can be recovered for most keys, after which a
  deck-specific distinguisher applies; so deck secrecy is not a security margin at reduced rounds. At 4 rounds nothing was recovered.
- **Statistical tests†:** the keystream passes a NIST SP 800-22-style battery and TestU01 SmallCrush from 3 rounds up, and PractRand to
  16 GB from 4 rounds up, like ChaCha20.
- **Related keys†:** keys differing in 1 or 2 bits share their first 3 picks no more often than independent keys (2⁻⁹).
- **Key recovery (PNB; the 256-deck figures †):** in a probabilistic-neutral-bit attack every inverted round needs its exact pick (a wrong pick removes the bias
  entirely), so this attack pays a 3-bit pick guess per inverted round: a cost estimate for this strategy, not a guarantee (joint
  key-and-deck, partial-deck and cross-deck attacks were not tested). With the deck known, 41 of 256 sampled decks estimate a few bits
  cheaper than ChaCha20 at 6 rounds (cheapest about 2¹³⁶ against 2¹⁴¹·⁵; on re-measurement 30 of them stay significantly below after
  correction for multiple comparisons), the median deck costs about 2¹⁷⁷; with the deck unknown the cheapest sampled key costs about 2¹⁵⁴. A column-pair output mask chosen by forward bias made the attack
  more expensive for ChaCha20 and did not lower the cheapest deck. Nothing was measurable at 7 rounds for either cipher. These estimates
  come from a post-hoc optimisation of the PNB set (evaluation report, sections 5.2 and 5.3). The first v0.6 table candidate (v06c),
  frozen and tested on 64 held-out keys under a stronger attack (8 differentials per deck), still had 3 decks below ChaCha20 (E-023).
  A second candidate (v06d), frozen and tested the same way on 64 other keys, had 4, by at most 0.8 bits (E-025); the two records are
  not distinguishable, and the seven weak decks share no pick (E-026). The acceptance bar registered for v0.6, no held-out deck below
  ChaCha20 (D-054), is recorded as not met. v06d is adopted as the v0.6 table on that record (D-076, a dated amendment to D-054), and
  the measured margin is stated rather than the table retuned again (D-072).
- **AEAD properties (code review):** limits enforced, header authenticated as AAD, no secret-dependent branch or memory index found.
  Like every Poly1305 AEAD the section-7 composition is not key-committing (relevant to partitioning-oracle attacks if an application
  offers online decryption of password-encrypted data), and single-tag streaming decryption returns plaintext before the tag is
  checked. Format 4 (v0.6) answers both for files: a 32-byte key commitment checked first, and per-chunk tags (section 7.1).
- **Not done:** outside review, linear and higher-order attacks, multi-bit output masks beyond the four families above, PNB attacks
  that choose the output mask for neutrality as well as bias, optimised multi-differential PNB attacks, and related-key differential
  attacks beyond deck statistics. Until then, treat KCI-20 as unanalysed.

## 13. Version history

| Version | Change |
|---|---|
| 0.1 | Fixed public schedule, close to ChaCha20. Rejected: the key must choose the loops. |
| 0.2 | Key-dealt deck of 20 loops; 8 loop rotation sets; loop round constants; AEAD; password front end. |
| 0.3 | Raw mode gets its own constants (closes a mode-downgrade the tool tests found). File format 1. |
| 0.4 | Six loops retuned so that no 3-round deck start is weaker than ChaCha20 in single-bit bias. File format 2. |
| 0.5 | ρ1 = 8 and ρ3 = 16 in every loop; loops 0, 4 and 5 retuned, so every start also matches ChaCha20's 3-round SAT trail weights. File format 3. |
| 0.6 | Rotation table v06d: chosen by the v06d search on the estimated 6-round PNB attack cost and evaluated on 64 held-out keys, where 4 decks fell below ChaCha20's 6-round cost by at most 0.8 bits (E-025). Adopted on that record; the acceptance bar "no deck below ChaCha20" (D-054) was not met (D-076). Every loop changed. Run through the v0.5 3-round selection bars after adoption (E-028, 2026-12-19): trail bars met for every start, single-bit bias bar missed on 6 of 512 starts, all through loop 1; not edited (D-078 open). Follow-up on loop 1 alone (E-029, 2026-12-21 to 22): with loop 1's ρ2 changed from 25 to 11 the table meets the bias bar and the trail bars; that table has no 6-round record. E-029 adopted nothing and the v0.6 table is unchanged; what follows is open (D-079). File format 4: chunked AEAD (64 KiB chunks, STREAM), 32-byte key commitment, per-file subkey (section 7.1). |

Every version change alters every deck, block and file, so older files cannot be decrypted by newer tools; the file magic says why.

## 14. References

- D. J. Bernstein, "ChaCha, a variant of Salsa20", 2008.
- Y. Nir and A. Langley, RFC 8439, "ChaCha20 and Poly1305 for IETF Protocols", 2018.
- J.-P. Aumasson, S. Fischer, S. Khazaei, W. Meier and C. Rechberger, "New Features of Latin Dances: Analysis of Salsa, ChaCha, and Rumba", FSE 2008.
- M. Goll and S. Gueron, "Vectorization of Poly1305 Message Authentication Code", ITNG 2015.
- O. Reparaz, J. Balasch and I. Verbauwhede, "Dude, is my code constant time?", DATE 2017.
- NIST SP 800-22 Rev. 1a, "A Statistical Test Suite for Random and Pseudorandom Number Generators for Cryptographic Applications", 2010.
- K. Moriarty, B. Kaliski and A. Rusch, RFC 8018, "PKCS #5: Password-Based Cryptography Specification Version 2.1", 2017.
- V. T. Hoang, R. Reyhanitabar, P. Rogaway and D. Vizár, "Online Authenticated-Encryption and its Nonce-Reuse Misuse-Resistance", CRYPTO 2015.
- A. Albertini, T. Duong, S. Gueron, S. Kölbl, A. Luykx and S. Schmieg, "How to Abuse and Fix Authenticated Encryption Without Key Commitment", USENIX Security 2022.
