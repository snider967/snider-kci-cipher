/* KCI-20 runtime and performance study: KCI-20 against industry ciphers on the same machine.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0.
 *
 * Baselines are loaded at run time (dlopen) from the system's OpenSSL 3 (libcrypto.so.3) and libsodium
 * (libsodium.so.23), so no development headers are needed; the prototypes below are their stable public ABI.
 * Missing libraries are skipped and reported.
 *
 * Modes (see bench/perf/README.md for the protocol):
 *   kci_perf env                      machine / build description
 *   kci_perf check                    correctness cross-checks of every operation against each other
 *   kci_perf speed RUN ROUNDS MS      randomised interleaved throughput study, CSV on stdout
 *   kci_perf kdf RUN REPS             PBKDF2-HMAC-SHA256, 600 000 iterations: KCI vs OpenSSL, interleaved
 *   kci_perf threads RUN REPS SECS    multi-core throughput, 1/2/4/8 threads
 *   kci_perf ct TARGET N              dudect-style constant-time test (Welch t, fixed vs random class)
 *   kci_perf breakdown ROUNDS         median core cycles per library component (key setup, block, stream, Poly1305, AEAD)
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#if defined(__x86_64__) || defined(__i386__)
#include <x86intrin.h>
#endif
#include "kci/kci.h"
#include "kci_internal.h"

#ifndef KCI_PERF_CFLAGS
#define KCI_PERF_CFLAGS "?"
#endif

/* ------------------------------------------------------------------ timing */
#if defined(__x86_64__) || defined(__i386__)
static inline uint64_t tsc(void) { _mm_lfence(); uint64_t t = __rdtsc(); _mm_lfence(); return t; }
#elif defined(__aarch64__)
/* AArch64: the generic timer (fixed frequency, often 24 MHz-1 GHz, so coarser than a TSC); isb keeps it in program order */
static inline uint64_t tsc(void) { uint64_t t; __asm__ volatile("isb\n\tmrs %0, cntvct_el0\n\tisb" : "=r"(t) :: "memory"); return t; }
#else
#error "kci_perf: no cycle counter for this architecture"
#endif
static double now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC_RAW, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}
static double tsc_ghz(void)
{
    double t0 = now_ns(); uint64_t c0 = tsc();
    while (now_ns() - t0 < 2e8) { }
    double t1 = now_ns(); uint64_t c1 = tsc();
    return (double)(c1 - c0) / (t1 - t0);
}
/* Core clock estimate: a chain of dependent 1-cycle adds (10 per iteration) takes 10 core cycles per iteration. */
static double core_ghz(void)
{
    uint64_t n = 20000000, x = 0;
    double t0 = now_ns();
    __asm__ volatile(
        "1:\n\t"
#if defined(__x86_64__) || defined(__i386__)
        "add $1, %1\n\tadd $1, %1\n\tadd $1, %1\n\tadd $1, %1\n\tadd $1, %1\n\t"
        "add $1, %1\n\tadd $1, %1\n\tadd $1, %1\n\tadd $1, %1\n\tadd $1, %1\n\t"
        "dec %0\n\tjnz 1b\n\t"
#else
        "add %1, %1, #1\n\tadd %1, %1, #1\n\tadd %1, %1, #1\n\tadd %1, %1, #1\n\tadd %1, %1, #1\n\t"
        "add %1, %1, #1\n\tadd %1, %1, #1\n\tadd %1, %1, #1\n\tadd %1, %1, #1\n\tadd %1, %1, #1\n\t"
        "subs %0, %0, #1\n\tb.ne 1b\n\t"
#endif
        : "+r"(n), "+r"(x) :: "cc");
    double t1 = now_ns();
    return 20000000.0 * 10.0 / (t1 - t0);
}

/* ------------------------------------------------------------------ rng (xoshiro256**) */
static uint64_t rs[4] = { 0x9E3779B97F4A7C15u, 0xBF58476D1CE4E5B9u, 0x94D049BB133111EBu, 0x2545F4914F6CDD1Du };
static inline uint64_t rotl64(uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }
static uint64_t rnd(void)
{
    uint64_t r = rotl64(rs[1] * 5, 7) * 9, t = rs[1] << 17;
    rs[2] ^= rs[0]; rs[3] ^= rs[1]; rs[1] ^= rs[2]; rs[0] ^= rs[3]; rs[2] ^= t; rs[3] = rotl64(rs[3], 45);
    return r;
}
static void rnd_seed(uint64_t s) { for (int i = 0; i < 4; i++) { s += 0x9E3779B97F4A7C15u; uint64_t z = s; z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9u; z = (z ^ (z >> 27)) * 0x94D049BB133111EBu; rs[i] = z ^ (z >> 31); } }
static void rnd_bytes(uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) p[i] = (uint8_t)rnd(); }

/* ------------------------------------------------------------------ OpenSSL / libsodium ABI */
typedef struct ossl_ctx ossl_ctx;
static struct {
    int ok;
    const char *(*version)(int);
    ossl_ctx *(*ctx_new)(void);
    void (*ctx_free)(ossl_ctx *);
    const void *(*chacha20)(void), *(*chacha20_poly1305)(void), *(*aes_128_gcm)(void), *(*aes_256_gcm)(void), *(*aes_128_ctr)(void);
    int (*enc_init)(ossl_ctx *, const void *, void *, const uint8_t *, const uint8_t *);
    int (*enc_update)(ossl_ctx *, uint8_t *, int *, const uint8_t *, int);
    int (*enc_final)(ossl_ctx *, uint8_t *, int *);
    int (*dec_init)(ossl_ctx *, const void *, void *, const uint8_t *, const uint8_t *);
    int (*dec_update)(ossl_ctx *, uint8_t *, int *, const uint8_t *, int);
    int (*dec_final)(ossl_ctx *, uint8_t *, int *);
    int (*ctrl)(ossl_ctx *, int, int, void *);
    const void *(*sha256)(void);
    int (*digest)(const void *, size_t, uint8_t *, unsigned *, const void *, void *);
    int (*pbkdf2)(const char *, int, const uint8_t *, int, int, const void *, int, uint8_t *);
} O;
#define EVP_CTRL_AEAD_GET_TAG 0x10
#define EVP_CTRL_AEAD_SET_TAG 0x11

