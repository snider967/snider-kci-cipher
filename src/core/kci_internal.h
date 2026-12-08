/* Internal definitions shared by the core and the tests. Not part of the public API.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#ifndef KCI_INTERNAL_H
#define KCI_INTERNAL_H

#include "kci/kci.h"

#define KCI_PHI 0x9E3779B9u

/* Normative tables (spec 4.3); tools/kci_ref.py FROZEN / PACKED must match. */
extern const uint8_t  kci_loop_rot[KCI_LOOPS][4];
extern const uint32_t kci_loop_packed[KCI_LOOPS];
extern const uint32_t kci_stack_const[4];   /* "KCI 256-bit loop": AEAD mode */
extern const uint32_t kci_raw_const[4];     /* "KCI 256-bit raw!": raw mode (v0.3, D-024) */
extern const uint32_t kci_deck_const[4];    /* "KCI shuffle deck" */

static inline uint32_t kci_load32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static inline void kci_store32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}

/* The block function core: out = P(in) + in with an explicit round table (spec 4.4-4.5).
 * Also used by the RFC 8439 kernel cross-check test with ChaCha's rotations and zero round constants. */
void kci_core(uint32_t out[16], const uint32_t in[16],
              const uint8_t rot[][4], const uint32_t rc[], int rounds);

/* Keystream under the key's own constants (AEAD domain for a key from kci_key_setup), from counter ctr0.
 * Internal on purpose: as a public "raw mode" it would recreate the v0.2 downgrade. Use kci_raw_init. */
void kci_stream_init(kci_stream *s, const kci_key *k, const uint8_t nonce[KCI_NONCE_BYTES], uint32_t ctr0);

/* kci_block with the nonce as words and caller-owned scratch (32 words) that the caller wipes once. */
void kci_block_words(uint8_t out[KCI_BLOCK_BYTES], const kci_key *k, uint32_t ctr,
                     const uint32_t nonce[3], uint32_t scratch[32]);

/* Poly1305 (RFC 8439 2.5), streaming. final() wipes the state. */
/* kci_poly1305_state is defined in kci/kci.h (it is part of kci_aead_ctx) */
void kci_poly1305_init(kci_poly1305_state *st, const uint8_t key[32]);
void kci_poly1305_update(kci_poly1305_state *st, const uint8_t *m, size_t bytes);
void kci_poly1305_final(kci_poly1305_state *st, uint8_t tag[16]);
void kci_poly1305(uint8_t tag[16], const uint8_t *m, size_t bytes, const uint8_t key[32]);

/* SHA-256 / HMAC-SHA256 / PBKDF2-HMAC-SHA256 (kci_sha256.c). final() wipes the state. */
#define KCI_SHA256_BYTES 32
typedef struct { uint32_t h[8]; uint64_t total; uint8_t buf[64]; size_t left; } kci_sha256_state;
typedef struct { kci_sha256_state inner, outer; } kci_hmac_sha256_state;
void kci_sha256_init(kci_sha256_state *st);
void kci_sha256_update(kci_sha256_state *st, const uint8_t *m, size_t n);
void kci_sha256_final(kci_sha256_state *st, uint8_t out[KCI_SHA256_BYTES]);
void kci_sha256(uint8_t out[KCI_SHA256_BYTES], const uint8_t *m, size_t n);
void kci_hmac_sha256_init(kci_hmac_sha256_state *st, const uint8_t *key, size_t key_len);
void kci_hmac_sha256_update(kci_hmac_sha256_state *st, const uint8_t *m, size_t n);
void kci_hmac_sha256_final(kci_hmac_sha256_state *st, uint8_t out[KCI_SHA256_BYTES]);
void kci_hmac_sha256(uint8_t out[KCI_SHA256_BYTES], const uint8_t *key, size_t key_len,
                     const uint8_t *m, size_t n);
/* Raw PBKDF2 with any iteration count >= 1 and any output length (tests use the RFC 7914 vectors). */
void kci_pbkdf2_hmac_sha256(uint8_t *out, size_t out_len, const uint8_t *pw, size_t pw_len,
                            const uint8_t *salt, size_t salt_len, uint32_t iterations);

/* SHA-256 compression with CPU instructions (src/simd/kci_sha256_hw.c): ARMv8 SHA-2 or x86-64 SHA-NI, checked at run time.
 * kci_sha256_hw_compress processes blocks x 64 bytes into h; only call it when kci_sha256_hw_available() returns 1. */
