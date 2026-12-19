/* AEAD mode (spec 7): RFC 8439 section 2.8 composition with KCI-20 in place of ChaCha20.
 * Streaming API plus one-shot wrappers. The one-shot decrypt verifies before it writes anything.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "kci_internal.h"
#include <string.h>

static const uint8_t zeros[16];

/* Poly1305 keyed with block 0 (its first 32 bytes), then the padded AAD. */
static void mac_start(kci_aead_ctx *c, const uint8_t block0[KCI_BLOCK_BYTES], const uint8_t *aad, size_t aad_len)
{
    kci_poly1305_init(&c->mac, block0);
    if (aad_len) kci_poly1305_update(&c->mac, aad, aad_len);
    kci_poly1305_update(&c->mac, zeros, (16 - (aad_len & 15)) & 15);
    c->aad_len = aad_len;
    c->len = 0;
}

void kci_aead_init(kci_aead_ctx *c, const kci_key *k, const uint8_t nonce[KCI_NONCE_BYTES],
                   const uint8_t *aad, size_t aad_len)
{
    uint8_t block0[KCI_BLOCK_BYTES];
    kci_block(block0, k, 0, nonce);                 /* counter 0 -> Poly1305 one-time key */
    mac_start(c, block0, aad, aad_len);
    kci_wipe(block0, sizeof block0);
    kci_stream_init(&c->stream, k, nonce, 1);       /* message keystream starts at counter 1 */
}

/* Short one-shot messages (up to 448 bytes) with SIMD: block 0 (the Poly1305 key) and the message keystream (counters 1..7)
 * come from one SIMD call. tmp = block 0 || (in XOR keystream). Same output as the streaming path (tested).
 * AVX2: one 8-block call costs less than two scalar blocks, so every length 1..448 uses it. NEON (4 blocks per pass): only when
 * block 0 rides in a pass the message needs anyway (65..192 and 257..448 bytes); otherwise block 0 is cheaper as a scalar block. */
#define KCI_AEAD_SHORT_MAX (7 * KCI_BLOCK_BYTES)
static int use_short(size_t len)
{
    const size_t g = KCI_SIMD_GROUP_BYTES;
    return len >= KCI_SIMD_SHORT_MIN && len <= KCI_AEAD_SHORT_MAX
        && (len + KCI_BLOCK_BYTES + g - 1) / g == (len + g - 1) / g && kci_simd_available();
}
static void short_xor(uint8_t tmp[8 * KCI_BLOCK_BYTES], const uint8_t *in, size_t len,
                      const kci_key *k, const uint8_t nonce[KCI_NONCE_BYTES])
{
    uint32_t nw[3];
    uint8_t last[KCI_BLOCK_BYTES];
    for (int i = 0; i < 3; i++) nw[i] = kci_load32(nonce + 4 * i);
    memset(tmp, 0, KCI_BLOCK_BYTES);
    memcpy(tmp + KCI_BLOCK_BYTES, in, len);
    kci_simd_xor(tmp, tmp, KCI_BLOCK_BYTES + len, k, nw, 0, last);   /* counters 0..7: no wrap */
    kci_wipe(last, sizeof last);
}

/* One-shot length check. The parameter is 64-bit so the comparison is not "always false" on 32-bit hosts (gcc -Wtype-limits),
 * where a size_t can never exceed the limit. */
static int too_long(uint64_t len)
{
    return len > KCI_MAX_MSG_BYTES;
}

static int room_for(const kci_aead_ctx *c, size_t len)
{
    return (uint64_t)len <= KCI_MAX_MSG_BYTES - c->len;
}

int kci_aead_encrypt_update(kci_aead_ctx *c, uint8_t *ct, const uint8_t *pt, size_t len)
{
    if (!room_for(c, len)) return KCI_ERR_LIMIT;
    if (len == 0) return KCI_OK;
    int rc = kci_stream_xor(&c->stream, ct, pt, len);
    if (rc != KCI_OK) return rc;
    kci_poly1305_update(&c->mac, ct, len);
    c->len += len;
    return KCI_OK;
}

int kci_aead_decrypt_update(kci_aead_ctx *c, uint8_t *pt, const uint8_t *ct, size_t len)
{
    if (!room_for(c, len)) return KCI_ERR_LIMIT;
    if (len == 0) return KCI_OK;
    kci_poly1305_update(&c->mac, ct, len);          /* MAC the ciphertext before ct may be overwritten in place */
    c->len += len;
    return kci_stream_xor(&c->stream, pt, ct, len);
}