static struct {
    int ok, aes;
    int (*init)(void);
    const char *(*version)(void);
    int (*stream_xor_ic)(uint8_t *, const uint8_t *, unsigned long long, const uint8_t *, uint32_t, const uint8_t *);
    int (*c20p_enc)(uint8_t *, uint8_t *, unsigned long long *, const uint8_t *, unsigned long long,
                    const uint8_t *, unsigned long long, const uint8_t *, const uint8_t *, const uint8_t *);
    int (*c20p_dec)(uint8_t *, uint8_t *, const uint8_t *, unsigned long long, const uint8_t *,
                    const uint8_t *, unsigned long long, const uint8_t *, const uint8_t *);
    int (*aes_avail)(void);
    size_t (*aes_statebytes)(void);
    int (*aes_beforenm)(void *, const uint8_t *);
    int (*aes_enc)(uint8_t *, uint8_t *, unsigned long long *, const uint8_t *, unsigned long long,
                   const uint8_t *, unsigned long long, const uint8_t *, const uint8_t *, const void *);
    int (*aes_dec)(uint8_t *, uint8_t *, const uint8_t *, unsigned long long, const uint8_t *,
                   const uint8_t *, unsigned long long, const uint8_t *, const void *);
} S;

#define SYM(lib, dst, name) do { *(void **)(&(dst)) = dlsym(lib, name); if (!(dst)) { fprintf(stderr, "missing %s\n", name); return; } } while (0)
static void load_libs(void)
{
    void *c = dlopen("libcrypto.so.3", RTLD_NOW);
    if (c) {
        SYM(c, O.version, "OpenSSL_version"); SYM(c, O.ctx_new, "EVP_CIPHER_CTX_new"); SYM(c, O.ctx_free, "EVP_CIPHER_CTX_free");
        SYM(c, O.chacha20, "EVP_chacha20"); SYM(c, O.chacha20_poly1305, "EVP_chacha20_poly1305");
        SYM(c, O.aes_128_gcm, "EVP_aes_128_gcm"); SYM(c, O.aes_256_gcm, "EVP_aes_256_gcm"); SYM(c, O.aes_128_ctr, "EVP_aes_128_ctr");
        SYM(c, O.enc_init, "EVP_EncryptInit_ex"); SYM(c, O.enc_update, "EVP_EncryptUpdate"); SYM(c, O.enc_final, "EVP_EncryptFinal_ex");
        SYM(c, O.dec_init, "EVP_DecryptInit_ex"); SYM(c, O.dec_update, "EVP_DecryptUpdate"); SYM(c, O.dec_final, "EVP_DecryptFinal_ex");
        SYM(c, O.ctrl, "EVP_CIPHER_CTX_ctrl"); SYM(c, O.sha256, "EVP_sha256"); SYM(c, O.digest, "EVP_Digest");
        SYM(c, O.pbkdf2, "PKCS5_PBKDF2_HMAC");
        O.ok = 1;
    }
    void *s = dlopen("libsodium.so.23", RTLD_NOW);
    if (s) {
        SYM(s, S.init, "sodium_init"); SYM(s, S.version, "sodium_version_string");
        SYM(s, S.stream_xor_ic, "crypto_stream_chacha20_ietf_xor_ic");
        SYM(s, S.c20p_enc, "crypto_aead_chacha20poly1305_ietf_encrypt_detached");
        SYM(s, S.c20p_dec, "crypto_aead_chacha20poly1305_ietf_decrypt_detached");
        SYM(s, S.aes_avail, "crypto_aead_aes256gcm_is_available"); SYM(s, S.aes_statebytes, "crypto_aead_aes256gcm_statebytes");
        SYM(s, S.aes_beforenm, "crypto_aead_aes256gcm_beforenm");
        SYM(s, S.aes_enc, "crypto_aead_aes256gcm_encrypt_detached_afternm");
        SYM(s, S.aes_dec, "crypto_aead_aes256gcm_decrypt_detached_afternm");
        if (S.init() < 0) return;
        S.ok = 1; S.aes = S.aes_avail();
    }
}

/* ------------------------------------------------------------------ operations */
#define MAXLEN ((size_t)16 << 20)
static const size_t SIZES[] = { 16, 64, 256, 1024, 1500, 4096, 16384, 65536, 1u << 20, 16u << 20 };
#define NSIZES (sizeof SIZES / sizeof SIZES[0])

static uint8_t KEY[32], NONCE[12];
static uint8_t *IN;           /* shared plaintext, MAXLEN bytes */

typedef struct {
    kci_key k, kc;                         /* KCI-20 key, ChaCha20-mode key on the KCI engine */
    ossl_ctx *oe, *od;                     /* OpenSSL encrypt / decrypt contexts */
    void *aes_state;                       /* libsodium AES-GCM precomputed state */
    uint8_t *ct;                           /* ciphertext of IN (decrypt ops) */
    uint8_t tags[NSIZES][16];              /* tag of IN[0..SIZES[i]) */
} ctx_t;

typedef struct op op_t;
struct op {
    const char *name, *family, *lib;       /* e.g. "aead-enc", "ChaCha20-Poly1305", "openssl" */
    int  (*avail)(void);
    void (*init)(ctx_t *, const op_t *);
    int  (*run)(ctx_t *, uint8_t *out, size_t len, int si);
    int  dec;                              /* needs ciphertext + tags */
    int  (*enc_for_dec)(ctx_t *, uint8_t *out, size_t len, int si);   /* encryptor whose tags dec checks */
};

static int yes(void) { return 1; }
static int have_o(void) { return O.ok; }
static int have_s(void) { return S.ok; }
static int have_s_aes(void) { return S.ok && S.aes; }

static void chacha_mode_key(kci_key *k, const uint8_t key[32])
{
    static const uint32_t cc[4] = { 0x61707865u, 0x3320646eu, 0x79622d32u, 0x6b206574u };
    for (int i = 0; i < 4; i++) k->c[i] = cc[i];
    for (int i = 0; i < 8; i++) k->k[i] = kci_load32(key + 4 * i);
    for (int r = 0; r < KCI_ROUNDS; r++) { k->rot[r][0] = 16; k->rot[r][1] = 12; k->rot[r][2] = 8; k->rot[r][3] = 7; k->rc[r] = 0; }
}

