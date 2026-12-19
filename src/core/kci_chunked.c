/* Chunked AEAD (spec section 7.1; D-050, D-056..D-058): STREAM (Hoang, Reyhanitabar, Rogaway, Vizar 2015) over the
 * section-7 AEAD, plus the per-file subkey and the key commitment of file format 4.
 *
 *   chunk nonce  = prefix (7 bytes) || BE32(chunk index) || last (0x00, or 0x01 on the final chunk)
 *   commitment   = SHA-256("KCI-20 key commitment" || block(key, 0, prefix || FF FF FF FF || 0x02))
 *   file subkey  = HMAC-SHA256(key, "KCI-20 file subkey" || salt)
 *
 * Flag 0x02 never names a chunk, so the commitment block is never a chunk's MAC-key block.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include <string.h>
#include "kci_internal.h"

static const char COMMIT_LABEL[] = "KCI-20 key commitment";   /* 21 bytes, no terminator hashed */
static const char SUBKEY_LABEL[] = "KCI-20 file subkey";      /* 18 bytes, no terminator hashed */

void kci_file_subkey(uint8_t sub[KCI_KEY_BYTES], const uint8_t key[KCI_KEY_BYTES], const uint8_t salt[KCI_FILE_SALT_BYTES])
{
    kci_hmac_sha256_state h;
    kci_hmac_sha256_init(&h, key, KCI_KEY_BYTES);
    kci_hmac_sha256_update(&h, (const uint8_t *)SUBKEY_LABEL, sizeof SUBKEY_LABEL - 1);
    kci_hmac_sha256_update(&h, salt, KCI_FILE_SALT_BYTES);
    kci_hmac_sha256_final(&h, sub);                            /* final() wipes the state */
}

static void chunk_nonce(uint8_t n[KCI_NONCE_BYTES], const uint8_t prefix[KCI_CHUNK_PREFIX_BYTES], uint32_t idx, uint8_t flag)
{
    memcpy(n, prefix, KCI_CHUNK_PREFIX_BYTES);
    n[7] = (uint8_t)(idx >> 24); n[8] = (uint8_t)(idx >> 16); n[9] = (uint8_t)(idx >> 8); n[10] = (uint8_t)idx;
    n[11] = flag;
}

void kci_chunked_commitment(uint8_t out[KCI_COMMIT_BYTES], const kci_key *k, const uint8_t prefix[KCI_CHUNK_PREFIX_BYTES])
{
    uint8_t n[KCI_NONCE_BYTES], blk[KCI_BLOCK_BYTES];
    kci_sha256_state h;
    chunk_nonce(n, prefix, 0xFFFFFFFFu, 0x02);
    kci_block(blk, k, 0, n);
    kci_sha256_init(&h);
    kci_sha256_update(&h, (const uint8_t *)COMMIT_LABEL, sizeof COMMIT_LABEL - 1);
    kci_sha256_update(&h, blk, sizeof blk);
    kci_sha256_final(&h, out);
    kci_wipe(blk, sizeof blk);
}

void kci_chunked_init(kci_chunked_ctx *c, const kci_key *k, const uint8_t prefix[KCI_CHUNK_PREFIX_BYTES])
{
    c->key = *k;
    memcpy(c->prefix, prefix, KCI_CHUNK_PREFIX_BYTES);
    c->next = 0;
    c->finished = 0;
}

static int chunk_ok(const kci_chunked_ctx *c, size_t len)
{
    /* a chunk is one section-7 message; where size_t cannot reach the limit (32-bit targets) the length test folds away */
    return !c->finished && c->next <= 0xFFFFFFFFu && (SIZE_MAX <= KCI_MAX_MSG_BYTES || len <= (size_t)KCI_MAX_MSG_BYTES);
}

int kci_chunked_seal(kci_chunked_ctx *c, uint8_t *ct, uint8_t tag[KCI_TAG_BYTES], const uint8_t *pt, size_t len,
                     const uint8_t *aad, size_t aad_len, int last)
{
    if (!chunk_ok(c, len)) return KCI_ERR_LIMIT;
    uint8_t n[KCI_NONCE_BYTES];
    chunk_nonce(n, c->prefix, (uint32_t)c->next, last ? 0x01 : 0x00);
    const int r = kci_aead_encrypt(ct, tag, pt, len, aad, aad_len, &c->key, n);
    if (r != KCI_OK) return r;
    c->next++;
    if (last) { c->finished = 1; kci_key_wipe(&c->key); }
    return KCI_OK;
}

int kci_chunked_open(kci_chunked_ctx *c, uint8_t *pt, const uint8_t *ct, size_t len, const uint8_t tag[KCI_TAG_BYTES],
                     const uint8_t *aad, size_t aad_len, int last)
{
    if (!chunk_ok(c, len)) return KCI_ERR_LIMIT;
    uint8_t n[KCI_NONCE_BYTES];
    chunk_nonce(n, c->prefix, (uint32_t)c->next, last ? 0x01 : 0x00);
    const int r = kci_aead_decrypt(pt, ct, len, tag, aad, aad_len, &c->key, n);   /* writes nothing on KCI_ERR_AUTH */
    if (r != KCI_OK) return r;
    c->next++;
    if (last) { c->finished = 1; kci_key_wipe(&c->key); }
    return KCI_OK;
}

void kci_chunked_wipe(kci_chunked_ctx *c)
{
    kci_wipe(c, sizeof *c);
}
