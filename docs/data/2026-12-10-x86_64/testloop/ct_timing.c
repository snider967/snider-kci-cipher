/* dudect-style constant-time check (Reparaz et al. 2017): fixed-vs-random classes, interleaved at random, Welch t on cycle counts
 * after cropping the slowest 10%. |t| > 10 after 1e6 samples suggests a leak; |t| < 4.5 is the usual "no evidence" bar.
 * Tests: T1 key setup (deck derivation from the key), T2 key setup + 64-byte AEAD encrypt, T3 AEAD decrypt with a wrong tag
 * (byte 0 wrong vs byte 15 wrong), T4 kci_ct_memcmp (first byte vs last byte differs), T5 chunked commitment. */
#include <kci/kci.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <x86intrin.h>

static uint64_t s = 0x9e3779b97f4a7c15ull;
static uint64_t rnd(void) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
static void fill(uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) p[i] = (uint8_t)rnd(); }

typedef struct { double n, mean, m2; } acc;
static void add(acc *a, double x) { a->n++; double d = x - a->mean; a->mean += d / a->n; a->m2 += d * (x - a->mean); }
static double welch(const acc *a, const acc *b) {
    return (a->mean - b->mean) / sqrt(a->m2 / (a->n - 1) / a->n + b->m2 / (b->n - 1) / b->n);
}

#define N 1000000
static uint64_t t[N]; static uint8_t cls[N];
static int cmpu(const void *x, const void *y) { uint64_t a = *(const uint64_t *)x, b = *(const uint64_t *)y; return a < b ? -1 : a > b; }

static double run(int test) {
    static uint8_t fixed_key[32], key[32], buf[64], ct[64], tag[16], badtag[16], nonce[12], a[32], b[32], out[32], prefix[7];
    static kci_key k, ka, kb, kr[256];
    fill(fixed_key, 32); fill(nonce, 12); fill(buf, 64); fill(prefix, 7);
    kci_key_setup(&k, fixed_key);
    kci_aead_encrypt(ct, tag, buf, 64, NULL, 0, &k, nonce);
    { uint8_t t2[32]; kci_key_setup(&ka, fixed_key); fill(t2, 32); kci_key_setup(&kb, t2);
      for (int j = 0; j < 256; j++) { fill(t2, 32); kci_key_setup(&kr[j], t2); } }
    uint8_t ct0[64], tag0[16]; memcpy(ct0, ct, 64); memcpy(tag0, tag, 16);
    for (long i = 0; i < N; i++) {
        cls[i] = rnd() & 1;
        if (test <= 2 || test == 5) { if (cls[i]) fill(key, 32); else memcpy(key, fixed_key, 32); }
        if (test == 8) { if (cls[i]) fill(key, 32); else memcpy(key, fixed_key, 32); }
        if (test == 3) { memcpy(ct, ct0, 64); memcpy(tag, tag0, 16); }
        if (test == 3) { memcpy(badtag, tag, 16); badtag[cls[i] ? 15 : 0] ^= 1; }
        if (test == 4) { fill(a, 32); memcpy(b, a, 32); b[cls[i] ? 31 : 0] ^= 1; }
        unsigned aux; uint64_t t0 = __rdtscp(&aux);
        switch (test) {
        case 1: kci_key_setup(&k, key); break;
        case 2: kci_key_setup(&k, key); kci_aead_encrypt(buf, tag, buf, 64, NULL, 0, &k, nonce); break;
        case 3: (void)kci_aead_decrypt(buf, ct, 64, badtag, NULL, 0, &k, nonce); break;
        case 4: (void)kci_ct_memcmp(a, b, 32); break;
        case 5: kci_key_setup(&k, key); kci_chunked_commitment(out, &k, prefix); break;
        case 6: kci_aead_encrypt(ct, tag, buf, 64, NULL, 0, cls[i] ? &kr[i & 255] : &ka, nonce); break;
        case 7: kci_aead_encrypt(ct, tag, buf, 64, NULL, 0, cls[i] ? &kb : &ka, nonce); break;
        case 8: kci_key_setup(&k, key); kci_aead_encrypt(ct, tag, buf, 64, NULL, 0, &k, nonce); break;
        }
        t[i] = __rdtscp(&aux) - t0;
        if (test == 2) kci_key_setup(&k, fixed_key);
    }
    uint64_t *srt = malloc(sizeof t); memcpy(srt, t, sizeof t); qsort(srt, N, sizeof *srt, cmpu);
    const uint64_t crop = srt[(long)(N * 0.9)]; free(srt);
    acc c0 = {0}, c1 = {0};
    for (long i = 0; i < N; i++) if (t[i] <= crop) add(cls[i] ? &c1 : &c0, (double)t[i]);
    printf("T%d %-46s fixed %.1f cyc  other %.1f cyc  |t| = %.2f\n", test,
           test == 1 ? "key setup: fixed key vs random keys" : test == 2 ? "key setup + AEAD enc 64 B: fixed vs random key" :
           test == 3 ? "AEAD dec, wrong tag: byte 0 vs byte 15" : test == 4 ? "kci_ct_memcmp: first vs last byte differs" :
           test == 5 ? "key setup + commitment: fixed vs random key" : test == 6 ? "AEAD enc only: fixed key vs 256 random keys" :
           test == 7 ? "AEAD enc only: key A vs key B (both fixed)" : "setup + enc, out-of-place: fixed vs random", c0.mean, c1.mean, fabs(welch(&c0, &c1)));
    return fabs(welch(&c0, &c1));
}

int main(void) {
    printf("impl %s, %d samples per test\n", kci_impl(), N);
    for (int rep = 0; rep < 12; rep++) run(7);
    return 0;
}