/* KCI-20 and ChaCha20 on the KCI engine */
static void i_kci(ctx_t *c, const op_t *o) { (void)o; kci_key_setup(&c->k, KEY); chacha_mode_key(&c->kc, KEY); }
static int r_kci_stream(ctx_t *c, uint8_t *out, size_t len, int si) { (void)si; kci_stream s; kci_raw_init(&s, &c->k, NONCE); return kci_stream_xor(&s, out, IN, len); }
static int r_kci_enc(ctx_t *c, uint8_t *out, size_t len, int si) { return kci_aead_encrypt(out, c->tags[si], IN, len, NULL, 0, &c->k, NONCE); }
static int r_kci_dec(ctx_t *c, uint8_t *out, size_t len, int si) { return kci_aead_decrypt(out, c->ct, len, c->tags[si], NULL, 0, &c->k, NONCE); }
static int r_kcc_stream(ctx_t *c, uint8_t *out, size_t len, int si) { (void)si; kci_stream s; kci_stream_init(&s, &c->kc, NONCE, 1); return kci_stream_xor(&s, out, IN, len); }
static int r_kcc_enc(ctx_t *c, uint8_t *out, size_t len, int si) { return kci_aead_encrypt(out, c->tags[si], IN, len, NULL, 0, &c->kc, NONCE); }
static int r_kcc_dec(ctx_t *c, uint8_t *out, size_t len, int si) { return kci_aead_decrypt(out, c->ct, len, c->tags[si], NULL, 0, &c->kc, NONCE); }
static int r_kci_sha(ctx_t *c, uint8_t *out, size_t len, int si) { (void)c; (void)si; kci_sha256(out, IN, len); return 0; }

/* OpenSSL */
static const void *ossl_cipher(const char *fam)
{
    if (!strcmp(fam, "ChaCha20")) return O.chacha20();
    if (!strcmp(fam, "ChaCha20-Poly1305")) return O.chacha20_poly1305();
    if (!strcmp(fam, "AES-128-GCM")) return O.aes_128_gcm();
    if (!strcmp(fam, "AES-256-GCM")) return O.aes_256_gcm();
    if (!strcmp(fam, "AES-128-CTR")) return O.aes_128_ctr();
    return NULL;
}
static uint8_t IV16[16];      /* OpenSSL ChaCha20 / AES-CTR IV: 32-bit LE counter (= 1) || 96-bit nonce */
static void i_ossl(ctx_t *c, const op_t *o)
{
    const void *ci = ossl_cipher(o->family);
    c->oe = O.ctx_new(); c->od = O.ctx_new();
    const uint8_t *iv = (!strcmp(o->family, "ChaCha20") || !strcmp(o->family, "AES-128-CTR")) ? IV16 : NONCE;
    O.enc_init(c->oe, ci, NULL, KEY, iv);
    O.dec_init(c->od, ci, NULL, KEY, iv);
}
static int r_ossl_stream(ctx_t *c, uint8_t *out, size_t len, int si)
{
    (void)si; int ol = 0;
    if (O.enc_init(c->oe, NULL, NULL, NULL, IV16) != 1) return -1;
    return O.enc_update(c->oe, out, &ol, IN, (int)len) == 1 && (size_t)ol == len ? 0 : -1;
}
static int r_ossl_enc(ctx_t *c, uint8_t *out, size_t len, int si)
{
    int ol = 0, fl = 0;
    if (O.enc_init(c->oe, NULL, NULL, NULL, NONCE) != 1) return -1;
    if (O.enc_update(c->oe, out, &ol, IN, (int)len) != 1) return -1;
    if (O.enc_final(c->oe, out + ol, &fl) != 1) return -1;
    return O.ctrl(c->oe, EVP_CTRL_AEAD_GET_TAG, 16, c->tags[si]) == 1 ? 0 : -1;
}
static int r_ossl_dec(ctx_t *c, uint8_t *out, size_t len, int si)
{
    int ol = 0, fl = 0;
    if (O.dec_init(c->od, NULL, NULL, NULL, NONCE) != 1) return -1;
    if (O.dec_update(c->od, out, &ol, c->ct, (int)len) != 1) return -1;
    if (O.ctrl(c->od, EVP_CTRL_AEAD_SET_TAG, 16, c->tags[si]) != 1) return -1;
    return O.dec_final(c->od, out + ol, &fl) > 0 ? 0 : -2;
}
static int r_ossl_sha(ctx_t *c, uint8_t *out, size_t len, int si) { (void)c; (void)si; unsigned n; return O.digest(IN, len, out, &n, O.sha256(), NULL) == 1 ? 0 : -1; }

/* libsodium */
static void i_sod(ctx_t *c, const op_t *o)
{
    if (!strcmp(o->family, "AES-256-GCM")) {
        c->aes_state = aligned_alloc(64, (S.aes_statebytes() + 63) / 64 * 64);
        S.aes_beforenm(c->aes_state, KEY);
    }
}
static int r_sod_stream(ctx_t *c, uint8_t *out, size_t len, int si) { (void)c; (void)si; return S.stream_xor_ic(out, IN, len, NONCE, 1, KEY); }
static int r_sod_c20p_enc(ctx_t *c, uint8_t *out, size_t len, int si) { unsigned long long ml; return S.c20p_enc(out, c->tags[si], &ml, IN, len, NULL, 0, NULL, NONCE, KEY); }
static int r_sod_c20p_dec(ctx_t *c, uint8_t *out, size_t len, int si) { return S.c20p_dec(out, NULL, c->ct, len, c->tags[si], NULL, 0, NONCE, KEY); }
static int r_sod_aes_enc(ctx_t *c, uint8_t *out, size_t len, int si) { unsigned long long ml; return S.aes_enc(out, c->tags[si], &ml, IN, len, NULL, 0, NULL, NONCE, c->aes_state); }
static int r_sod_aes_dec(ctx_t *c, uint8_t *out, size_t len, int si) { return S.aes_dec(out, NULL, c->ct, len, c->tags[si], NULL, 0, NONCE, c->aes_state); }

