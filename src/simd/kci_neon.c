/* NEON path (AArch64): KCI-20 blocks 8 per pass (two interleaved 4-lane sets), then 4 per pass for the rest.
 * Same contract as src/simd/kci_avx2.c with 256-byte groups (see kci_simd_xor in kci_internal.h): blocks ctr .. ctr + 4 * ceil(len / 256) - 1.
 * One 128-bit register per state word; lane j holds block (ctr + j).
 *   d rotations (rho1, rho3): whole bytes (KCI-20 v0.5: always 8 and 16; ChaCha mode: 16 and 8), so each is one byte table
 *   lookup (tbl). The index vector is computed per round from the count with arithmetic only, like the AVX2 masks.
 *   b rotations (rho2, rho4, secret): two per-lane shifts, vshlq_u32 by +r and by r - 32 (a negative count shifts right), with
 *   the counts broadcast into vector registers. No branch, memory index or instruction choice depends on the key.
 * Two sets per pass give the core two independent dependency chains per quarter round (a 4-block pass is latency-bound).
 * KCI_NEON_WAYS = 4 builds the 4-per-pass kernel only (for comparison).
 * NEON (Advanced SIMD) is part of every AArch64 CPU, so there is no run-time check. Little-endian only.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "../core/kci_internal.h"

#if KCI_HAVE_NEON
#include <arm_neon.h>

#ifndef KCI_NEON_WAYS
#define KCI_NEON_WAYS 8
#endif

#define ADD(a, b) vaddq_u32(a, b)
#define XOR(a, b) veorq_u32(a, b)
#define RB(x, i) vreinterpretq_u32_u8(vqtbl1q_u8(vreinterpretq_u8_u32(x), i))
#define RV(x, l, q) vorrq_u32(vshlq_u32(x, l), vshlq_u32(x, q))

/* A_rho(a, b, c, d), spec 4.3: d <<<= rho1, b <<<= rho2, d <<<= rho3, b <<<= rho4 */
#define ACT(a, b, c, d)                                  \
    a = ADD(a, b); d = RB(XOR(d, a), i1);                \
    c = ADD(c, d); b = RV(XOR(b, c), l2, q2);            \
    a = ADD(a, b); d = RB(XOR(d, a), i3);                \
    c = ADD(c, d); b = RV(XOR(b, c), l4, q4);

/* Two independent activations, step by step side by side (sets x and y). */
#define ACT2(a, b, c, d, A, B, C, D)                                           \
    a = ADD(a, b);              A = ADD(A, B);                                 \
    d = RB(XOR(d, a), i1);      D = RB(XOR(D, A), i1);                         \
    c = ADD(c, d);              C = ADD(C, D);                                 \
    b = RV(XOR(b, c), l2, q2);  B = RV(XOR(B, C), l2, q2);                     \
    a = ADD(a, b);              A = ADD(A, B);                                 \
    d = RB(XOR(d, a), i3);      D = RB(XOR(D, A), i3);                         \
    c = ADD(c, d);              C = ADD(C, D);                                 \
    b = RV(XOR(b, c), l4, q4);  B = RV(XOR(B, C), l4, q4);

#define COLUMN   ACT(x0,x4,x8,x12) ACT(x1,x5,x9,x13) ACT(x2,x6,x10,x14) ACT(x3,x7,x11,x15)
#define DIAGONAL ACT(x0,x5,x10,x15) ACT(x1,x6,x11,x12) ACT(x2,x7,x8,x13) ACT(x3,x4,x9,x14)
#define COLUMN2  ACT2(x0,x4,x8,x12, y0,y4,y8,y12) ACT2(x1,x5,x9,x13, y1,y5,y9,y13) \
                 ACT2(x2,x6,x10,x14, y2,y6,y10,y14) ACT2(x3,x7,x11,x15, y3,y7,y11,y15)
#define DIAGONAL2 ACT2(x0,x5,x10,x15, y0,y5,y10,y15) ACT2(x1,x6,x11,x12, y1,y6,y11,y12) \
                  ACT2(x2,x7,x8,x13, y2,y7,y8,y13) ACT2(x3,x4,x9,x14, y3,y4,y9,y14)

/* Round r: byte index vectors for the d rotations (result byte j of a word = source byte (j - rho/8) mod 4), and shift-count
 * vectors for the b rotations (left by rho, right by 32 - rho as the negative count rho - 32). */
#define BIDX(rho) vorrq_u8(wbase, vandq_u8(vsubq_u8(bpos, vdupq_n_u8((uint8_t)((rho) >> 3))), three))
#define LOAD_ROT(r)                                                                                     \
    const uint8x16_t i1 = BIDX(k->rot[r][0]), i3 = BIDX(k->rot[r][2]);                                  \
    const int32x4_t l2 = vdupq_n_s32((int32_t)k->rot[r][1]), q2 = vdupq_n_s32((int32_t)k->rot[r][1] - 32); \
    const int32x4_t l4 = vdupq_n_s32((int32_t)k->rot[r][3]), q4 = vdupq_n_s32((int32_t)k->rot[r][3] - 32)

