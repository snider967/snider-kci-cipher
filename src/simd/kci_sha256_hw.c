/* SHA-256 compression with CPU instructions: ARMv8 SHA-2 (AArch64) or x86 SHA-NI (x86-64). Plan item C3a, 2026-12-08.
 * Same result as the portable compress in src/core/kci_sha256.c, which stays the fallback (and the only path with -DKCI_NO_SIMD,
 * on other CPUs, or when the run-time check fails). The instructions take no tables and have no data-dependent timing.
 *   AArch64: Linux getauxval(AT_HWCAP) & HWCAP_SHA2; built with __ARM_FEATURE_SHA2 (Apple arm64): always.
 *   x86-64:  CPUID leaf 7 EBX bit 29 (SHA) with leaf 1 ECX bits 9 (SSSE3) and 19 (SSE4.1); result cached.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "../core/kci_internal.h"

#if KCI_HAVE_SHA_HW

static const uint32_t K[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u,
};

#if defined(__aarch64__)
#include <arm_neon.h>
#if defined(__linux__) && !defined(__ARM_FEATURE_SHA2)
#include <sys/auxv.h>
#ifndef HWCAP_SHA2
#define HWCAP_SHA2 (1 << 6)
#endif
#endif

#if defined(__ARM_FEATURE_SHA2)
#define SHA_TARGET
#elif defined(__clang__)
#define SHA_TARGET __attribute__((target("sha2")))
#else
#define SHA_TARGET __attribute__((target("+sha2")))
#endif

int kci_sha256_hw_available(void)
{
#if defined(__ARM_FEATURE_SHA2)
    return 1;
#elif defined(__linux__)
    return (getauxval(AT_HWCAP) & HWCAP_SHA2) != 0;
#else
    return 0;
#endif
}

SHA_TARGET void kci_sha256_hw_compress(uint32_t h[8], const uint8_t *p, size_t blocks)
{
    uint32x4_t abcd = vld1q_u32(h), efgh = vld1q_u32(h + 4);
    while (blocks--) {
        const uint32x4_t abcd0 = abcd, efgh0 = efgh;
        uint32x4_t w[4];
        for (int i = 0; i < 4; i++) w[i] = vreinterpretq_u32_u8(vrev32q_u8(vld1q_u8(p + 16 * i)));
        for (int g = 0; g < 16; g++) {                       /* 4 rounds per group; w[g % 4] = W[4g .. 4g + 3] */
            const uint32x4_t t = vaddq_u32(w[g & 3], vld1q_u32(K + 4 * g)), a = abcd;
            abcd = vsha256hq_u32(abcd, efgh, t);
            efgh = vsha256h2q_u32(efgh, a, t);
            if (g < 12) w[g & 3] = vsha256su1q_u32(vsha256su0q_u32(w[g & 3], w[(g + 1) & 3]), w[(g + 2) & 3], w[(g + 3) & 3]);
        }
        abcd = vaddq_u32(abcd, abcd0);
        efgh = vaddq_u32(efgh, efgh0);
        p += 64;
    }
    vst1q_u32(h, abcd);
    vst1q_u32(h + 4, efgh);
}

#else  /* x86-64 */
#include <immintrin.h>
#include <cpuid.h>

int kci_sha256_hw_available(void)
{
    static int cached;                                       /* 0 unknown, 1 no, 2 yes; every thread computes the same value */
    int c = __atomic_load_n(&cached, __ATOMIC_RELAXED);
    if (!c) {
        unsigned a, b, cx, d, ok = 0;
        if (__get_cpuid(1, &a, &b, &cx, &d) && (cx & (1u << 9)) && (cx & (1u << 19)) &&
            __get_cpuid_count(7, 0, &a, &b, &cx, &d) && (b & (1u << 29)))
            ok = 1;
        c = ok ? 2 : 1;
        __atomic_store_n(&cached, c, __ATOMIC_RELAXED);
    }
    return c == 2;
}

__attribute__((target("sha,ssse3,sse4.1")))
void kci_sha256_hw_compress(uint32_t h[8], const uint8_t *p, size_t blocks)
{
    const __m128i bswap = _mm_set_epi64x(0x0c0d0e0f08090a0bLL, 0x0405060700010203LL);
    __m128i t = _mm_loadu_si128((const __m128i *)h);         /* DCBA */
    __m128i s1 = _mm_loadu_si128((const __m128i *)(h + 4));  /* HGFE */
    t = _mm_shuffle_epi32(t, 0xB1);                          /* CDAB */
    s1 = _mm_shuffle_epi32(s1, 0x1B);                        /* EFGH */
    __m128i s0 = _mm_alignr_epi8(t, s1, 8);                  /* ABEF */
    s1 = _mm_blend_epi16(s1, t, 0xF0);                       /* CDGH */
    while (blocks--) {
        const __m128i s0save = s0, s1save = s1;
        __m128i w[4];
        for (int i = 0; i < 4; i++) w[i] = _mm_shuffle_epi8(_mm_loadu_si128((const __m128i *)(p + 16 * i)), bswap);
        for (int g = 0; g < 16; g++) {                       /* w[g % 4] = W[4g .. 4g + 3] */
            if (g >= 4)                                      /* W_g from W_{g-4} (in w[g % 4]) .. W_{g-1} */
                w[g & 3] = _mm_sha256msg2_epu32(
                    _mm_add_epi32(_mm_sha256msg1_epu32(w[g & 3], w[(g + 1) & 3]), _mm_alignr_epi8(w[(g + 3) & 3], w[(g + 2) & 3], 4)),
                    w[(g + 3) & 3]);
            __m128i m = _mm_add_epi32(w[g & 3], _mm_loadu_si128((const __m128i *)(K + 4 * g)));
            s1 = _mm_sha256rnds2_epu32(s1, s0, m);
            m = _mm_shuffle_epi32(m, 0x0E);
            s0 = _mm_sha256rnds2_epu32(s0, s1, m);
        }
        s0 = _mm_add_epi32(s0, s0save);
        s1 = _mm_add_epi32(s1, s1save);
        p += 64;
    }
    t = _mm_shuffle_epi32(s0, 0x1B);                         /* FEBA */
    s1 = _mm_shuffle_epi32(s1, 0xB1);                        /* DCHG */
    s0 = _mm_blend_epi16(t, s1, 0xF0);                       /* DCBA */
    s1 = _mm_alignr_epi8(s1, t, 8);                          /* HGFE */
    _mm_storeu_si128((__m128i *)h, s0);
    _mm_storeu_si128((__m128i *)(h + 4), s1);
}
#endif

#else  /* no SHA instructions in this build */

int kci_sha256_hw_available(void) { return 0; }
void kci_sha256_hw_compress(uint32_t h[8], const uint8_t *p, size_t blocks) { (void)h; (void)p; (void)blocks; }

#endif
