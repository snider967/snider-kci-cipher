/* NEON path (AArch64): 4 KCI-20 blocks per pass, same contract as src/simd/kci_avx2.c (see kci_simd_xor in kci_internal.h).
 * One 128-bit register per state word; lane j holds block (ctr + j).
 *   Every rotation, b and d alike, is two per-lane shifts: vshlq_u32 by +r and by r - 32 (a negative count shifts right),
 *   with the secret counts broadcast into vector registers. No branch, memory index or instruction choice depends on the key.
 * NEON (Advanced SIMD) is part of every AArch64 CPU, so there is no run-time check. Little-endian only.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "../core/kci_internal.h"

#if KCI_HAVE_NEON
#include <arm_neon.h>

#define ADD(a, b) vaddq_u32(a, b)
#define XOR(a, b) veorq_u32(a, b)
#define ROT(x, l, r) vorrq_u32(vshlq_u32(x, l), vshlq_u32(x, r))

#define ACT(a, b, c, d)                                  \
    a = ADD(a, b); d = ROT(XOR(d, a), l1, q1);           \
    c = ADD(c, d); b = ROT(XOR(b, c), l2, q2);           \
    a = ADD(a, b); d = ROT(XOR(d, a), l3, q3);           \
    c = ADD(c, d); b = ROT(XOR(b, c), l4, q4);

#define COLUMN   ACT(x0,x4,x8,x12) ACT(x1,x5,x9,x13) ACT(x2,x6,x10,x14) ACT(x3,x7,x11,x15)
#define DIAGONAL ACT(x0,x5,x10,x15) ACT(x1,x6,x11,x12) ACT(x2,x7,x8,x13) ACT(x3,x4,x9,x14)

/* Shift-count vectors for round r: left by rho_i, right by 32 - rho_i (as the negative count rho_i - 32). */
#define LOAD_ROT(r)                                                                                     \
    const int32x4_t l1 = vdupq_n_s32((int32_t)k->rot[r][0]), q1 = vdupq_n_s32((int32_t)k->rot[r][0] - 32); \
    const int32x4_t l2 = vdupq_n_s32((int32_t)k->rot[r][1]), q2 = vdupq_n_s32((int32_t)k->rot[r][1] - 32); \
    const int32x4_t l3 = vdupq_n_s32((int32_t)k->rot[r][2]), q3 = vdupq_n_s32((int32_t)k->rot[r][2] - 32); \
    const int32x4_t l4 = vdupq_n_s32((int32_t)k->rot[r][3]), q4 = vdupq_n_s32((int32_t)k->rot[r][3] - 32)

/* 4x4 transpose of 32-bit words: in a, b, c, d lane j = word w..w+3 of block j; out o[j] = those 4 words of block j. */
#define TRANSPOSE4(a, b, c, d, o)                                                            \
    do {                                                                                     \
        const uint32x4_t t0 = vzip1q_u32(a, c), t1 = vzip2q_u32(a, c);                       \
        const uint32x4_t t2 = vzip1q_u32(b, d), t3 = vzip2q_u32(b, d);                       \
        o[0] = vzip1q_u32(t0, t2); o[1] = vzip2q_u32(t0, t2);                                \
        o[2] = vzip1q_u32(t1, t3); o[3] = vzip2q_u32(t1, t3);                                \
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
    const uint32x4_t lane = vld1q_u32(lane_init);
    const uint32x4_t c0 = vdupq_n_u32(k->c[0]), c1 = vdupq_n_u32(k->c[1]), c2 = vdupq_n_u32(k->c[2]), c3 = vdupq_n_u32(k->c[3]);
    const uint32x4_t k0 = vdupq_n_u32(k->k[0]), k1 = vdupq_n_u32(k->k[1]), k2 = vdupq_n_u32(k->k[2]), k3 = vdupq_n_u32(k->k[3]);
    const uint32x4_t k4 = vdupq_n_u32(k->k[4]), k5 = vdupq_n_u32(k->k[5]), k6 = vdupq_n_u32(k->k[6]), k7 = vdupq_n_u32(k->k[7]);
    const uint32x4_t n0 = vdupq_n_u32(nonce[0]), n1 = vdupq_n_u32(nonce[1]), n2 = vdupq_n_u32(nonce[2]);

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

        x0 = ADD(x0, c0); x1 = ADD(x1, c1); x2 = ADD(x2, c2); x3 = ADD(x3, c3);
        x4 = ADD(x4, k0); x5 = ADD(x5, k1); x6 = ADD(x6, k2); x7 = ADD(x7, k3);
        x8 = ADD(x8, k4); x9 = ADD(x9, k5); x10 = ADD(x10, k6); x11 = ADD(x11, k7);
        x12 = ADD(x12, ctrv); x13 = ADD(x13, n0); x14 = ADD(x14, n1); x15 = ADD(x15, n2);

        uint32x4_t w0[4], w1[4], w2[4], w3[4];          /* w_i[j] = words 4i..4i+3 of block j */
        TRANSPOSE4(x0, x1, x2, x3, w0);
        TRANSPOSE4(x4, x5, x6, x7, w1);
        TRANSPOSE4(x8, x9, x10, x11, w2);
        TRANSPOSE4(x12, x13, x14, x15, w3);
        if (len >= 256) {
            for (int j = 0; j < 4; j++) {
                uint8_t *o = out + 64 * j;
                const uint8_t *p = in + 64 * j;
                vst1q_u8(o,      veorq_u8(vld1q_u8(p),      vreinterpretq_u8_u32(w0[j])));
                vst1q_u8(o + 16, veorq_u8(vld1q_u8(p + 16), vreinterpretq_u8_u32(w1[j])));
                vst1q_u8(o + 32, veorq_u8(vld1q_u8(p + 32), vreinterpretq_u8_u32(w2[j])));
                vst1q_u8(o + 48, veorq_u8(vld1q_u8(p + 48), vreinterpretq_u8_u32(w3[j])));
            }
            len -= 256;
            if (len == 0) break;
            ctr += 4; in += 256; out += 256;
            continue;
        }
        /* final partial pass (len is public, so these branches are too) */
        uint32x4_t ks[16];
        for (int j = 0; j < 4; j++) { ks[4 * j] = w0[j]; ks[4 * j + 1] = w1[j]; ks[4 * j + 2] = w2[j]; ks[4 * j + 3] = w3[j]; }
        const uint8_t *kb = (const uint8_t *)ks;
        size_t i = 0;
        for (; i + 16 <= len; i += 16) vst1q_u8(out + i, veorq_u8(vld1q_u8(in + i), vld1q_u8(kb + i)));
        for (; i < len; i++) out[i] = in[i] ^ kb[i];
        if (len % 64) {
            const size_t b = len & ~(size_t)63;
            for (int j = 0; j < 64; j++) last[j] = kb[b + (size_t)j];
        }
        wipe128(ks, 16);
        wipe128(w0, 4); wipe128(w1, 4); wipe128(w2, 4); wipe128(w3, 4);
        break;
    }
}

#else  /* not an AArch64 GCC/Clang little-endian build */

void kci_neon_xor(uint8_t *out, const uint8_t *in, size_t len,
                  const kci_key *k, const uint32_t nonce[3], uint32_t ctr, uint8_t last[KCI_BLOCK_BYTES])
{ (void)out; (void)in; (void)len; (void)k; (void)nonce; (void)ctr; (void)last; }

#endif