/* 4x4 transpose of 32-bit words: in a, b, c, d lane j = word w..w+3 of block j; out o[j] = those 4 words of block j. */
#define TRANSPOSE4(a, b, c, d, o)                                                            \
    do {                                                                                     \
        const uint32x4_t t0 = vzip1q_u32(a, c), t1 = vzip2q_u32(a, c);                       \
        const uint32x4_t t2 = vzip1q_u32(b, d), t3 = vzip2q_u32(b, d);                       \
        o[0] = vzip1q_u32(t0, t2); o[1] = vzip2q_u32(t0, t2);                                \
        o[2] = vzip1q_u32(t1, t3); o[3] = vzip2q_u32(t1, t3);                                \
    } while (0)

/* Feed-forward, transpose, and XOR 4 full blocks (256 bytes) into out, or store them to ks[16] (block j = ks[4j..4j+3]). */
#define FINISH4(x0,x1,x2,x3,x4,x5,x6,x7,x8,x9,x10,x11,x12,x13,x14,x15, ctrv, out, in, ks)       \
    do {                                                                                        \
        x0 = ADD(x0, c0); x1 = ADD(x1, c1); x2 = ADD(x2, c2); x3 = ADD(x3, c3);                 \
        x4 = ADD(x4, k0); x5 = ADD(x5, k1); x6 = ADD(x6, k2); x7 = ADD(x7, k3);                 \
        x8 = ADD(x8, k4); x9 = ADD(x9, k5); x10 = ADD(x10, k6); x11 = ADD(x11, k7);             \
        x12 = ADD(x12, ctrv); x13 = ADD(x13, n0); x14 = ADD(x14, n1); x15 = ADD(x15, n2);       \
        uint32x4_t w0[4], w1[4], w2[4], w3[4];                                                  \
        TRANSPOSE4(x0, x1, x2, x3, w0); TRANSPOSE4(x4, x5, x6, x7, w1);                         \
        TRANSPOSE4(x8, x9, x10, x11, w2); TRANSPOSE4(x12, x13, x14, x15, w3);                   \
        for (int j = 0; j < 4; j++) {                                                           \
            if (ks) { ks[4 * j] = w0[j]; ks[4 * j + 1] = w1[j]; ks[4 * j + 2] = w2[j]; ks[4 * j + 3] = w3[j]; } \
            else {                                                                              \
                uint8_t *o_ = (out) + 64 * j; const uint8_t *p_ = (in) + 64 * j;                \
                vst1q_u8(o_,      veorq_u8(vld1q_u8(p_),      vreinterpretq_u8_u32(w0[j])));    \
                vst1q_u8(o_ + 16, veorq_u8(vld1q_u8(p_ + 16), vreinterpretq_u8_u32(w1[j])));    \
                vst1q_u8(o_ + 32, veorq_u8(vld1q_u8(p_ + 32), vreinterpretq_u8_u32(w2[j])));    \
                vst1q_u8(o_ + 48, veorq_u8(vld1q_u8(p_ + 48), vreinterpretq_u8_u32(w3[j])));    \
            }                                                                                   \
        }                                                                                       \
    } while (0)

static void wipe128(void *p, size_t n16)
{
    volatile uint32_t *v = (volatile uint32_t *)p;     /* word stores; small buffers only */
    for (size_t i = 0; i < 4 * n16; i++) v[i] = 0;
}