#if (defined(__x86_64__) || (defined(__aarch64__) && !defined(__ARM_BIG_ENDIAN))) && (defined(__GNUC__) || defined(__clang__)) && !defined(KCI_NO_SIMD)
#define KCI_HAVE_SHA_HW 1
#else
#define KCI_HAVE_SHA_HW 0
#endif
int  kci_sha256_hw_available(void);
void kci_sha256_hw_compress(uint32_t h[8], const uint8_t *p, size_t blocks);
/* The portable compress (kci_sha256.c), exposed so tests can compare it with the instruction path. */
void kci_sha256_compress_portable(uint32_t h[8], const uint8_t block[64]);

/* AVX2 8-block path (src/simd/kci_avx2.c). Built on x86-64 with GCC/Clang; chosen at run time. */
#if (defined(__x86_64__) || defined(__i386__)) && (defined(__GNUC__) || defined(__clang__)) && !defined(KCI_NO_SIMD)
#define KCI_HAVE_AVX2 1
#else
#define KCI_HAVE_AVX2 0
#endif
int  kci_avx2_available(void);
/* out = in XOR keystream from block ctr, len >= 1 bytes; a final partial 512-byte group is computed in full and cut to length.
 * Computes blocks ctr .. ctr + 8 * ceil(len / 512) - 1: the caller ensures no counter wrap. If len % 64 != 0, the keystream of the
 * last, partly used block is written to last[64]. */
void kci_avx2_xor(uint8_t *out, const uint8_t *in, size_t len,
                  const kci_key *k, const uint32_t nonce[3], uint32_t ctr, uint8_t last[KCI_BLOCK_BYTES]);
/* NEON 4-block path (src/simd/kci_neon.c): AArch64 with GCC/Clang, little-endian. Always present there (no run-time check).
 * Same contract as kci_avx2_xor; it computes 4 blocks per 256 bytes, so never more counters than kci_avx2_xor would. */
#if defined(__aarch64__) && (defined(__GNUC__) || defined(__clang__)) && !defined(__ARM_BIG_ENDIAN) && !defined(KCI_NO_SIMD)
#define KCI_HAVE_NEON 1
#else
#define KCI_HAVE_NEON 0
#endif
void kci_neon_xor(uint8_t *out, const uint8_t *in, size_t len,
                  const kci_key *k, const uint32_t nonce[3], uint32_t ctr, uint8_t last[KCI_BLOCK_BYTES]);

/* The keystream SIMD path of this build and CPU: AVX2 (x86, run-time check), NEON (AArch64) or none. kci_simd_xor has the
 * kci_avx2_xor contract with KCI_SIMD_GROUP_BYTES (below): the caller keeps every block it computes below the counter limit. */
static inline int kci_simd_available(void)
{
#if KCI_HAVE_AVX2
    return kci_avx2_available();
#else
    return KCI_HAVE_NEON;
#endif
}
static inline void kci_simd_xor(uint8_t *out, const uint8_t *in, size_t len,
                                const kci_key *k, const uint32_t nonce[3], uint32_t ctr, uint8_t last[KCI_BLOCK_BYTES])
{
#if KCI_HAVE_AVX2
    kci_avx2_xor(out, in, len, k, nonce, ctr, last);
#else
    kci_neon_xor(out, in, len, k, nonce, ctr, last);
#endif
}
/* When SIMD pays, per path. One 8-block AVX2 call costs less than two scalar blocks (i7-8700T); one 4-block NEON pass costs
 * about 2.3 scalar blocks (GitHub ubuntu-24.04-arm runner, 2026-12-07 pilot), so NEON is used only where it saves a block.
 *   KCI_SIMD_GROUP_BYTES  bytes one SIMD pass covers; kci_simd_xor computes blocks ctr .. ctr + (GROUP/64) * ceil(len / GROUP) - 1.
 *   KCI_SIMD_MIN_BYTES    shortest kci_stream_xor run that goes to SIMD.
 *   KCI_SIMD_TAIL_SCALAR  a final partial pass of at most this many bytes is left to scalar blocks.
 *   KCI_SIMD_SHORT_MIN    shortest one-shot AEAD message that gets block 0 and its keystream from one SIMD call (kci_aead.c). */
