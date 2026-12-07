/* NEON Poly1305 (AArch64): four 16-byte blocks at once, same method and contract as src/simd/kci_poly1305_avx2.c
 * (after Goll and Gueron, ITNG 2015). Output is identical to the scalar code in src/core/kci_poly1305.c.
 *   - 26-bit limbs. The accumulator limbs of the four lanes are packed in one uint32x4 per limb (lane j = block 4k + j);
 *     the column sums are two uint64x2 per limb (lanes 0-1 and 2-3).
 *   - umull/umlal by lane: d += a_i * (r^4)_j with the nine r^4 / 5 r^4 words held in three registers.
 *   - vld4q_u32 splits four blocks into words with one lane per block, so the limbs come from shifts within each lane.
 *   - Lane accumulators take every 4th block: A_j <- A_j * r^4 + m_(4k+j); at the end h = A_0 r^4 + A_1 r^3 + A_2 r^2 + A_3 r.
 *   - Straight-line code: no branch and no memory index depends on the key or the message.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "../core/kci_internal.h"

#if KCI_HAVE_NEON
#include <arm_neon.h>

#define M26 0x3ffffffu

/* d_lo/d_hi (lanes 0-1 / 2-3) = a * v[lane], first term, or += for the rest */
#define MUL_L(dl, dh, a, v, l)  do { dl = vmull_laneq_u32(vget_low_u32(a), v, l); dh = vmull_high_laneq_u32(a, v, l); } while (0)
#define MLA_L(dl, dh, a, v, l)  do { dl = vmlal_laneq_u32(dl, vget_low_u32(a), v, l); dh = vmlal_high_laneq_u32(dh, a, v, l); } while (0)

/* Column sums of A * r^4 (not carried). P = (r0, r1, r2, r3), Q = (r4, s1, s2, s3), S = (s4, -, -, -) with s_i = 5 r_i. */
#define VMUL4(P, Q, S)                                                                                       \
    MUL_L(d0l, d0h, a0, P, 0); MUL_L(d1l, d1h, a0, P, 1); MUL_L(d2l, d2h, a0, P, 2);                        \
    MUL_L(d3l, d3h, a0, P, 3); MUL_L(d4l, d4h, a0, Q, 0);                                                   \
    MLA_L(d0l, d0h, a1, S, 0); MLA_L(d1l, d1h, a1, P, 0); MLA_L(d2l, d2h, a1, P, 1);                        \
    MLA_L(d3l, d3h, a1, P, 2); MLA_L(d4l, d4h, a1, P, 3);                                                   \
    MLA_L(d0l, d0h, a2, Q, 3); MLA_L(d1l, d1h, a2, S, 0); MLA_L(d2l, d2h, a2, P, 0);                        \
    MLA_L(d3l, d3h, a2, P, 1); MLA_L(d4l, d4h, a2, P, 2);                                                   \
    MLA_L(d0l, d0h, a3, Q, 2); MLA_L(d1l, d1h, a3, Q, 3); MLA_L(d2l, d2h, a3, S, 0);                        \
    MLA_L(d3l, d3h, a3, P, 0); MLA_L(d4l, d4h, a3, P, 1);                                                   \
    MLA_L(d0l, d0h, a4, Q, 1); MLA_L(d1l, d1h, a4, Q, 2); MLA_L(d2l, d2h, a4, Q, 3);                        \
    MLA_L(d3l, d3h, a4, S, 0); MLA_L(d4l, d4h, a4, P, 0);

/* Four blocks as limbs with the 2^128 bit set; lane j = block j. */
#define VLOAD(x0, x1, x2, x3, x4, m)                                                                         \
    do {                                                                                                     \
        const uint32x4x4_t w_ = vld4q_u32((const uint32_t *)(const void *)(m));                              \
        x0 = vandq_u32(w_.val[0], mask);                                                                     \
        x1 = vandq_u32(vsliq_n_u32(vshrq_n_u32(w_.val[0], 26), w_.val[1], 6), mask);                         \
        x2 = vandq_u32(vsliq_n_u32(vshrq_n_u32(w_.val[1], 20), w_.val[2], 12), mask);                        \
        x3 = vandq_u32(vsliq_n_u32(vshrq_n_u32(w_.val[2], 14), w_.val[3], 18), mask);                        \
        x4 = vorrq_u32(vshrq_n_u32(w_.val[3], 8), hibit);                                                    \
    } while (0)

