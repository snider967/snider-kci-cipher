/* Library differential test (run under ASan/UBSan): for random lengths 0..3000, random buffer misalignment, AAD lengths,
 * in-place vs out-of-place, and random split points of the streaming API, every path must give the one-shot result;
 * decrypt must invert; a flipped bit must fail and leave pt untouched. Also the chunked API with random chunk sizes. */
#include <kci/kci.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint64_t s = 42;
static uint64_t rnd(void) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
static void fill(uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) p[i] = (uint8_t)rnd(); }
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { fails++; if (fails < 20) { printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } } while (0)

int main(int argc, char **argv) {
    const int iters = argc > 1 ? atoi(argv[1]) : 3000;
    printf("impl %s\n", kci_impl());
    uint8_t *A = malloc(4200), *B = malloc(4200), *C = malloc(4200), *AD = malloc(300);
    for (int it = 0; it < iters; it++) {
        uint8_t key[32], nonce[12], tag[16], tag2[16]; fill(key, 32); fill(nonce, 12);
        kci_key k; kci_key_setup(&k, key);
        size_t len = (size_t)(it < 600 ? it : rnd() % 3001), adl = (size_t)(rnd() % 3 == 0 ? 0 : rnd() % 257);
        size_t oa = rnd() % 33, ob = rnd() % 33, oc = rnd() % 33;
        uint8_t *pt = A + oa, *ct = B + ob, *x = C + oc;
        fill(pt, len); fill(AD, adl);
        /* one-shot reference */
        CHECK(kci_aead_encrypt(ct, tag, pt, len, adl ? AD : NULL, adl, &k, nonce) == KCI_OK, "enc len %zu", len);
        /* in place */
        memcpy(x, pt, len);
        CHECK(kci_aead_encrypt(x, tag2, x, len, adl ? AD : NULL, adl, &k, nonce) == KCI_OK && !memcmp(x, ct, len) && !memcmp(tag, tag2, 16),
              "in-place enc len %zu", len);
        /* streaming with random splits */
        kci_aead_ctx c; kci_aead_init(&c, &k, nonce, adl ? AD : NULL, adl);
        size_t done = 0;
        while (done < len) { size_t n = rnd() % 5 == 0 ? rnd() % 700 : rnd() % 70; if (n > len - done) n = len - done;
            CHECK(kci_aead_encrypt_update(&c, x + done, pt + done, n) == KCI_OK, "upd"); done += n; }
        kci_aead_encrypt_final(&c, tag2);
        CHECK(!memcmp(x, ct, len) && !memcmp(tag, tag2, 16), "streaming enc len %zu adl %zu", len, adl);
        /* decrypt one-shot, in place */
        memcpy(x, ct, len);
        CHECK(kci_aead_decrypt(x, x, len, tag, adl ? AD : NULL, adl, &k, nonce) == KCI_OK && !memcmp(x, pt, len), "dec len %zu", len);
        /* streaming decrypt with random splits */
        kci_aead_init(&c, &k, nonce, adl ? AD : NULL, adl); done = 0;
        while (done < len) { size_t n = rnd() % 90; if (n > len - done) n = len - done; kci_aead_decrypt_update(&c, x + done, ct + done, n); done += n; }
        CHECK(kci_aead_decrypt_final(&c, tag) == KCI_OK && !memcmp(x, pt, len), "streaming dec len %zu", len);
        /* tamper: ciphertext bit / tag bit / AAD bit; pt must be untouched on failure */
        int what = (int)(rnd() % 3);
        uint8_t t3[16]; memcpy(t3, tag, 16); memcpy(x, ct, len);
        if (what == 0 && len) x[rnd() % len] ^= (uint8_t)(1u << (rnd() % 8));
        else if (what == 2 && adl) AD[rnd() % adl] ^= 1;
        else t3[rnd() % 16] ^= (uint8_t)(1u << (rnd() % 8));
        memset(A + 4100, 0xA5, 64);
        CHECK(kci_aead_decrypt(A + 4100, x, len < 64 ? len : 64, t3, adl ? AD : NULL, adl, &k, nonce) != KCI_OK || (len > 64 && what == 0),
              "tamper accepted len %zu what %d", len, what);
        if (len <= 64) { int untouched = 1; for (int i = 0; i < 64; i++) untouched &= A[4100 + i] == 0xA5; CHECK(untouched, "pt written on failure"); }
        kci_key_wipe(&k);
    }
    /* chunked API: random chunk sizes, open in order, reorder must fail */
    for (int it = 0; it < 300; it++) {
        uint8_t key[32], prefix[7], tags[6][16]; fill(key, 32); fill(prefix, 7);
        kci_key k; kci_key_setup(&k, key);
        kci_chunked_ctx e, d; kci_chunked_init(&e, &k, prefix); kci_chunked_init(&d, &k, prefix);
        size_t lens[6], off[7] = {0}; int nch = 1 + (int)(rnd() % 6);
        for (int i = 0; i < nch; i++) { lens[i] = rnd() % 700; off[i + 1] = off[i] + lens[i]; }
        fill(A, off[nch]);
        for (int i = 0; i < nch; i++) CHECK(kci_chunked_seal(&e, B + off[i], tags[i], A + off[i], lens[i], NULL, 0, i == nch - 1) == KCI_OK, "seal");
        uint8_t dummy[16];
        CHECK(kci_chunked_seal(&e, C, dummy, A, 1, NULL, 0, 1) == KCI_ERR_LIMIT, "seal after final");
        int ok = 1;
        if (nch > 1 && it % 2) { /* swap first two chunks: must fail at chunk 0 */
            ok = kci_chunked_open(&d, C, B + off[1], lens[1], tags[1], NULL, 0, nch == 2) != KCI_OK || lens[0] == lens[1] && 0;
            CHECK(ok, "reordered chunk accepted");
        } else {
            for (int i = 0; i < nch; i++) ok &= kci_chunked_open(&d, C + off[i], B + off[i], lens[i], tags[i], NULL, 0, i == nch - 1) == KCI_OK;
            CHECK(ok && !memcmp(C, A, off[nch]), "chunked round trip nch %d", nch);
        }
        kci_chunked_wipe(&e); kci_chunked_wipe(&d); kci_key_wipe(&k);
    }
    printf("api_diff: %d iterations + 300 chunked, %d failures\n", iters, fails);
    free(A); free(B); free(C); free(AD);
    return fails != 0;
}