static const op_t OPS[] = {
    { "stream",   "KCI-20",            "kci",      yes,    i_kci,  r_kci_stream,   0, NULL },
    { "aead-enc", "KCI-20-Poly1305",   "kci",      yes,    i_kci,  r_kci_enc,      0, NULL },
    { "aead-dec", "KCI-20-Poly1305",   "kci",      yes,    i_kci,  r_kci_dec,      1, r_kci_enc },
    { "stream",   "ChaCha20",          "kci-engine", yes,  i_kci,  r_kcc_stream,   0, NULL },
    { "aead-enc", "ChaCha20-Poly1305", "kci-engine", yes,  i_kci,  r_kcc_enc,      0, NULL },
    { "aead-dec", "ChaCha20-Poly1305", "kci-engine", yes,  i_kci,  r_kcc_dec,      1, r_kcc_enc },
    { "hash",     "SHA-256",           "kci",      yes,    i_kci,  r_kci_sha,      0, NULL },
    { "stream",   "ChaCha20",          "openssl",  have_o, i_ossl, r_ossl_stream,  0, NULL },
    { "stream",   "AES-128-CTR",       "openssl",  have_o, i_ossl, r_ossl_stream,  0, NULL },
    { "aead-enc", "ChaCha20-Poly1305", "openssl",  have_o, i_ossl, r_ossl_enc,     0, NULL },
    { "aead-dec", "ChaCha20-Poly1305", "openssl",  have_o, i_ossl, r_ossl_dec,     1, r_ossl_enc },
    { "aead-enc", "AES-128-GCM",       "openssl",  have_o, i_ossl, r_ossl_enc,     0, NULL },
    { "aead-dec", "AES-128-GCM",       "openssl",  have_o, i_ossl, r_ossl_dec,     1, r_ossl_enc },
    { "aead-enc", "AES-256-GCM",       "openssl",  have_o, i_ossl, r_ossl_enc,     0, NULL },
    { "aead-dec", "AES-256-GCM",       "openssl",  have_o, i_ossl, r_ossl_dec,     1, r_ossl_enc },
    { "hash",     "SHA-256",           "openssl",  have_o, i_ossl, r_ossl_sha,     0, NULL },
    { "stream",   "ChaCha20",          "libsodium", have_s, i_sod, r_sod_stream,   0, NULL },
    { "aead-enc", "ChaCha20-Poly1305", "libsodium", have_s, i_sod, r_sod_c20p_enc, 0, NULL },
    { "aead-dec", "ChaCha20-Poly1305", "libsodium", have_s, i_sod, r_sod_c20p_dec, 1, r_sod_c20p_enc },
    { "aead-enc", "AES-256-GCM",       "libsodium", have_s_aes, i_sod, r_sod_aes_enc, 0, NULL },
    { "aead-dec", "AES-256-GCM",       "libsodium", have_s_aes, i_sod, r_sod_aes_dec, 1, r_sod_aes_enc },
};
#define NOPS (sizeof OPS / sizeof OPS[0])

/* A portable build measures only the KCI library (baselines do not depend on it; run_study.sh measures them in the SIMD
 * build), unless KCI_PERF_BASELINES is set: ab_poly1305.sh sets it, because there a portable "old" build (ARM64 before NEON)
 * needs the baselines as drift controls. Every SIMD build (avx2, neon) measures them. */
static int op_in_build(const op_t *o)
{
    if (!o->avail()) return 0;
    if (!strcmp(kci_impl(), "portable") && !getenv("KCI_PERF_BASELINES") && strcmp(o->lib, "kci") != 0 && strcmp(o->lib, "kci-engine") != 0) return 0;
    return 1;
}

static uint8_t *alloc64(size_t n) { uint8_t *p = aligned_alloc(64, (n + 63) / 64 * 64); if (!p) { perror("alloc"); exit(1); } memset(p, 0, n); return p; }

static void ctx_init(ctx_t *c, const op_t *o)
{
    memset(c, 0, sizeof *c);
    o->init(c, o);
    if (o->dec) {
        c->ct = alloc64(MAXLEN + 64);
        for (int si = (int)NSIZES - 1; si >= 0; si--)   /* ciphertext of a prefix = prefix of the ciphertext */
            if (o->enc_for_dec(c, c->ct, SIZES[si], si) != 0) { fprintf(stderr, "encrypt for %s failed\n", o->name); exit(1); }
    }
}

/* ------------------------------------------------------------------ env */
static void cpu_model(char *buf, size_t n)
{
    FILE *f = fopen("/proc/cpuinfo", "r"); char line[512]; snprintf(buf, n, "?");
    if (!f) return;
    while (fgets(line, sizeof line, f)) if (!strncmp(line, "model name", 10)) { char *p = strchr(line, ':'); if (p) { snprintf(buf, n, "%s", p + 2); buf[strcspn(buf, "\n")] = 0; } break; }
    fclose(f);
}
static void print_env(const char *pfx)
{
    char cpu[256]; cpu_model(cpu, sizeof cpu);
    printf("%scpu,%s\n", pfx, cpu);
    printf("%scompiler,%s\n", pfx, __VERSION__);
    printf("%scflags,%s\n", pfx, KCI_PERF_CFLAGS);
    printf("%skci_impl,%s\n", pfx, kci_impl());
    printf("%sopenssl,%s\n", pfx, O.ok ? O.version(0) : "not loaded");
    printf("%slibsodium,%s%s\n", pfx, S.ok ? S.version() : "not loaded", S.ok ? (S.aes ? " (aes-gcm available)" : " (no aes-gcm)") : "");
    printf("%stsc_ghz,%.4f\n", pfx, tsc_ghz());
    printf("%score_ghz,%.4f\n", pfx, core_ghz());
}