/* Partial carry of the column sums (both halves), then repack each limb into one uint32x4. */
#define CARRY(lo, hi) do { hi = vaddq_u64(hi, vshrq_n_u64(lo, 26)); lo = vandq_u64(lo, mask64); } while (0)
#define CARRY2(a, b) do { CARRY(a##l, b##l); CARRY(a##h, b##h); } while (0)
#define WRAP(d4, d0) do { const uint64x2_t c_ = vshrq_n_u64(d4, 26); d4 = vandq_u64(d4, mask64);                \
                          d0 = vaddq_u64(d0, vaddq_u64(c_, vshlq_n_u64(c_, 2))); } while (0)   /* c * 5 */
#define VCARRY()                                                                                             \
    do {                                                                                                     \
        CARRY2(d0, d1); CARRY2(d3, d4); CARRY2(d1, d2);                                                      \
        WRAP(d4l, d0l); WRAP(d4h, d0h);                                                                      \
        CARRY2(d2, d3); CARRY2(d0, d1); CARRY2(d3, d4);                                                      \
        a0 = vmovn_high_u64(vmovn_u64(d0l), d0h); a1 = vmovn_high_u64(vmovn_u64(d1l), d1h);                  \
        a2 = vmovn_high_u64(vmovn_u64(d2l), d2h); a3 = vmovn_high_u64(vmovn_u64(d3l), d3h);                  \
        a4 = vmovn_high_u64(vmovn_u64(d4l), d4h);                                                            \
    } while (0)

/* lanes += message limbs, widened (adds before the carry, like the AVX2 code) */
#define ADDM(x0, x1, x2, x3, x4)                                                                             \
    do {                                                                                                     \
        d0l = vaddw_u32(d0l, vget_low_u32(x0)); d0h = vaddw_high_u32(d0h, x0);                               \
        d1l = vaddw_u32(d1l, vget_low_u32(x1)); d1h = vaddw_high_u32(d1h, x1);                               \
        d2l = vaddw_u32(d2l, vget_low_u32(x2)); d2h = vaddw_high_u32(d2h, x2);                               \
        d3l = vaddw_u32(d3l, vget_low_u32(x3)); d3h = vaddw_high_u32(d3h, x3);                               \
        d4l = vaddw_u32(d4l, vget_low_u32(x4)); d4h = vaddw_high_u32(d4h, x4);                               \
    } while (0)

