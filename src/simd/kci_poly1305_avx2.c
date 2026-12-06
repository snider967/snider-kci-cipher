/* AVX2 Poly1305: four 16-byte blocks at once (after Goll and Gueron, "Vectorization of Poly1305 message authentication
 * code", ITNG 2015). Output is identical to the scalar code in src/core/kci_poly1305.c.
 *   - 26-bit limbs in 64-bit lanes; products with vpmuludq (32 x 32 -> 64 bits).
 *   - Lane accumulators take every 4th block: A_j <- A_j * r^4 + m_(4k+j); at the end h = A_0 r^4 + A_1 r^3 + A_2 r^2 + A_3 r.
 *   - Straight-line code: no branch and no memory index depends on the key or the message.
 * Compiled with a target attribute and selected at run time, like src/simd/kci_avx2.c.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "../core/kci_internal.h"

#if KCI_HAVE_AVX2
#include <immintrin.h>

#define AVX2_FN __attribute__((target("avx2")))
#define M26 0x3ffffffu

/* a = a * b mod 2^130 - 5 in 26-bit limbs (scalar; used for r^2, r^3, r^4). Inputs may exceed 26 bits slightly. */
static void mul26(uint32_t a[5], const uint32_t b[5])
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
    c = d0 >> 26; d0 &= M26; d1 += c;
    c = d1 >> 26; d1 &= M26; d2 += c;
    c = d2 >> 26; d2 &= M26; d3 += c;
    c = d3 >> 26; d3 &= M26; d4 += c;
    c = d4 >> 26; d4 &= M26; d0 += c * 5;
    c = d0 >> 26; d0 &= M26; d1 += c;
    a[0] = (uint32_t)d0; a[1] = (uint32_t)d1; a[2] = (uint32_t)d2; a[3] = (uint32_t)d3; a[4] = (uint32_t)d4;
}

/* d = a * r per lane: five 64-bit column sums, not yet carried. s_i = 5 r_i. */
AVX2_FN static inline void vmul(__m256i d[5], const __m256i a[5], const __m256i r[5], const __m256i s[5])
{
#define MUL(x, y) _mm256_mul_epu32(x, y)
#define ADD(x, y) _mm256_add_epi64(x, y)
    d[0] = ADD(ADD(ADD(ADD(MUL(a[0], r[0]), MUL(a[1], s[4])), MUL(a[2], s[3])), MUL(a[3], s[2])), MUL(a[4], s[1]));
    d[1] = ADD(ADD(ADD(ADD(MUL(a[0], r[1]), MUL(a[1], r[0])), MUL(a[2], s[4])), MUL(a[3], s[3])), MUL(a[4], s[2]));
    d[2] = ADD(ADD(ADD(ADD(MUL(a[0], r[2]), MUL(a[1], r[1])), MUL(a[2], r[0])), MUL(a[3], s[4])), MUL(a[4], s[3]));
    d[3] = ADD(ADD(ADD(ADD(MUL(a[0], r[3]), MUL(a[1], r[2])), MUL(a[2], r[1])), MUL(a[3], r[0])), MUL(a[4], s[4]));
    d[4] = ADD(ADD(ADD(ADD(MUL(a[0], r[4]), MUL(a[1], r[3])), MUL(a[2], r[2])), MUL(a[3], r[1])), MUL(a[4], r[0]));
}

/* Partial carry of five column sums (< 2^59) back to limbs: all < 2^26 except a[1], a[4] < 2^26 + 2^8. */
AVX2_FN static inline void vcarry(__m256i a[5], __m256i d[5])
{
    const __m256i m = _mm256_set1_epi64x(M26);
    __m256i c;
    c = _mm256_srli_epi64(d[0], 26); d[0] = _mm256_and_si256(d[0], m); d[1] = ADD(d[1], c);
    c = _mm256_srli_epi64(d[3], 26); d[3] = _mm256_and_si256(d[3], m); d[4] = ADD(d[4], c);
    c = _mm256_srli_epi64(d[1], 26); d[1] = _mm256_and_si256(d[1], m); d[2] = ADD(d[2], c);
    c = _mm256_srli_epi64(d[4], 26); d[4] = _mm256_and_si256(d[4], m);
    d[0] = ADD(d[0], ADD(c, _mm256_slli_epi64(c, 2)));                 /* c * 5; c can exceed 32 bits, so no vpmuludq */
    c = _mm256_srli_epi64(d[2], 26); d[2] = _mm256_and_si256(d[2], m); d[3] = ADD(d[3], c);
    c = _mm256_srli_epi64(d[0], 26); d[0] = _mm256_and_si256(d[0], m); d[1] = ADD(d[1], c);
    c = _mm256_srli_epi64(d[3], 26); d[3] = _mm256_and_si256(d[3], m); d[4] = ADD(d[4], c);
    for (int i = 0; i < 5; i++) a[i] = d[i];
}