/* ------------------------------------------------------------------ check */
static int check_all(void)
{
    int bad = 0;
    uint8_t *a = alloc64(MAXLEN + 64), *b = alloc64(MAXLEN + 64);
    /* 1. KCI-20 known answer (spec 11): key 00..1f, nonce 000000090000004a00000000, counter 1 */
    static const char *kat = "b18642e2f33a05b3c62687aa24f1c7c2963df3dc16ac3decea789bdc74de883c4eb58470baa1d08fdd5df38cad19a9bab15590231f180337c7f66197ce1e1d6e";
    uint8_t key[32], nonce[12] = { 0,0,0,9, 0,0,0,0x4a, 0,0,0,0 }, blk[64]; char hex[129];
    for (int i = 0; i < 32; i++) key[i] = (uint8_t)i;
    kci_key k; kci_key_setup(&k, key); kci_block(blk, &k, 1, nonce);
    for (int i = 0; i < 64; i++) sprintf(hex + 2 * i, "%02x", blk[i]);
    printf("check,kci20_kat,%s\n", strcmp(hex, kat) ? (bad++, "FAIL") : "ok");
    /* 2. every encrypt op: same family => same ciphertext and tag; every decrypt op recovers IN */
    static ctx_t cx[NOPS];
    for (size_t i = 0; i < NOPS; i++) if (op_in_build(&OPS[i])) ctx_init(&cx[i], &OPS[i]);
    for (size_t si = 0; si < NSIZES; si++) {
        size_t len = SIZES[si];
        for (size_t i = 0; i < NOPS; i++) {
            if (!op_in_build(&OPS[i]) || !strcmp(OPS[i].name, "hash")) continue;
            ctx_t *ci = &cx[i];
            memset(a, 0, len);
            if (OPS[i].run(ci, a, len, (int)si) != 0) { printf("check,%s/%s/%s,%zu,RUN-FAIL\n", OPS[i].lib, OPS[i].family, OPS[i].name, len); bad++; continue; }
            if (OPS[i].dec) {
                int same = memcmp(a, IN, len) == 0;
                if (!same) bad++;
                if (si == NSIZES - 1 || si == 0) printf("check,%s/%s/%s,%zu,%s\n", OPS[i].lib, OPS[i].family, OPS[i].name, len, same ? "roundtrip ok" : "FAIL");
                /* a flipped tag must be rejected */
                ci->tags[si][0] ^= 1;
                if (OPS[i].run(ci, a, len, (int)si) == 0) { printf("check,%s/%s/%s,%zu,FORGERY ACCEPTED\n", OPS[i].lib, OPS[i].family, OPS[i].name, len); bad++; }
                ci->tags[si][0] ^= 1;
                continue;
            }
            for (size_t j = i + 1; j < NOPS; j++) {
                if (!op_in_build(&OPS[j]) || strcmp(OPS[j].family, OPS[i].family) || strcmp(OPS[j].name, OPS[i].name)) continue;
                ctx_t *cj = &cx[j];
                memset(b, 0, len);
                OPS[j].run(cj, b, len, (int)si);
                int same = memcmp(a, b, len) == 0 && (strcmp(OPS[i].name, "aead-enc") || memcmp(ci->tags[si], cj->tags[si], 16) == 0);
                if (!same) bad++;
                if (si == NSIZES - 1 || si == 0 || !same)
                    printf("check,%s=%s,%s/%s,%zu,%s\n", OPS[i].lib, OPS[j].lib, OPS[i].family, OPS[i].name, len, same ? "identical" : "DIFFERENT");
            }
        }
    }
    /* 3. SHA-256 KCI vs OpenSSL */
    if (O.ok) for (size_t si = 0; si < NSIZES; si++) {
        uint8_t h1[32], h2[32]; unsigned n;
        kci_sha256(h1, IN, SIZES[si]); O.digest(IN, SIZES[si], h2, &n, O.sha256(), NULL);
        if (memcmp(h1, h2, 32)) { printf("check,sha256,%zu,DIFFERENT\n", SIZES[si]); bad++; }
    }
    /* 4. PBKDF2 KCI vs OpenSSL (1000 iterations) */
    if (O.ok) {
        uint8_t k1[32], k2[32], salt[16] = { 7 };
        kci_pbkdf2_hmac_sha256(k1, 32, (const uint8_t *)"password", 8, salt, 16, 1000);
        O.pbkdf2("password", 8, salt, 16, 1000, O.sha256(), 32, k2);
        printf("check,pbkdf2,kci=openssl,%s\n", memcmp(k1, k2, 32) ? (bad++, "DIFFERENT") : "identical");
    }
    printf("check,total_failures,%d\n", bad);
    return bad ? 1 : 0;
}

/* ------------------------------------------------------------------ speed */
static volatile uint8_t SINK;

typedef struct { int op; int si; uint32_t iters; } cell_t;

static double run_batch(ctx_t *c, const op_t *o, uint8_t *out, int si, uint32_t iters, uint64_t *ticks)
{
    size_t len = SIZES[si];
    double t0 = now_ns(); uint64_t c0 = tsc();
    for (uint32_t i = 0; i < iters; i++) {
        if (o->run(c, out, len, si) != 0) { fprintf(stderr, "op failed\n"); exit(1); }
        SINK ^= out[len - 1];
    }
    uint64_t c1 = tsc(); double t1 = now_ns();
    *ticks = c1 - c0;
    return t1 - t0;
}

static int cmd_speed(int run, int rounds, double target_ms)
{
    static ctx_t ctx[NOPS];
    uint8_t *out = alloc64(MAXLEN + 64);
    cell_t cells[NOPS * NSIZES]; int nc = 0;
    for (size_t i = 0; i < NOPS; i++) {
        if (!op_in_build(&OPS[i])) continue;
        ctx_init(&ctx[i], &OPS[i]);
        for (size_t si = 0; si < NSIZES; si++) cells[nc++] = (cell_t){ (int)i, (int)si, 1 };
    }
    print_env("env,");
    /* warm-up + calibration: iterations per batch so a batch takes >= target_ms */
    double t0 = now_ns(); while (now_ns() - t0 < 1e9) SINK ^= (uint8_t)rnd();
    for (int i = 0; i < nc; i++) {
        const op_t *o = &OPS[cells[i].op]; uint64_t tk;
        uint32_t it = 1;
        for (;;) {
            double t = run_batch(&ctx[cells[i].op], o, out, cells[i].si, it, &tk);
            if (t >= target_ms * 1e6 || it >= (1u << 26)) { cells[i].iters = it; break; }
            double f = t > 0 ? target_ms * 1e6 / t * 1.2 : 10;
            it = (uint32_t)(it * (f > 10 ? 10 : (f < 1.5 ? 1.5 : f))) + 1;
        }
    }
    printf("columns,sample,run,round,impl,lib,family,op,size,iters,ns_per_msg,tsc_per_msg,core_ghz\n");
    rnd_seed(0x5EEDu + (uint64_t)run * 7919u);
    for (int r = 0; r < rounds; r++) {
        for (int i = nc - 1; i > 0; i--) { int j = (int)(rnd() % (uint64_t)(i + 1)); cell_t t = cells[i]; cells[i] = cells[j]; cells[j] = t; }
        double g = core_ghz();
        for (int i = 0; i < nc; i++) {
            const op_t *o = &OPS[cells[i].op]; uint64_t tk;
            double t = run_batch(&ctx[cells[i].op], o, out, cells[i].si, cells[i].iters, &tk);
            printf("sample,%d,%d,%s,%s,%s,%s,%zu,%u,%.3f,%.3f,%.4f\n", run, r, kci_impl(), o->lib, o->family, o->name,
                   SIZES[cells[i].si], cells[i].iters, t / cells[i].iters, (double)tk / cells[i].iters, g);
        }
        fflush(stdout);
    }
    return 0;
}