void kci_neon_xor(uint8_t *out, const uint8_t *in, size_t len,
                  const kci_key *k, const uint32_t nonce[3], uint32_t ctr, uint8_t last[KCI_BLOCK_BYTES])
{
    static const uint32_t lane_init[4] = { 0, 1, 2, 3 };
    static const uint8_t bpos_init[16] = { 0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2, 3 };
    static const uint8_t wbase_init[16] = { 0, 0, 0, 0, 4, 4, 4, 4, 8, 8, 8, 8, 12, 12, 12, 12 };
    const uint8x16_t bpos = vld1q_u8(bpos_init), wbase = vld1q_u8(wbase_init), three = vdupq_n_u8(3);
    const uint32x4_t lane = vld1q_u32(lane_init), four = vdupq_n_u32(4);
    const uint32x4_t c0 = vdupq_n_u32(k->c[0]), c1 = vdupq_n_u32(k->c[1]), c2 = vdupq_n_u32(k->c[2]), c3 = vdupq_n_u32(k->c[3]);
    const uint32x4_t k0 = vdupq_n_u32(k->k[0]), k1 = vdupq_n_u32(k->k[1]), k2 = vdupq_n_u32(k->k[2]), k3 = vdupq_n_u32(k->k[3]);
    const uint32x4_t k4 = vdupq_n_u32(k->k[4]), k5 = vdupq_n_u32(k->k[5]), k6 = vdupq_n_u32(k->k[6]), k7 = vdupq_n_u32(k->k[7]);
    const uint32x4_t n0 = vdupq_n_u32(nonce[0]), n1 = vdupq_n_u32(nonce[1]), n2 = vdupq_n_u32(nonce[2]);
    uint32x4_t *const nos = NULL;

#if KCI_NEON_WAYS == 8
    /* 8 blocks per pass while at least 512 bytes remain */
    while (len >= 512) {
        const uint32x4_t cx = ADD(vdupq_n_u32(ctr), lane), cy = ADD(cx, four);
        uint32x4_t x0 = c0, x1 = c1, x2 = c2, x3 = c3, x4 = k0, x5 = k1, x6 = k2, x7 = k3;
        uint32x4_t x8 = k4, x9 = k5, x10 = k6, x11 = k7, x12 = cx, x13 = n0, x14 = n1, x15 = n2;
        uint32x4_t y0 = c0, y1 = c1, y2 = c2, y3 = c3, y4 = k0, y5 = k1, y6 = k2, y7 = k3;
        uint32x4_t y8 = k4, y9 = k5, y10 = k6, y11 = k7, y12 = cy, y13 = n0, y14 = n1, y15 = n2;
        for (int r = 0; r < KCI_ROUNDS; r += 4) {
            { LOAD_ROT(r);     const uint32x4_t rc = vdupq_n_u32(k->rc[r]);     x0 = XOR(x0, rc); y0 = XOR(y0, rc); COLUMN2   }
            { LOAD_ROT(r + 1); const uint32x4_t rc = vdupq_n_u32(k->rc[r + 1]); x1 = XOR(x1, rc); y1 = XOR(y1, rc); DIAGONAL2 }
            { LOAD_ROT(r + 2); const uint32x4_t rc = vdupq_n_u32(k->rc[r + 2]); x2 = XOR(x2, rc); y2 = XOR(y2, rc); COLUMN2   }
            { LOAD_ROT(r + 3); const uint32x4_t rc = vdupq_n_u32(k->rc[r + 3]); x3 = XOR(x3, rc); y3 = XOR(y3, rc); DIAGONAL2 }
        }
        FINISH4(x0,x1,x2,x3,x4,x5,x6,x7,x8,x9,x10,x11,x12,x13,x14,x15, cx, out, in, nos);
        FINISH4(y0,y1,y2,y3,y4,y5,y6,y7,y8,y9,y10,y11,y12,y13,y14,y15, cy, out + 256, in + 256, nos);
        len -= 512; ctr += 8; in += 512; out += 512;
    }
    if (len == 0) return;
#endif

    /* 4 blocks per pass for the rest (the final pass may be partial) */
    for (;;) {
        const uint32x4_t ctrv = ADD(vdupq_n_u32(ctr), lane);
        uint32x4_t x0 = c0, x1 = c1, x2 = c2, x3 = c3, x4 = k0, x5 = k1, x6 = k2, x7 = k3;
        uint32x4_t x8 = k4, x9 = k5, x10 = k6, x11 = k7, x12 = ctrv, x13 = n0, x14 = n1, x15 = n2;
        for (int r = 0; r < KCI_ROUNDS; r += 4) {
            { LOAD_ROT(r);     x0 = XOR(x0, vdupq_n_u32(k->rc[r]));     COLUMN   }
            { LOAD_ROT(r + 1); x1 = XOR(x1, vdupq_n_u32(k->rc[r + 1])); DIAGONAL }
            { LOAD_ROT(r + 2); x2 = XOR(x2, vdupq_n_u32(k->rc[r + 2])); COLUMN   }
            { LOAD_ROT(r + 3); x3 = XOR(x3, vdupq_n_u32(k->rc[r + 3])); DIAGONAL }
        }
        if (len >= 256) {
            FINISH4(x0,x1,x2,x3,x4,x5,x6,x7,x8,x9,x10,x11,x12,x13,x14,x15, ctrv, out, in, nos);
            len -= 256;
            if (len == 0) break;
            ctr += 4; in += 256; out += 256;
            continue;
        }
        /* final partial pass (len is public, so these branches are too) */
        uint32x4_t ks[16], *const kp = ks;
        FINISH4(x0,x1,x2,x3,x4,x5,x6,x7,x8,x9,x10,x11,x12,x13,x14,x15, ctrv, out, in, kp);
        const uint8_t *kb = (const uint8_t *)ks;
        size_t i = 0;
        for (; i + 16 <= len; i += 16) vst1q_u8(out + i, veorq_u8(vld1q_u8(in + i), vld1q_u8(kb + i)));
        for (; i < len; i++) out[i] = in[i] ^ kb[i];
        if (len % 64) {
            const size_t b = len & ~(size_t)63;
            for (int j = 0; j < 64; j++) last[j] = kb[b + (size_t)j];
        }
        wipe128(ks, 16);
        break;
    }
}

#else  /* not an AArch64 GCC/Clang little-endian build */

void kci_neon_xor(uint8_t *out, const uint8_t *in, size_t len,
                  const kci_key *k, const uint32_t nonce[3], uint32_t ctr, uint8_t last[KCI_BLOCK_BYTES])
{ (void)out; (void)in; (void)len; (void)k; (void)nonce; (void)ctr; (void)last; }

#endif