/* Load 64 bytes (blocks 0..3) as limbs with the 2^128 bit set. Lane order is blocks 0, 2, 1, 3 (unpack order). */
AVX2_FN static inline void vload(__m256i x[5], const uint8_t *m)
{
    const __m256i mask = _mm256_set1_epi64x(M26), hibit = _mm256_set1_epi64x(1 << 24);
    const __m256i p = _mm256_loadu_si256((const __m256i *)m), q = _mm256_loadu_si256((const __m256i *)(m + 32));
    const __m256i lo = _mm256_unpacklo_epi64(p, q), hi = _mm256_unpackhi_epi64(p, q);
    x[0] = _mm256_and_si256(lo, mask);
    x[1] = _mm256_and_si256(_mm256_srli_epi64(lo, 26), mask);
    x[2] = _mm256_and_si256(_mm256_or_si256(_mm256_srli_epi64(lo, 52), _mm256_slli_epi64(hi, 12)), mask);
    x[3] = _mm256_and_si256(_mm256_srli_epi64(hi, 14), mask);
    x[4] = _mm256_or_si256(_mm256_srli_epi64(hi, 40), hibit);
}

AVX2_FN static inline uint64_t hsum(__m256i v)
{
    uint64_t t[4];
    _mm256_storeu_si256((__m256i *)t, v);
    return t[0] + t[1] + t[2] + t[3];
}

AVX2_FN void kci_avx2_poly1305(uint32_t h[5], const uint32_t r[5], const uint8_t *m, size_t blocks)
{
    uint32_t r2[5], r3[5], r4[5];
    for (int i = 0; i < 5; i++) r2[i] = r[i];
    mul26(r2, r);
    for (int i = 0; i < 5; i++) r3[i] = r2[i];
    mul26(r3, r);
    for (int i = 0; i < 5; i++) r4[i] = r3[i];
    mul26(r4, r);

    __m256i R[5], S[5], a[5], x[5], d[5];
    for (int i = 0; i < 5; i++) {
        R[i] = _mm256_set1_epi64x((long long)r4[i]);
        S[i] = _mm256_set1_epi64x((long long)r4[i] * 5);
    }

    vload(a, m);                                                        /* A_j = m_j, plus h in lane 0 (block 0) */
    for (int i = 0; i < 5; i++) a[i] = ADD(a[i], _mm256_set_epi64x(0, 0, 0, (long long)h[i]));
    m += 64; blocks -= 4;

    while (blocks >= 4) {
        vmul(d, a, R, S);
        vcarry(a, d);
        vload(x, m);
        for (int i = 0; i < 5; i++) a[i] = ADD(a[i], x[i]);
        m += 64; blocks -= 4;
    }

    /* lanes hold blocks (0, 2, 1, 3) of the last group: multiply by (r^4, r^2, r^3, r) and add the lanes */
    for (int i = 0; i < 5; i++) {
        R[i] = _mm256_set_epi64x((long long)r[i], (long long)r3[i], (long long)r2[i], (long long)r4[i]);
        S[i] = _mm256_set_epi64x((long long)r[i] * 5, (long long)r3[i] * 5, (long long)r2[i] * 5, (long long)r4[i] * 5);
    }
    vmul(d, a, R, S);

    uint64_t t0 = hsum(d[0]), t1 = hsum(d[1]), t2 = hsum(d[2]), t3 = hsum(d[3]), t4 = hsum(d[4]), c;
    c = t0 >> 26; t0 &= M26; t1 += c;
    c = t1 >> 26; t1 &= M26; t2 += c;
    c = t2 >> 26; t2 &= M26; t3 += c;
    c = t3 >> 26; t3 &= M26; t4 += c;
    c = t4 >> 26; t4 &= M26; t0 += c * 5;
    c = t0 >> 26; t0 &= M26; t1 += c;
    h[0] = (uint32_t)t0; h[1] = (uint32_t)t1; h[2] = (uint32_t)t2; h[3] = (uint32_t)t3; h[4] = (uint32_t)t4;

    /* wipe the key powers with full-width stores (kci_wipe goes byte by byte: ~700 cycles for these buffers);
     * a and d hold the accumulator, which the caller keeps in its state anyway */
    volatile uint32_t *w = r2;
    for (int i = 0; i < 5; i++) w[i] = 0;
    w = r3; for (int i = 0; i < 5; i++) w[i] = 0;
    w = r4; for (int i = 0; i < 5; i++) w[i] = 0;
    volatile __m256i *vw = R;
    for (int i = 0; i < 5; i++) vw[i] = _mm256_setzero_si256();
    vw = S; for (int i = 0; i < 5; i++) vw[i] = _mm256_setzero_si256();
#undef MUL
#undef ADD
}

#else  /* no AVX2 path in this build */

void kci_avx2_poly1305(uint32_t h[5], const uint32_t r[5], const uint8_t *m, size_t blocks)
{ (void)h; (void)r; (void)m; (void)blocks; }

#endif