/* ------------------------------------------------------------------ kdf */
static int cmd_kdf(int run, int reps)
{
    print_env("env,");
    printf("columns,kdf,run,rep,impl,lib,iterations,seconds\n");
    uint8_t key[32], salt[16] = { 3 };
    rnd_seed(0xD0Fu + (uint64_t)run);
    for (int r = 0; r < reps; r++) {
        int first = (int)(rnd() & 1);
        for (int k = 0; k < 2; k++) {
            int which = k ^ first;
            if (which == 1 && !O.ok) continue;
            double t0 = now_ns();
            if (which == 0) kci_kdf_password(key, (const uint8_t *)"password", 8, salt, 16, KCI_KDF_DEFAULT_ITERATIONS);
            else O.pbkdf2("password", 8, salt, 16, (int)KCI_KDF_DEFAULT_ITERATIONS, O.sha256(), 32, key);
            double t = (now_ns() - t0) / 1e9;
            printf("kdf,%d,%d,%s,%s,%u,%.6f\n", run, r, kci_impl(), which ? "openssl" : "kci", KCI_KDF_DEFAULT_ITERATIONS, t);
            SINK ^= key[0];
        }
        fflush(stdout);
    }
    return 0;
}

/* ------------------------------------------------------------------ threads */
typedef struct { int op; double secs; pthread_barrier_t *bar; double bytes; double elapsed; } th_t;
#define TH_LEN ((size_t)1 << 20)
static void *th_main(void *arg)
{
    th_t *t = arg; ctx_t *c = aligned_alloc(64, sizeof *c); const op_t *o = &OPS[t->op];
    ctx_init(c, o);
    uint8_t *out = alloc64(TH_LEN + 64);
    int si = 8;   /* SIZES[8] = 1 MiB */
    pthread_barrier_wait(t->bar);
    double t0 = now_ns(), n = 0;
    do { o->run(c, out, TH_LEN, si); SINK ^= out[0]; n += 1; } while (now_ns() - t0 < t->secs * 1e9);
    t->elapsed = (now_ns() - t0) / 1e9; t->bytes = n * (double)TH_LEN;
    free(out); if (c->oe) { O.ctx_free(c->oe); O.ctx_free(c->od); } free(c->aes_state); free(c);
    return NULL;
}
static int cmd_threads(int run, int reps, double secs)
{
    print_env("env,");
    printf("columns,threads,run,rep,impl,lib,family,op,nthreads,MBps_total\n");
    int sel[NOPS], ns = 0;
    for (size_t i = 0; i < NOPS; i++)
        if (op_in_build(&OPS[i]) && !strcmp(OPS[i].name, "aead-enc") && strcmp(OPS[i].lib, "kci-engine")) sel[ns++] = (int)i;
    static const int TN[] = { 1, 2, 4, 8 };
    int jobs[NOPS * 4][2], nj = 0;
    for (int i = 0; i < ns; i++) for (int t = 0; t < 4; t++) { jobs[nj][0] = sel[i]; jobs[nj][1] = TN[t]; nj++; }
    rnd_seed(0x7E4Du + (uint64_t)run);
    for (int r = 0; r < reps; r++) {
        for (int i = nj - 1; i > 0; i--) { int j = (int)(rnd() % (uint64_t)(i + 1)); int a = jobs[i][0], b = jobs[i][1]; jobs[i][0] = jobs[j][0]; jobs[i][1] = jobs[j][1]; jobs[j][0] = a; jobs[j][1] = b; }
        for (int j = 0; j < nj; j++) {
            int n = jobs[j][1]; pthread_t tid[8]; th_t th[8]; pthread_barrier_t bar;
            pthread_barrier_init(&bar, NULL, (unsigned)n);
            for (int k = 0; k < n; k++) { th[k] = (th_t){ jobs[j][0], secs, &bar, 0, 0 }; pthread_create(&tid[k], NULL, th_main, &th[k]); }
            double tot = 0;
            for (int k = 0; k < n; k++) { pthread_join(tid[k], NULL); tot += th[k].bytes / th[k].elapsed; }
            pthread_barrier_destroy(&bar);
            const op_t *o = &OPS[jobs[j][0]];
            printf("threads,%d,%d,%s,%s,%s,%s,%d,%.1f\n", run, r, kci_impl(), o->lib, o->family, o->name, n, tot / 1e6);
            fflush(stdout);
        }
    }
    return 0;
}

/* ------------------------------------------------------------------ constant time (dudect-style) */
/* Welch's t-test between two classes of timings (Reparaz, Balasch, Verbauwhede, "Dude, is my code constant time?", DATE 2017).
 * Class 0 = fixed input, class 1 = random input, chosen at random per measurement; inputs are prepared before timing and
 * laid out identically for both classes (so cache state does not differ by class). Statistics are computed on the raw
 * timings and after cropping above several percentiles (estimated on the first chunk), as dudect does. |t| > 4.5 is the
 * conventional "leak likely" threshold; dudect treats |t| > 10 as definite. */
#define NCROP 7
static const double CROP_P[NCROP] = { 1.0, 0.999, 0.99, 0.95, 0.90, 0.75, 0.50 };
typedef struct { double n[2], mean[2], m2[2]; } welch_t;
static void w_add(welch_t *w, int cls, double x) { w->n[cls] += 1; double d = x - w->mean[cls]; w->mean[cls] += d / w->n[cls]; w->m2[cls] += d * (x - w->mean[cls]); }
static double w_t(const welch_t *w)
{
    if (w->n[0] < 2 || w->n[1] < 2) return 0;
    double v0 = w->m2[0] / (w->n[0] - 1), v1 = w->m2[1] / (w->n[1] - 1);
    return (w->mean[0] - w->mean[1]) / sqrt(v0 / w->n[0] + v1 / w->n[1]);
}
static int cmp_u64(const void *a, const void *b) { uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b; return x < y ? -1 : x > y; }

typedef int (*memcmp_fn)(const void *, const void *, size_t);
static memcmp_fn volatile plain_memcmp = memcmp;