void kci_neon_poly1305(uint32_t h[5], const uint32_t r[5], const uint8_t *m, size_t blocks)
{
    uint32_t r2[5], r3[5], r4[5], pq[12];
    for (int i = 0; i < 5; i++) r2[i] = r[i];
    kci_mul26(r2, r);
    for (int i = 0; i < 5; i++) r3[i] = r2[i];
    kci_mul26(r3, r);
    for (int i = 0; i < 5; i++) r4[i] = r3[i];
    kci_mul26(r4, r);

    const uint32x4_t mask = vdupq_n_u32(M26), hibit = vdupq_n_u32(1u << 24);
    const uint64x2_t mask64 = vdupq_n_u64(M26);
    pq[0] = r4[0]; pq[1] = r4[1]; pq[2] = r4[2]; pq[3] = r4[3];
    pq[4] = r4[4]; pq[5] = r4[1] * 5; pq[6] = r4[2] * 5; pq[7] = r4[3] * 5;
    pq[8] = r4[4] * 5; pq[9] = pq[10] = pq[11] = 0;
    const uint32x4_t P = vld1q_u32(pq), Q = vld1q_u32(pq + 4), S = vld1q_u32(pq + 8);

    uint32x4_t a0, a1, a2, a3, a4, x0, x1, x2, x3, x4;
    uint64x2_t d0l, d0h, d1l, d1h, d2l, d2h, d3l, d3h, d4l, d4h;

    VLOAD(a0, a1, a2, a3, a4, m);                                      /* A_j = m_j, plus h in lane 0 (block 0) */
    a0 = vaddq_u32(a0, vsetq_lane_u32(h[0], vdupq_n_u32(0), 0));
    a1 = vaddq_u32(a1, vsetq_lane_u32(h[1], vdupq_n_u32(0), 0));
    a2 = vaddq_u32(a2, vsetq_lane_u32(h[2], vdupq_n_u32(0), 0));
    a3 = vaddq_u32(a3, vsetq_lane_u32(h[3], vdupq_n_u32(0), 0));
    a4 = vaddq_u32(a4, vsetq_lane_u32(h[4], vdupq_n_u32(0), 0));
    m += 64; blocks -= 4;

    while (blocks >= 4) {                                              /* A <- A r^4 + next group, carried */
        VMUL4(P, Q, S)
        VLOAD(x0, x1, x2, x3, x4, m);
        ADDM(x0, x1, x2, x3, x4);
        VCARRY();
        m += 64; blocks -= 4;
    }

    /* lane j holds block j of the last group: multiply by (r^4, r^3, r^2, r) per lane and add the lanes */
#define POW(i)  { r4[i], r3[i], r2[i], r[i] }
#define POW5(i) { r4[i] * 5, r3[i] * 5, r2[i] * 5, r[i] * 5 }
    uint32_t pw[9][4] = { POW(0), POW(1), POW(2), POW(3), POW(4), POW5(1), POW5(2), POW5(3), POW5(4) };
#undef POW
#undef POW5
    const uint32x4_t R0 = vld1q_u32(pw[0]), R1 = vld1q_u32(pw[1]), R2 = vld1q_u32(pw[2]), R3 = vld1q_u32(pw[3]);
    const uint32x4_t R4 = vld1q_u32(pw[4]), S1 = vld1q_u32(pw[5]), S2 = vld1q_u32(pw[6]), S3 = vld1q_u32(pw[7]);
    const uint32x4_t S4 = vld1q_u32(pw[8]);
#define MV(dl, dh, a, b)  do { dl = vmull_u32(vget_low_u32(a), vget_low_u32(b)); dh = vmull_high_u32(a, b); } while (0)
#define MAV(dl, dh, a, b) do { dl = vmlal_u32(dl, vget_low_u32(a), vget_low_u32(b)); dh = vmlal_high_u32(dh, a, b); } while (0)
    MV(d0l, d0h, a0, R0); MV(d1l, d1h, a0, R1); MV(d2l, d2h, a0, R2); MV(d3l, d3h, a0, R3); MV(d4l, d4h, a0, R4);
    MAV(d0l, d0h, a1, S4); MAV(d1l, d1h, a1, R0); MAV(d2l, d2h, a1, R1); MAV(d3l, d3h, a1, R2); MAV(d4l, d4h, a1, R3);
    MAV(d0l, d0h, a2, S3); MAV(d1l, d1h, a2, S4); MAV(d2l, d2h, a2, R0); MAV(d3l, d3h, a2, R1); MAV(d4l, d4h, a2, R2);
    MAV(d0l, d0h, a3, S2); MAV(d1l, d1h, a3, S3); MAV(d2l, d2h, a3, S4); MAV(d3l, d3h, a3, R0); MAV(d4l, d4h, a3, R1);
    MAV(d0l, d0h, a4, S1); MAV(d1l, d1h, a4, S2); MAV(d2l, d2h, a4, S3); MAV(d3l, d3h, a4, S4); MAV(d4l, d4h, a4, R0);
#undef MV
#undef MAV

    uint64_t t0 = vaddvq_u64(vaddq_u64(d0l, d0h)), t1 = vaddvq_u64(vaddq_u64(d1l, d1h)), t2 = vaddvq_u64(vaddq_u64(d2l, d2h));
    uint64_t t3 = vaddvq_u64(vaddq_u64(d3l, d3h)), t4 = vaddvq_u64(vaddq_u64(d4l, d4h)), c;
    c = t0 >> 26; t0 &= M26; t1 += c;
    c = t1 >> 26; t1 &= M26; t2 += c;
    c = t2 >> 26; t2 &= M26; t3 += c;
    c = t3 >> 26; t3 &= M26; t4 += c;
    c = t4 >> 26; t4 &= M26; t0 += c * 5;
    c = t0 >> 26; t0 &= M26; t1 += c;
    h[0] = (uint32_t)t0; h[1] = (uint32_t)t1; h[2] = (uint32_t)t2; h[3] = (uint32_t)t3; h[4] = (uint32_t)t4;

    /* wipe the key powers (word stores) */
    volatile uint32_t *w = r2;
    for (int i = 0; i < 5; i++) w[i] = 0;
    w = r3; for (int i = 0; i < 5; i++) w[i] = 0;
    w = r4; for (int i = 0; i < 5; i++) w[i] = 0;
    w = pq; for (int i = 0; i < 12; i++) w[i] = 0;
    w = &pw[0][0]; for (int i = 0; i < 36; i++) w[i] = 0;
}

#else  /* no NEON path in this build */

void kci_neon_poly1305(uint32_t h[5], const uint32_t r[5], const uint8_t *m, size_t blocks)
{ (void)h; (void)r; (void)m; (void)blocks; }

#endif
