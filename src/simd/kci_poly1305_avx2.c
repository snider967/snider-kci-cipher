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

/* The vector code below works on named variables, not arrays: gcc keeps __m256i arrays in memory and does not unroll the
 * 5-limb loops at -O2, which made it store and reload the accumulator every 4 blocks (0.87 cpb against clang's 0.64). */
#define MUL(x, y) _mm256_mul_epu32(x, y)
#define ADD(x, y) _mm256_add_epi64(x, y)

/* d_i = column sums of a * r per lane (not yet carried); s_i = 5 r_i. Accumulated row by row (one a_i at a time), so only
 * the five sums, one a_i and one product need registers. gcc at -O2 (no pressure-aware scheduling before register
 * allocation) otherwise moves all 25 products to the top and spills about 20 of them; PIN(a_i, d...) is an empty asm that makes
 * a_i and the sums look modified there, so the next row's products can move neither above it nor it above the last row. No instruction is emitted. */
#if defined(__GNUC__) && !defined(__clang__)
#define PIN(x, d0, d1, d2, d3, d4) __asm__("" : "+x"(x), "+x"(d0), "+x"(d1), "+x"(d2), "+x"(d3), "+x"(d4))
#define LAUNDER(p) __asm__("" : "+r"(p))
#else
#define PIN(x, d0, d1, d2, d3, d4) ((void)0)
#define LAUNDER(p) ((void)0)
#endif
#define VMUL(d0, d1, d2, d3, d4, a0, a1, a2, a3, a4, r0, r1, r2, r3, r4, s1, s2, s3, s4)                         \
    do {                                                                                                         \
        d0 = MUL(a0, r0); d1 = MUL(a0, r1); d2 = MUL(a0, r2); d3 = MUL(a0, r3); d4 = MUL(a0, r4);                \
        PIN(a1, d0, d1, d2, d3, d4);                                                                                                 \
        d0 = ADD(d0, MUL(a1, s4)); d1 = ADD(d1, MUL(a1, r0)); d2 = ADD(d2, MUL(a1, r1));                         \
        d3 = ADD(d3, MUL(a1, r2)); d4 = ADD(d4, MUL(a1, r3));                                                    \
        PIN(a2, d0, d1, d2, d3, d4);                                                                                                 \
        d0 = ADD(d0, MUL(a2, s3)); d1 = ADD(d1, MUL(a2, s4)); d2 = ADD(d2, MUL(a2, r0));                         \
        d3 = ADD(d3, MUL(a2, r1)); d4 = ADD(d4, MUL(a2, r2));                                                    \
        PIN(a3, d0, d1, d2, d3, d4);                                                                                                 \
        d0 = ADD(d0, MUL(a3, s2)); d1 = ADD(d1, MUL(a3, s3)); d2 = ADD(d2, MUL(a3, s4));                         \
        d3 = ADD(d3, MUL(a3, r0)); d4 = ADD(d4, MUL(a3, r1));                                                    \
        PIN(a4, d0, d1, d2, d3, d4);                                                                                                 \
        d0 = ADD(d0, MUL(a4, s1)); d1 = ADD(d1, MUL(a4, s2)); d2 = ADD(d2, MUL(a4, s3));                         \
        d3 = ADD(d3, MUL(a4, s4)); d4 = ADD(d4, MUL(a4, r0));                                                    \
    } while (0)

/* Load 64 bytes (blocks 0..3) as limbs with the 2^128 bit set. Lane order is blocks 0, 2, 1, 3 (unpack order). */
#define VLOAD(x0, x1, x2, x3, x4, m)                                                                             \
    do {                                                                                                         \
        const __m256i p_ = _mm256_loadu_si256((const __m256i *)(m));                                             \
        const __m256i q_ = _mm256_loadu_si256((const __m256i *)((m) + 32));                                      \
        const __m256i lo_ = _mm256_unpacklo_epi64(p_, q_), hi_ = _mm256_unpackhi_epi64(p_, q_);                   \
        x0 = _mm256_and_si256(lo_, mask);                                                                        \
        x1 = _mm256_and_si256(_mm256_srli_epi64(lo_, 26), mask);                                                 \
        x2 = _mm256_and_si256(_mm256_or_si256(_mm256_srli_epi64(lo_, 52), _mm256_slli_epi64(hi_, 12)), mask);    \
        x3 = _mm256_and_si256(_mm256_srli_epi64(hi_, 14), mask);                                                 \
        x4 = _mm256_or_si256(_mm256_srli_epi64(hi_, 40), hibit);                                                 \
    } while (0)