static int cmd_ct(const char *target, long total)
{
    enum { CHUNK = 100000 };
    const size_t CMPN = 4096;
    int tgt = !strcmp(target, "keysetup") ? 0 : !strcmp(target, "block") ? 1 : !strcmp(target, "stream512") ? 2 :
              !strcmp(target, "aead64") ? 3 : !strcmp(target, "ctmemcmp") ? 4 : !strcmp(target, "memcmp") ? 5 :
              !strcmp(target, "aead1k") ? 6 : !strcmp(target, "poly1k") ? 7 : !strcmp(target, "aead1500") ? 8 : -1;
    if (tgt < 0) { fprintf(stderr, "targets: keysetup block stream512 aead64 ctmemcmp memcmp aead1k poly1k aead1500\n"); return 2; }
    print_env("env,");
    uint8_t *cls = malloc(CHUNK);
    uint8_t (*keys)[32] = malloc((size_t)CHUNK * 32);
    kci_key *xk = ((tgt >= 1 && tgt <= 3) || tgt == 6 || tgt == 8) ? aligned_alloc(64, (size_t)CHUNK * sizeof(kci_key)) : NULL;
    uint8_t *cmpb = (tgt == 4 || tgt == 5) ? alloc64((size_t)CHUNK * 64) : NULL;   /* first 64 bytes of each comparison's second buffer */
    uint8_t *ref = alloc64(CMPN), *other = alloc64(CMPN), *buf = alloc64(4096), out[64], tag[16];
    uint64_t *dt = malloc((size_t)CHUNK * sizeof(uint64_t)), *sorted = malloc((size_t)CHUNK * sizeof(uint64_t));
    uint8_t fixed_key[32] = { 0 };
    welch_t w[NCROP]; memset(w, 0, sizeof w);
    double thr[NCROP];
    rnd_seed(0xC7u);
    rnd_bytes(ref, CMPN);
    long done = 0; int chunk_no = 0;
    while (done < total) {
        for (int i = 0; i < CHUNK; i++) {
            cls[i] = (uint8_t)(rnd() & 1);
            if (cls[i] == 0) memcpy(keys[i], fixed_key, 32); else rnd_bytes(keys[i], 32);
            if (xk) kci_key_setup(&xk[i], keys[i]);
            if (cmpb) { if (cls[i] == 0) memcpy(cmpb + (size_t)i * 64, ref, 64); else rnd_bytes(cmpb + (size_t)i * 64, 64); }
        }
        memcpy(other, ref, CMPN);
        for (int i = 0; i < CHUNK; i++) {
            uint64_t t0, t1; kci_key k; kci_stream s;
            switch (tgt) {
            case 0: t0 = tsc(); kci_key_setup(&k, keys[i]); t1 = tsc(); SINK ^= k.rot[0][1]; break;
            case 1: t0 = tsc(); kci_block(out, &xk[i], 1, NONCE); t1 = tsc(); SINK ^= out[0]; break;
            case 2: t0 = tsc(); kci_stream_init(&s, &xk[i], NONCE, 1); kci_stream_xor(&s, buf, buf, 512); t1 = tsc(); SINK ^= buf[0]; break;
            case 3: t0 = tsc(); kci_aead_encrypt(buf, tag, buf, 64, NULL, 0, &xk[i], NONCE); t1 = tsc(); SINK ^= tag[0]; break;
            case 4: memcpy(other, cmpb + (size_t)i * 64, 64); t0 = tsc(); SINK ^= (uint8_t)kci_ct_memcmp(ref, other, CMPN); t1 = tsc(); break;
            case 5: memcpy(other, cmpb + (size_t)i * 64, 64); t0 = tsc(); SINK ^= (uint8_t)plain_memcmp(ref, other, CMPN); t1 = tsc(); break;
            /* 1 KiB: the MAC takes the AVX2 Poly1305 path where available; poly1k gives the key straight to Poly1305 */
            case 6: t0 = tsc(); kci_aead_encrypt(buf, tag, buf, 1024, NULL, 0, &xk[i], NONCE); t1 = tsc(); SINK ^= tag[0]; break;
            /* 1500 B: 2 whole AVX2 groups + a partial group (476 bytes) through the AVX2 tail path where available */
            case 8: t0 = tsc(); kci_aead_encrypt(buf, tag, buf, 1500, NULL, 0, &xk[i], NONCE); t1 = tsc(); SINK ^= tag[0]; break;
            default: t0 = tsc(); kci_poly1305(tag, buf, 1024, keys[i]); t1 = tsc(); SINK ^= tag[0]; break;
            }
            dt[i] = t1 - t0;
        }
        if (chunk_no == 0) {   /* first chunk: warm-up, used only to set the crop thresholds */
            memcpy(sorted, dt, (size_t)CHUNK * sizeof(uint64_t)); qsort(sorted, CHUNK, sizeof(uint64_t), cmp_u64);
            for (int c = 0; c < NCROP; c++) thr[c] = CROP_P[c] >= 1.0 ? 1e300 : (double)sorted[(size_t)(CROP_P[c] * (CHUNK - 1))];
        } else {
            for (int i = 0; i < CHUNK; i++) for (int c = 0; c < NCROP; c++) if ((double)dt[i] <= thr[c]) w_add(&w[c], cls[i], (double)dt[i]);
            done += CHUNK;
        }
        chunk_no++;
    }
    printf("columns,ct,target,impl,crop_percentile,n_fixed,n_random,mean_fixed_tsc,mean_random_tsc,t\n");
    for (int c = 0; c < NCROP; c++)
        printf("ct,%s,%s,%.3f,%.0f,%.0f,%.2f,%.2f,%.3f\n", target, kci_impl(), CROP_P[c], w[c].n[0], w[c].n[1], w[c].mean[0], w[c].mean[1], w_t(&w[c]));
    return 0;
}

/* ------------------------------------------------------------------ component breakdown (A1/A2, 2026-12-08) */
/* Median core cycles of each library component, measured in interleaved rounds (every component once per round, order
 * rotated) so clock drift hits all of them alike. Core cycles = TSC ticks x core_ghz / tsc_ghz (turbo-aware).
 * stream sizes 512..8192 in 512 steps give a linear fit: intercept = fixed cost per kci_stream_xor call (SIMD schedule
 * build + wipe), slope = cycles per byte in the 8-block loop. */