#if KCI_HAVE_NEON
#define KCI_SIMD_GROUP_BYTES 256
#ifndef KCI_SIMD_MIN_BYTES
#define KCI_SIMD_MIN_BYTES   129
#endif
#ifndef KCI_SIMD_TAIL_SCALAR
#define KCI_SIMD_TAIL_SCALAR 128
#endif
#ifndef KCI_SIMD_SHORT_MIN
#define KCI_SIMD_SHORT_MIN   65
#endif
#else
#define KCI_SIMD_GROUP_BYTES 512
#ifndef KCI_SIMD_MIN_BYTES
#define KCI_SIMD_MIN_BYTES   65
#endif
#ifndef KCI_SIMD_TAIL_SCALAR
#define KCI_SIMD_TAIL_SCALAR 0
#endif
#ifndef KCI_SIMD_SHORT_MIN
#define KCI_SIMD_SHORT_MIN   1
#endif
#endif
/* AVX2 Poly1305 (src/simd/kci_poly1305_avx2.c): h = (...((h + m_0) r + m_1) r ...) r over full 16-byte blocks with the
 * 2^128 bit; blocks is a multiple of 4 and >= 4. h and r in 26-bit limbs (h may exceed 26 bits slightly). */
void kci_avx2_poly1305(uint32_t h[5], const uint32_t r[5], const uint8_t *m, size_t blocks);
/* NEON Poly1305 (src/simd/kci_poly1305_neon.c): same contract as kci_avx2_poly1305. */
void kci_neon_poly1305(uint32_t h[5], const uint32_t r[5], const uint8_t *m, size_t blocks);
/* The Poly1305 SIMD path of this build and CPU (the same one as the keystream: AVX2 or NEON). blocks: a multiple of 4, >= 4. */
static inline void kci_simd_poly1305(uint32_t h[5], const uint32_t r[5], const uint8_t *m, size_t blocks)
{
#if KCI_HAVE_AVX2
    kci_avx2_poly1305(h, r, m, blocks);
#else
    kci_neon_poly1305(h, r, m, blocks);
#endif
}
/* a = a * b mod 2^130 - 5 in 26-bit limbs (scalar; used for r^2, r^3, r^4). Inputs may exceed 26 bits slightly. */
static inline void kci_mul26(uint32_t a[5], const uint32_t b[5])
{
    const uint64_t b0 = b[0], b1 = b[1], b2 = b[2], b3 = b[3], b4 = b[4];
    const uint64_t s1 = b1 * 5, s2 = b2 * 5, s3 = b3 * 5, s4 = b4 * 5;
    const uint64_t a0 = a[0], a1 = a[1], a2 = a[2], a3 = a[3], a4 = a[4];
    uint64_t d0 = a0 * b0 + a1 * s4 + a2 * s3 + a3 * s2 + a4 * s1;
    uint64_t d1 = a0 * b1 + a1 * b0 + a2 * s4 + a3 * s3 + a4 * s2;
    uint64_t d2 = a0 * b2 + a1 * b1 + a2 * b0 + a3 * s4 + a4 * s3;
    uint64_t d3 = a0 * b3 + a1 * b2 + a2 * b1 + a3 * b0 + a4 * s4;
    uint64_t d4 = a0 * b4 + a1 * b3 + a2 * b2 + a3 * b1 + a4 * b0;
    uint64_t c;
    c = d0 >> 26; d0 &= 0x3ffffffu; d1 += c;
    c = d1 >> 26; d1 &= 0x3ffffffu; d2 += c;
    c = d2 >> 26; d2 &= 0x3ffffffu; d3 += c;
    c = d3 >> 26; d3 &= 0x3ffffffu; d4 += c;
    c = d4 >> 26; d4 &= 0x3ffffffu; d0 += c * 5;
    c = d0 >> 26; d0 &= 0x3ffffffu; d1 += c;
    a[0] = (uint32_t)d0; a[1] = (uint32_t)d1; a[2] = (uint32_t)d2; a[3] = (uint32_t)d3; a[4] = (uint32_t)d4;
}


/* Deck derivation without expansion: writes the 20 secret loop picks (spec 4.2 steps 1-2). Test hook. */
void kci_shuffle_deck(uint8_t deck[KCI_ROUNDS], const uint8_t key[KCI_KEY_BYTES]);

#endif