/* Partial carry of five column sums (< 2^59) into limbs: all < 2^26 except d1, d4 < 2^26 + 2^8. */
#define CARRY(lo, hi) do { const __m256i c_ = _mm256_srli_epi64(lo, 26); lo = _mm256_and_si256(lo, mask); hi = ADD(hi, c_); } while (0)
#define VCARRY(d0, d1, d2, d3, d4)                                                                               \
    do {                                                                                                         \
        CARRY(d0, d1); CARRY(d3, d4); CARRY(d1, d2);                                                             \
        { const __m256i c_ = _mm256_srli_epi64(d4, 26); d4 = _mm256_and_si256(d4, mask);                         \
          d0 = ADD(d0, ADD(c_, _mm256_slli_epi64(c_, 2))); }       /* c * 5; c can exceed 32 bits, so no vpmuludq */ \
        CARRY(d2, d3); CARRY(d0, d1); CARRY(d3, d4);                                                             \
    } while (0)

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

    const __m256i mask = _mm256_set1_epi64x(M26), hibit = _mm256_set1_epi64x(1 << 24);
    /* r^4 broadcast, 5 r^4 broadcast (index 5..8 = s1..s4). Read through a pointer that the loop launders (see LAUNDER), so
     * the compiler takes them as memory operands of vpmuludq instead of keeping nine registers: 5 + 9 + 5 + 2 > 16. */
    __m256i tab[9];
    for (int i = 0; i < 5; i++) tab[i] = _mm256_set1_epi64x(r4[i]);
    for (int i = 1; i < 5; i++) tab[4 + i] = _mm256_set1_epi64x((long long)r4[i] * 5);
    const __m256i *T = tab;
    __m256i a0, a1, a2, a3, a4, x0, x1, x2, x3, x4, d0, d1, d2, d3, d4;

    VLOAD(a0, a1, a2, a3, a4, m);                                      /* A_j = m_j, plus h in lane 0 (block 0) */
    a0 = ADD(a0, _mm256_set_epi64x(0, 0, 0, h[0]));
    a1 = ADD(a1, _mm256_set_epi64x(0, 0, 0, h[1]));
    a2 = ADD(a2, _mm256_set_epi64x(0, 0, 0, h[2]));
    a3 = ADD(a3, _mm256_set_epi64x(0, 0, 0, h[3]));
    a4 = ADD(a4, _mm256_set_epi64x(0, 0, 0, h[4]));
    m += 64; blocks -= 4;

    while (blocks >= 4) {                                              /* A <- A r^4 + next group, carried */
        LAUNDER(T);
        VMUL(d0, d1, d2, d3, d4, a0, a1, a2, a3, a4, T[0], T[1], T[2], T[3], T[4], T[5], T[6], T[7], T[8]);
        VLOAD(x0, x1, x2, x3, x4, m);
        d0 = ADD(d0, x0); d1 = ADD(d1, x1); d2 = ADD(d2, x2); d3 = ADD(d3, x3); d4 = ADD(d4, x4);
        VCARRY(d0, d1, d2, d3, d4);
        a0 = d0; a1 = d1; a2 = d2; a3 = d3; a4 = d4;
        m += 64; blocks -= 4;
    }

    /* lanes hold blocks (0, 2, 1, 3) of the last group: multiply by (r^4, r^2, r^3, r) and add the lanes */
    __m256i R0, R1, R2, R3, R4, S1, S2, S3, S4;
#define POW(i) _mm256_set_epi64x(r[i], r3[i], r2[i], r4[i])
#define POW5(i) _mm256_set_epi64x((long long)r[i] * 5, (long long)r3[i] * 5, (long long)r2[i] * 5, (long long)r4[i] * 5)
    R0 = POW(0); R1 = POW(1); R2 = POW(2); R3 = POW(3); R4 = POW(4);
    S1 = POW5(1); S2 = POW5(2); S3 = POW5(3); S4 = POW5(4);
#undef POW
#undef POW5
    VMUL(d0, d1, d2, d3, d4, a0, a1, a2, a3, a4, R0, R1, R2, R3, R4, S1, S2, S3, S4);

    uint64_t t0 = hsum(d0), t1 = hsum(d1), t2 = hsum(d2), t3 = hsum(d3), t4 = hsum(d4), c;
    c = t0 >> 26; t0 &= M26; t1 += c;
    c = t1 >> 26; t1 &= M26; t2 += c;
    c = t2 >> 26; t2 &= M26; t3 += c;
    c = t3 >> 26; t3 &= M26; t4 += c;
    c = t4 >> 26; t4 &= M26; t0 += c * 5;
    c = t0 >> 26; t0 &= M26; t1 += c;
    h[0] = (uint32_t)t0; h[1] = (uint32_t)t1; h[2] = (uint32_t)t2; h[3] = (uint32_t)t3; h[4] = (uint32_t)t4;

    /* wipe the key powers (word stores; kci_wipe goes byte by byte). The table tab[] is wiped below; the final-step
     * powers R/S live in registers and are dead after this point, like the accumulator. */
    volatile uint32_t *w = r2;
    for (int i = 0; i < 5; i++) w[i] = 0;
    w = r3; for (int i = 0; i < 5; i++) w[i] = 0;
    w = r4; for (int i = 0; i < 5; i++) w[i] = 0;
    volatile __m256i *vw = tab;
    for (int i = 0; i < 9; i++) vw[i] = _mm256_setzero_si256();
}
#undef MUL
#undef ADD

#else  /* no AVX2 path in this build */

void kci_avx2_poly1305(uint32_t h[5], const uint32_t r[5], const uint8_t *m, size_t blocks)
{ (void)h; (void)r; (void)m; (void)blocks; }

#endif