typedef struct { const char *name; size_t size; int kind; } bd_t;
enum { BD_KEYSETUP, BD_BLOCK, BD_AEADINIT, BD_STREAM, BD_POLY, BD_AEAD, BD_CTCMP, BD_SHA };
static const bd_t BD[] = {
    { "key_setup", 0, BD_KEYSETUP }, { "block_scalar", 64, BD_BLOCK }, { "aead_init", 0, BD_AEADINIT },
    { "ct_memcmp", 16, BD_CTCMP }, { "sha256", 64, BD_SHA },
    { "stream", 64, BD_STREAM }, { "stream", 256, BD_STREAM }, { "stream", 448, BD_STREAM },
    { "stream", 512, BD_STREAM }, { "stream", 1024, BD_STREAM }, { "stream", 1536, BD_STREAM }, { "stream", 2048, BD_STREAM },
    { "stream", 2560, BD_STREAM }, { "stream", 3072, BD_STREAM }, { "stream", 4096, BD_STREAM }, { "stream", 8192, BD_STREAM },
    { "stream", 1500, BD_STREAM }, { "stream", 65536, BD_STREAM },
    { "poly1305", 16, BD_POLY }, { "poly1305", 64, BD_POLY }, { "poly1305", 256, BD_POLY }, { "poly1305", 1024, BD_POLY },
    { "poly1305", 1500, BD_POLY }, { "poly1305", 65536, BD_POLY },
    { "aead_enc", 16, BD_AEAD }, { "aead_enc", 64, BD_AEAD }, { "aead_enc", 256, BD_AEAD }, { "aead_enc", 1024, BD_AEAD },
    { "aead_enc", 1500, BD_AEAD }, { "aead_enc", 65536, BD_AEAD },
};
#define NBD (sizeof BD / sizeof BD[0])

static int cmd_breakdown(int rounds)
{
    print_env("env,");
    const double scale = core_ghz() / tsc_ghz();
    uint64_t (*t)[NBD] = malloc((size_t)rounds * sizeof *t);
    uint8_t *buf = alloc64(65536 + 64), tag[16], out[64];
    kci_key k; kci_key_setup(&k, KEY);
    for (int r = -50; r < rounds; r++) {                     /* 50 warm-up rounds */
        for (size_t jj = 0; jj < NBD; jj++) {
            const size_t j = (jj + (size_t)(r < 0 ? 0 : r)) % NBD;
            const bd_t *b = &BD[j];
            uint64_t t0 = 0, t1 = 0; kci_key k2; kci_stream s; kci_aead_ctx a;
            switch (b->kind) {
            case BD_KEYSETUP: t0 = tsc(); kci_key_setup(&k2, KEY); t1 = tsc(); SINK ^= k2.rot[3][1]; break;
            case BD_BLOCK:    t0 = tsc(); kci_block(out, &k, 1, NONCE); t1 = tsc(); SINK ^= out[0]; break;
            case BD_AEADINIT: t0 = tsc(); kci_aead_init(&a, &k, NONCE, NULL, 0); t1 = tsc(); SINK ^= ((uint8_t *)&a)[100]; break;
            case BD_CTCMP:    t0 = tsc(); SINK ^= (uint8_t)kci_ct_memcmp(IN, IN + 64, 16); t1 = tsc(); break;
            case BD_SHA:      t0 = tsc(); kci_sha256(out, IN, 64); t1 = tsc(); SINK ^= out[0]; break;
            case BD_STREAM:   kci_raw_init(&s, &k, NONCE); t0 = tsc(); kci_stream_xor(&s, buf, IN, b->size); t1 = tsc(); SINK ^= buf[0]; break;
            case BD_POLY:     t0 = tsc(); kci_poly1305(tag, IN, b->size, KEY); t1 = tsc(); SINK ^= tag[0]; break;
            default:          t0 = tsc(); kci_aead_encrypt(buf, tag, IN, b->size, NULL, 0, &k, NONCE); t1 = tsc(); SINK ^= tag[0]; break;
            }
            if (r >= 0) t[r][j] = t1 - t0;
        }
    }
    printf("columns,bd,impl,component,size,median_cycles,cycles_per_byte\n");
    uint64_t *col = malloc((size_t)rounds * sizeof *col);
    double fx[16], fy[16]; int nf = 0;
    for (size_t j = 0; j < NBD; j++) {
        for (int r = 0; r < rounds; r++) col[r] = t[r][j];
        qsort(col, (size_t)rounds, sizeof *col, cmp_u64);
        const double med = (double)col[rounds / 2] * scale;
        printf("bd,%s,%s,%zu,%.0f,%.3f\n", kci_impl(), BD[j].name, BD[j].size, med, BD[j].size ? med / (double)BD[j].size : 0.0);
        if (BD[j].kind == BD_STREAM && BD[j].size >= 512 && BD[j].size <= 8192 && BD[j].size % 512 == 0) { fx[nf] = (double)BD[j].size; fy[nf] = med; nf++; }
    }
    double mx = 0, my = 0, sxy = 0, sxx = 0;
    for (int i = 0; i < nf; i++) { mx += fx[i]; my += fy[i]; } mx /= nf; my /= nf;
    for (int i = 0; i < nf; i++) { sxy += (fx[i] - mx) * (fy[i] - my); sxx += (fx[i] - mx) * (fx[i] - mx); }
    const double slope = sxy / sxx;
    printf("bdfit,%s,stream_512_8192,intercept_cycles,%.0f,slope_cpb,%.3f\n", kci_impl(), my - slope * mx, slope);
    free(t); free(col);
    return 0;
}

/* ------------------------------------------------------------------ main */
int main(int argc, char **argv)
{
    load_libs();
    IN = alloc64(MAXLEN + 64);
    rnd_seed(42); rnd_bytes(IN, MAXLEN);
    rnd_bytes(KEY, 32); rnd_bytes(NONCE, 12);
    IV16[0] = 1; memcpy(IV16 + 4, NONCE, 12);
    const char *m = argc > 1 ? argv[1] : "env";
    if (!strcmp(m, "env"))     { print_env(""); return 0; }
    if (!strcmp(m, "check"))   { print_env("env,"); return check_all(); }
    if (!strcmp(m, "speed") && argc == 5)   return cmd_speed(atoi(argv[2]), atoi(argv[3]), atof(argv[4]));
    if (!strcmp(m, "kdf") && argc == 4)     return cmd_kdf(atoi(argv[2]), atoi(argv[3]));
    if (!strcmp(m, "threads") && argc == 5) return cmd_threads(atoi(argv[2]), atoi(argv[3]), atof(argv[4]));
    if (!strcmp(m, "ct") && argc == 4)      return cmd_ct(argv[2], atol(argv[3]));
    if (!strcmp(m, "breakdown") && argc == 3) return cmd_breakdown(atoi(argv[2]));
    fprintf(stderr, "usage: kci_perf env | check | speed RUN ROUNDS MS | kdf RUN REPS | threads RUN REPS SECS | ct TARGET N | breakdown ROUNDS\n");
    return 2;
}