static void finish_tag(kci_aead_ctx *c, uint8_t tag[KCI_TAG_BYTES])
{
    uint8_t lens[16];
    kci_poly1305_update(&c->mac, zeros, (size_t)((16 - (c->len & 15)) & 15));
    for (int i = 0; i < 8; i++) {
        lens[i]     = (uint8_t)(c->aad_len >> (8 * i));
        lens[8 + i] = (uint8_t)(c->len >> (8 * i));
    }
    kci_poly1305_update(&c->mac, lens, sizeof lens);
    kci_poly1305_final(&c->mac, tag);
    kci_wipe(c, sizeof *c);
}

void kci_aead_encrypt_final(kci_aead_ctx *c, uint8_t tag[KCI_TAG_BYTES])
{
    finish_tag(c, tag);
}

int kci_aead_decrypt_final(kci_aead_ctx *c, const uint8_t tag[KCI_TAG_BYTES])
{
    uint8_t expect[KCI_TAG_BYTES];
    finish_tag(c, expect);
    int bad = kci_ct_memcmp(expect, tag, KCI_TAG_BYTES);
    kci_wipe(expect, sizeof expect);
    return bad ? KCI_ERR_AUTH : KCI_OK;
}

/* ---------------- one-shot ---------------- */

int kci_aead_encrypt(uint8_t *ct, uint8_t tag[KCI_TAG_BYTES],
                     const uint8_t *pt, size_t len,
                     const uint8_t *aad, size_t aad_len,
                     const kci_key *k, const uint8_t nonce[KCI_NONCE_BYTES])
{
    kci_aead_ctx c;
    if (too_long(len)) return KCI_ERR_LIMIT;
    if (use_short(len)) {
        uint8_t tmp[8 * KCI_BLOCK_BYTES];
        short_xor(tmp, pt, len, k, nonce);
        mac_start(&c, tmp, aad, aad_len);
        memcpy(ct, tmp + KCI_BLOCK_BYTES, len);
        kci_wipe(tmp, KCI_BLOCK_BYTES + len);
        kci_poly1305_update(&c.mac, ct, len);
        c.len = len;
        kci_aead_encrypt_final(&c, tag);            /* wipes c */
        return KCI_OK;
    }
    kci_aead_init(&c, k, nonce, aad, aad_len);
    int rc = kci_aead_encrypt_update(&c, ct, pt, len);
    if (rc != KCI_OK) { kci_wipe(&c, sizeof c); return rc; }
    kci_aead_encrypt_final(&c, tag);
    return KCI_OK;
}

int kci_aead_decrypt(uint8_t *pt, const uint8_t *ct, size_t len,
                     const uint8_t tag[KCI_TAG_BYTES],
                     const uint8_t *aad, size_t aad_len,
                     const kci_key *k, const uint8_t nonce[KCI_NONCE_BYTES])
{
    kci_aead_ctx c;
    if (too_long(len)) return KCI_ERR_LIMIT;

    if (use_short(len)) {                           /* plaintext stays in tmp until the tag has been checked */
        uint8_t tmp[8 * KCI_BLOCK_BYTES];
        short_xor(tmp, ct, len, k, nonce);
        mac_start(&c, tmp, aad, aad_len);
        kci_poly1305_update(&c.mac, ct, len);
        c.len = len;
        const int ok = kci_aead_decrypt_final(&c, tag) == KCI_OK;
        if (ok) memcpy(pt, tmp + KCI_BLOCK_BYTES, len);
        kci_wipe(tmp, KCI_BLOCK_BYTES + len);
        return ok ? KCI_OK : KCI_ERR_AUTH;
    }

    /* pass 1: authenticate only, so nothing is released on failure */
    kci_aead_init(&c, k, nonce, aad, aad_len);
    if (len) kci_poly1305_update(&c.mac, ct, len);
    c.len = len;
    if (kci_aead_decrypt_final(&c, tag) != KCI_OK) return KCI_ERR_AUTH;

    /* pass 2: decrypt */
    kci_stream s;
    kci_stream_init(&s, k, nonce, 1);
    int rc = len ? kci_stream_xor(&s, pt, ct, len) : KCI_OK;
    kci_stream_wipe(&s);
    return rc;
}

int kci_ct_memcmp(const void *a, const void *b, size_t n)
{
    const volatile uint8_t *x = (const volatile uint8_t *)a, *y = (const volatile uint8_t *)b;
    uint32_t d = 0;
    for (size_t i = 0; i < n; i++) d |= (uint32_t)(x[i] ^ y[i]);
    /* 0 -> 0, nonzero -> -1, without a data-dependent branch */
    return (int)((uint32_t)0 - ((d | (0u - d)) >> 31));
}
