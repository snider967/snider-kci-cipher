/* kci_compare: side-by-side measurements of KCI-20 against ChaCha20 (and AES-128-CTR for the statistics) for the evaluation
 * report (docs/). Every result line is "key value ..." so tools/analysis/compare_report.py can read it. Deterministic seeds.
 *
 *   kci_compare schedule  N M        key-chosen schedules: distinct decks among N keys, loop balance, schedule avalanche (M keys)
 *   kci_compare diffusion LOGN       avalanche per round, rounds 1..8: attacker-bit flips and key-bit flips
 *   kci_compare portability R LOGN   is a distinguisher found for one schedule still good for other keys?  (R rounds)
 *   kci_compare deckrec R D LOGN LOGT KEYS [P]   deck recovery: rank of the true picks P..P+D-1 from R-round output under one key
 *   kci_compare stats S BITS         statistical battery on S keystreams of BITS bits each, reduced and full rounds
 *   kci_compare tamper N             AEAD: flip every bit of ciphertext / tag / AAD / nonce, truncate, extend: none may verify
 *
 * The ChaCha20 baseline is the same core with ChaCha's rotations (16, 12, 8, 7), zero round constants and ChaCha's constants:
 * that is exactly ChaCha20 (the library's ChaCha mode is checked against RFC 8439 and OpenSSL in tests/test_kci.c), so both
 * ciphers run through identical code and only the schedule differs. AES-128-CTR comes from the system OpenSSL (dlopen).
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "analysis_common.h"
#include <dlfcn.h>

/* ---------------------------------------------------------------- p-values */
static double igamc(double a, double x);
static double igam(double a, double x)          /* regularized lower incomplete gamma P(a, x) */
{
    if (x <= 0) return 0.0;
    if (x > a + 1) return 1.0 - igamc(a, x);
    double sum = 1.0 / a, del = sum, ap = a;
    for (int n = 0; n < 10000; n++) { ap += 1; del *= x / ap; sum += del; if (fabs(del) < fabs(sum) * 1e-15) break; }
    return sum * exp(-x + a * log(x) - lgamma(a));
}
static double igamc(double a, double x)         /* Q(a, x) = 1 - P(a, x), continued fraction (Lentz) */
{
    if (x <= 0) return 1.0;
    if (x < a + 1) return 1.0 - igam(a, x);
    double b = x + 1 - a, c = 1.0 / 1e-300, d = 1.0 / b, h = d;
    for (int i = 1; i < 10000; i++) {
        const double an = -i * (i - a);
        b += 2; d = an * d + b; if (fabs(d) < 1e-300) d = 1e-300;
        c = b + an / c; if (fabs(c) < 1e-300) c = 1e-300;
        d = 1.0 / d; const double del = d * c; h *= del;
        if (fabs(del - 1.0) < 1e-15) break;
    }
    return exp(-x + a * log(x) - lgamma(a)) * h;
}
static double normal_cdf(double z) { return 0.5 * erfc(-z / sqrt(2.0)); }

/* ---------------------------------------------------------------- generators */
static uint64_t rng_seed(uint64_t a, uint64_t b) { uint64_t s = a * 0x9E3779B97F4A7C15ull ^ b; splitmix(&s); return s; }

static void key_from_rng(uint8_t key[32], uint64_t *rs)
{
    for (int i = 0; i < 32; i += 8) { uint64_t v = splitmix(rs); memcpy(key + i, &v, 8); }
}

/* the schedule of a real key (deck from the key setup), and its words in x[4..11] */
static void kci_sched_of_key(sched *S, const uint8_t key[32])
{
    uint8_t deck[KCI_ROUNDS];
    kci_shuffle_deck(deck, key);
    sched_from_deck(S, deck);
}

static int deck_of_key_packed(const uint8_t key[32], uint64_t *packed)
{
    uint8_t deck[KCI_ROUNDS];
    kci_shuffle_deck(deck, key);
    uint64_t p = 0;
    for (int r = 0; r < KCI_ROUNDS; r++) p |= (uint64_t)deck[r] << (3 * r);
    *packed = p;
    return 0;
}

/* AES-128-CTR via OpenSSL (optional) */
typedef void *(*ctx_new_f)(void);
typedef void (*ctx_free_f)(void *);
typedef const void *(*cipher_f)(void);
typedef int (*init_f)(void *, const void *, void *, const uint8_t *, const uint8_t *);
typedef int (*upd_f)(void *, uint8_t *, int *, const uint8_t *, int);
static struct { ctx_new_f ctx_new; ctx_free_f ctx_free; cipher_f ctr; init_f init; upd_f upd; int ok; } O;
static void load_openssl(void)
{
    void *c = dlopen("libcrypto.so.3", RTLD_NOW);
    if (!c) return;
    *(void **)&O.ctx_new = dlsym(c, "EVP_CIPHER_CTX_new");
    *(void **)&O.ctx_free = dlsym(c, "EVP_CIPHER_CTX_free");
    *(void **)&O.ctr = dlsym(c, "EVP_aes_128_ctr");
    *(void **)&O.init = dlsym(c, "EVP_EncryptInit_ex");
    *(void **)&O.upd = dlsym(c, "EVP_EncryptUpdate");
    O.ok = O.ctx_new && O.ctx_free && O.ctr && O.init && O.upd;
}

enum { G_KCI, G_CHACHA, G_AES, G_LCG };
static const char *gname[] = { "kci", "chacha", "aes128ctr", "lcg-control" };

/* nbytes of keystream from generator g with `rounds` rounds (KCI/ChaCha: counter mode with feed-forward, as the real cipher) */
static void keystream(uint8_t *out, size_t nbytes, int g, int rounds, uint64_t seed)
{
    uint64_t rs = seed;
    uint8_t key[32];
    key_from_rng(key, &rs);
    if (g == G_AES) {
        uint8_t iv[16] = {0};
        uint64_t v = splitmix(&rs); memcpy(iv, &v, 8);
        void *ctx = O.ctx_new();
        O.init(ctx, O.ctr(), NULL, key, iv);
        memset(out, 0, nbytes);
        for (size_t off = 0; off < nbytes; off += 1 << 20) {
            int n = (int)((nbytes - off) < (1u << 20) ? (nbytes - off) : (1u << 20)), outl = 0;
            O.upd(ctx, out + off, &outl, out + off, n);
        }
        O.ctx_free(ctx);
        return;
    }
    if (g == G_LCG) {                                   /* positive control: a 64-bit LCG, low 32 bits (short-period low bits: known to fail) */
        uint64_t s = splitmix(&rs);
        for (size_t i = 0; i < nbytes; i += 4) { s = s * 6364136223846793005ull + 1442695040888963407ull; uint32_t w = (uint32_t)s;
            memcpy(out + i, &w, (nbytes - i) < 4 ? nbytes - i : 4); }
        return;
    }
    sched S;
    if (g == G_KCI) kci_sched_of_key(&S, key); else sched_chacha(&S);
    uint32_t in[16], w[16];
    memcpy(in, S.c, sizeof S.c);
    for (int i = 0; i < 8; i++) memcpy(&in[4 + i], key + 4 * i, 4);
    uint64_t nv = splitmix(&rs);
    in[13] = (uint32_t)nv; in[14] = (uint32_t)(nv >> 32); in[15] = (uint32_t)splitmix(&rs);
    for (size_t off = 0, ctr = 1; off < nbytes; off += 64, ctr++) {
        in[12] = (uint32_t)ctr;
        kci_core(w, in, (const uint8_t (*)[4])S.rot, S.rc, rounds);
        memcpy(out + off, w, (nbytes - off) < 64 ? nbytes - off : 64);
    }
}

/* ---------------------------------------------------------------- 1. schedule */
static int cmp_u64(const void *a, const void *b) { uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b; return x < y ? -1 : x > y; }

static void cmd_schedule(long n, long m)
{
    uint64_t *d = malloc((size_t)n * sizeof *d);
    long cnt[KCI_ROUNDS][KCI_LOOPS] = {{0}};
    uint64_t rs = 0x5c4ed01e;
    for (long i = 0; i < n; i++) {
        uint8_t key[32]; key_from_rng(key, &rs);
        deck_of_key_packed(key, &d[i]);
        for (int r = 0; r < KCI_ROUNDS; r++) cnt[r][(d[i] >> (3 * r)) & 7]++;
    }
    qsort(d, (size_t)n, sizeof *d, cmp_u64);
    long distinct = n > 0;
    for (long i = 1; i < n; i++) distinct += d[i] != d[i - 1];
    double chi = 0, e = (double)n / KCI_LOOPS;
    for (int r = 0; r < KCI_ROUNDS; r++) for (int j = 0; j < KCI_LOOPS; j++) chi += (cnt[r][j] - e) * (cnt[r][j] - e) / e;
    printf("schedule.space_log2 60\n");
    printf("schedule.keys %ld\n", n);
    printf("schedule.distinct %ld\n", distinct);
    printf("schedule.loop_balance_chi2 %.2f df %d p %.4f\n", chi, KCI_ROUNDS * (KCI_LOOPS - 1), igamc(KCI_ROUNDS * (KCI_LOOPS - 1) / 2.0, chi / 2.0));
    /* avalanche: flip each key bit, how many of the 20 rounds change loop */
    double sum = 0, sum2 = 0; int minch = KCI_ROUNDS, maxch = 0; long flips = 0;
    long hist[KCI_ROUNDS + 1] = {0};
    for (long i = 0; i < m; i++) {
        uint8_t key[32]; key_from_rng(key, &rs);
        uint64_t p0; deck_of_key_packed(key, &p0);
        for (int b = 0; b < 256; b++) {
            key[b / 8] ^= (uint8_t)(1u << (b % 8));
            uint64_t p1; deck_of_key_packed(key, &p1);
            key[b / 8] ^= (uint8_t)(1u << (b % 8));
            int ch = 0;
            for (int r = 0; r < KCI_ROUNDS; r++) ch += ((p0 >> (3 * r)) & 7) != ((p1 >> (3 * r)) & 7);
            sum += ch; sum2 += (double)ch * ch; flips++; hist[ch]++;
            if (ch < minch) minch = ch;
            if (ch > maxch) maxch = ch;
        }
    }
    const double mean = sum / (double)flips;
    printf("schedule.avalanche_flips %ld\n", flips);
    printf("schedule.avalanche_mean_rounds_changed %.3f of %d (independent: %.3f)\n", mean, KCI_ROUNDS, KCI_ROUNDS * 7.0 / 8.0);
    printf("schedule.avalanche_sd %.3f min %d max %d\n", sqrt(sum2 / (double)flips - mean * mean), minch, maxch);
    printf("schedule.avalanche_hist");
    for (int c = 0; c <= KCI_ROUNDS; c++) printf(" %ld", hist[c]);
    printf("\n");
    free(d);
}

/* ---------------------------------------------------------------- 2. diffusion per round */
/* For each input bit (16 attacker bits in the counter/nonce words, 16 key bits), N samples of random keys: mean output Hamming
 * distance (fraction of 512 bits that flip) and the worst output-bit bias max |eps|. KCI samples get each key's own deck. */
static void diffusion_one(int g, int rounds, int keybits, int logn, double *mean_hd, double *max_eps, int *n_sig)
{
    const long n = 1L << logn;
    const double thresh = 6.0 / sqrt((double)n);
    double hd_total = 0, best = 0; int sig = 0;
    #pragma omp parallel for schedule(dynamic, 1) reduction(+:hd_total, sig)
    for (int t = 0; t < 16; t++) {
        const int w = keybits ? 4 + t / 2 : 12 + t / 4;                 /* spread over the words */
        const int b = (t * 7 + 3) % 32;
        uint32_t cnt[NOUT];
        memset(cnt, 0, sizeof cnt);
        uint64_t rs = rng_seed(0xd1ff + (uint64_t)t, (uint64_t)(g * 100 + rounds * 2 + keybits));
        long hd = 0;
        for (long i = 0; i < n; i++) {
            uint8_t key[32]; key_from_rng(key, &rs);
            uint32_t x[16], x2[16], y[16], y2[16];
            sched S, S2;
            if (g == G_KCI) kci_sched_of_key(&S, key); else sched_chacha(&S);
            memcpy(x, S.c, sizeof S.c);
            for (int j = 0; j < 8; j++) memcpy(&x[4 + j], key + 4 * j, 4);
            for (int j = 12; j < 16; j++) x[j] = (uint32_t)splitmix(&rs);
            memcpy(x2, x, sizeof x);
            x2[w] ^= 1u << b;
            S2 = S;
            if (keybits && g == G_KCI) {                                 /* a key bit also re-deals the deck */
                uint8_t key2[32]; memcpy(key2, key, 32);
                key2[4 * (w - 4) + b / 8] ^= (uint8_t)(1u << (b % 8));
                kci_sched_of_key(&S2, key2);
            }
            perm(y, x, &S, rounds);
            perm(y2, x2, &S2, rounds);
            for (int j = 0; j < 16; j++) {
                uint32_t d = y[j] ^ y2[j];
                hd += __builtin_popcount(d);
                while (d) { cnt[32 * j + __builtin_ctz(d)]++; d &= d - 1; }
            }
        }
        double tb = 0; int ts = 0;
        for (int o = 0; o < NOUT; o++) {
            const double e = fabs(2.0 * (double)cnt[o] / (double)n - 1.0);
            if (e > thresh) ts++;
            if (e > tb) tb = e;
        }
        hd_total += (double)hd / ((double)n * NOUT);
        sig += ts;
        #pragma omp critical
        { if (tb > best) best = tb; }
    }
    *mean_hd = hd_total / 16; *max_eps = best; *n_sig = sig;
}

static void cmd_diffusion(int logn)
{
    printf("diffusion.logn %d thresh %.5f pairs %d\n", logn, 6.0 / sqrt((double)(1L << logn)), 16 * NOUT);
    for (int keybits = 0; keybits <= 1; keybits++)
        for (int r = 1; r <= 8; r++)
            for (int g = G_KCI; g <= G_CHACHA; g++) {
                double hd, eps; int sig;
                diffusion_one(g, r, keybits, logn, &hd, &eps, &sig);
                printf("diffusion %s %s r %d mean_flip %.5f max_eps %.5f biased_pairs %d\n",
                       gname[g], keybits ? "key" : "input", r, hd, eps, sig);
                fflush(stdout);
            }
}

/* ---------------------------------------------------------------- 3. distinguisher portability */
/* bias of one (input bit, output bit) pair at `rounds` rounds; S fixed, or (S == NULL) every sample uses its own key's deck */
static double pair_eps(const sched *S, int rounds, int in_bit, int out_bit, int logn, uint64_t seed)
{
    const long n = 1L << logn;
    long c = 0;
    uint64_t rs = seed;
    const int w = 12 + in_bit / 32, b = in_bit % 32;
    for (long i = 0; i < n; i++) {
        sched T;
        uint32_t x[16], x2[16], y[16], y2[16];
        uint8_t key[32]; key_from_rng(key, &rs);
        if (!S) kci_sched_of_key(&T, key);
        const sched *U = S ? S : &T;
        memcpy(x, U->c, sizeof U->c);
        for (int j = 0; j < 8; j++) memcpy(&x[4 + j], key + 4 * j, 4);
        for (int j = 12; j < 16; j++) x[j] = (uint32_t)splitmix(&rs);
        memcpy(x2, x, sizeof x);
        x2[w] ^= 1u << b;
        perm(y, x, U, rounds);
        perm(y2, x2, U, rounds);
        c += (y[out_bit / 32] ^ y2[out_bit / 32]) >> (out_bit % 32) & 1;
    }
    return 2.0 * (double)c / (double)n - 1.0;
}

/* best pair over all 128 attacker bits x 512 outputs when every sample has its own key's deck (the "universal" distinguisher) */
static result measure_universal(int rounds, int logn, uint64_t seed)
{
    const long n = 1L << logn;
    const double thresh = 6.0 / sqrt((double)n);
    result res = {0.0, -1, -1, 0};
    #pragma omp parallel for schedule(dynamic, 1)
    for (int t = 0; t < NIN; t++) {
        uint32_t cnt[NOUT];
        memset(cnt, 0, sizeof cnt);
        uint64_t rs = seed ^ (0x1000003ull * (uint64_t)(t + 1));
        const int w = 12 + t / 32, b = t % 32;
        for (long i = 0; i < n; i++) {
            sched S;
            uint32_t x[16], x2[16], y[16], y2[16];
            uint8_t key[32]; key_from_rng(key, &rs);
            kci_sched_of_key(&S, key);
            memcpy(x, S.c, sizeof S.c);
            for (int j = 0; j < 8; j++) memcpy(&x[4 + j], key + 4 * j, 4);
            for (int j = 12; j < 16; j++) x[j] = (uint32_t)splitmix(&rs);
            memcpy(x2, x, sizeof x);
            x2[w] ^= 1u << b;
            perm(y, x, &S, rounds);
            perm(y2, x2, &S, rounds);
            for (int j = 0; j < 16; j++) { uint32_t d = y[j] ^ y2[j]; while (d) { cnt[32 * j + __builtin_ctz(d)]++; d &= d - 1; } }
        }
        double best = 0.0; int bo = -1, sig = 0;
        for (int o = 0; o < NOUT; o++) {
            const double e = fabs(2.0 * (double)cnt[o] / (double)n - 1.0);
            if (e > thresh) sig++;
            if (e > best) { best = e; bo = o; }
        }
        #pragma omp critical
        { res.n_sig += sig; if (best > res.max_eps) { res.max_eps = best; res.in_bit = t; res.out_bit = bo; } }
    }
    return res;
}

static void cmd_portability(int rounds, int logn, int ndecks)
{
    int all[NIN];
    for (int i = 0; i < NIN; i++) all[i] = i;
    const double thresh = 6.0 / sqrt((double)(1L << logn));
    printf("portability.rounds %d logn %d thresh %.5f decks %d\n", rounds, logn, thresh, ndecks);
    sched C; sched_chacha(&C);
    result rc = measure(&C, rounds, logn, all, NIN, 0xc4ac4a);
    printf("portability chacha best_eps %.5f in %d out %d biased_pairs %d\n", rc.max_eps, rc.in_bit, rc.out_bit, rc.n_sig);
    /* the same ChaCha pair, re-measured with fresh keys: a fixed function, so it holds for every key */
    printf("portability chacha transfer_eps %.5f\n", fabs(pair_eps(&C, rounds, rc.in_bit, rc.out_bit, logn, 0x7a7a)));
    uint64_t rs = 0xdec4;
    double sum_best = 0, sum_tr = 0, max_best = 0, max_tr = 0; int sum_sig = 0;
    for (int d = 0; d < ndecks; d++) {
        uint8_t key[32]; key_from_rng(key, &rs);
        sched S; kci_sched_of_key(&S, key);
        result r = measure(&S, rounds, logn, all, NIN, 0x1234 + (uint64_t)d);
        const double tr = fabs(pair_eps(NULL, rounds, r.in_bit, r.out_bit, logn, 0x9999 + (uint64_t)d));
        printf("portability kci_deck %d best_eps %.5f in %d out %d biased_pairs %d transfer_eps %.5f\n",
               d, r.max_eps, r.in_bit, r.out_bit, r.n_sig, tr);
        fflush(stdout);
        sum_best += r.max_eps; sum_tr += tr; sum_sig += r.n_sig;
        if (r.max_eps > max_best) max_best = r.max_eps;
        if (tr > max_tr) max_tr = tr;
    }
    printf("portability kci_decks mean_best_eps %.5f max_best_eps %.5f mean_transfer_eps %.5f max_transfer_eps %.5f mean_biased_pairs %.1f\n",
           sum_best / ndecks, max_best, sum_tr / ndecks, max_tr, (double)sum_sig / ndecks);
    result ru = measure_universal(rounds, logn, 0x0517);
    printf("portability kci_universal best_eps %.5f in %d out %d biased_pairs %d\n", ru.max_eps, ru.in_bit, ru.out_bit, ru.n_sig);
}

/* ---------------------------------------------------------------- 3b. deck recovery (E-009) */
/* Can an attacker who sees R-round output under one unknown key recover the deck? At R rounds only the first R picks matter.
 * Attacker: chosen counter/nonce, output with feed-forward; uses the 256 output bits it can un-mask (words 0-3 and 12-15, whose
 * feed-forward input is public). Profile = eps for every (attacker bit, observable bit). Offline templates for each value of the
 * first D picks (random keys, later picks uniform, T pairs per bit); the target profile (one fixed key, N pairs per bit) is matched by
 * correlation, and the rank of the true D-pick prefix is reported. Later picks are drawn uniformly instead of from a key setup:
 * picks are uniform and independent (E8-1), and it keeps template building cheap. */
#define NOBS 256
static void dr_profile(float *eps, const sched *scheds, int R, int D, int P, int prefix, const uint8_t *fixed_key, int logn, uint64_t seed)
{
    const long n = 1L << logn;
    const int nfull = 1 << (3 * R), mask = ((1 << (3 * D)) - 1) << (3 * P);
    #pragma omp parallel for schedule(dynamic, 1)
    for (int t = 0; t < NIN; t++) {
        uint32_t cnt[NOBS];
        memset(cnt, 0, sizeof cnt);
        uint64_t rs = seed ^ (0x9e3779b1ull * (uint64_t)(t + 1));
        const int w = 12 + t / 32, b = t % 32;
        for (long i = 0; i < n; i++) {
            uint32_t x[16], x2[16], y[16], y2[16];
            const sched *S;
            if (fixed_key) {
                S = scheds;
                for (int j = 0; j < 8; j++) memcpy(&x[4 + j], fixed_key + 4 * j, 4);
            } else {
                const int other = mask == nfull - 1 ? 0 : (int)(splitmix(&rs) % (uint64_t)nfull) & ~mask;   /* other picks uniform */
                S = &scheds[other | prefix << (3 * P)];
                for (int j = 4; j < 12; j += 2) { uint64_t v = splitmix(&rs); x[j] = (uint32_t)v; x[j + 1] = (uint32_t)(v >> 32); }
            }
            memcpy(x, S->c, sizeof S->c);
            uint64_t v = splitmix(&rs);
            x[12] = (uint32_t)v; x[13] = (uint32_t)(v >> 32);
            v = splitmix(&rs);
            x[14] = (uint32_t)v; x[15] = (uint32_t)(v >> 32);
            memcpy(x2, x, sizeof x);
            x2[w] ^= 1u << b;
            perm(y, x, S, R);
            perm(y2, x2, S, R);
            for (int j = 0; j < 8; j++) {
                const int word = j < 4 ? j : j + 8;
                uint32_t d = y[word] ^ y2[word];
                while (d) { cnt[32 * j + __builtin_ctz(d)]++; d &= d - 1; }
            }
        }
        for (int o = 0; o < NOBS; o++) eps[t * NOBS + o] = (float)(2.0 * (double)cnt[o] / (double)n - 1.0);
    }
}

static void cmd_deckrec(int R, int D, int logn, int logt, int nkeys, int P)
{
    if (R < 1 || R > 5 || D < 1 || D > 3 || P < 0 || P + D > R) { fprintf(stderr, "deckrec: need 1 <= D <= 3, 0 <= P, P + D <= R <= 5\n"); exit(2); }
    const int ncand = 1 << (3 * D), nfull = 1 << (3 * R);
    printf("deckrec.first_pick %d\n", P);
    printf("deckrec.rounds %d prefix_picks %d candidates %d logn %d logt %d keys %d observable_bits %d\n", R, D, ncand, logn, logt, nkeys, NOBS);
    sched *scheds = malloc(sizeof *scheds * (size_t)nfull);         /* every R-pick prefix (later picks irrelevant at R rounds) */
    for (int p = 0; p < nfull; p++) {
        uint8_t deck[KCI_ROUNDS] = {0};
        for (int r = 0; r < R; r++) deck[r] = (uint8_t)(p >> (3 * r) & 7);
        sched_from_deck(&scheds[p], deck);
    }
    const size_t psz = (size_t)NIN * NOBS;
    float *tmpl = malloc(sizeof(float) * psz * (size_t)ncand), *tgt = malloc(sizeof(float) * psz);
    for (int c = 0; c < ncand; c++) dr_profile(tmpl + psz * (size_t)c, scheds, R, D, P, c, NULL, logt, 0x7e3b1a7e + (uint64_t)c);
    uint64_t rs = 0xdec4dec4;
    int top1 = 0, top1_l2 = 0; double sum_rank = 0, sum_margin = 0, sum_rank_l2 = 0;
    for (int k = 0; k < nkeys; k++) {
        uint8_t key[32], deck[KCI_ROUNDS];
        key_from_rng(key, &rs);
        kci_shuffle_deck(deck, key);
        int truth = 0;
        for (int r = 0; r < D; r++) truth |= deck[P + r] << (3 * r);
        sched S; sched_from_deck(&S, deck);
        dr_profile(tgt, &S, R, D, P, 0, key, logn, 0x5a5a0000 + (uint64_t)k);
        double best_other = -1e300, s_true = 0; int arg_other = -1;
        double *score = malloc(sizeof(double) * (size_t)ncand), *dist = malloc(sizeof(double) * (size_t)ncand);
        for (int c = 0; c < ncand; c++) {
            double s = 0, d2 = 0; const float *m = tmpl + psz * (size_t)c;
            for (size_t i = 0; i < psz; i++) { s += (double)tgt[i] * (double)m[i]; d2 += ((double)tgt[i] - m[i]) * ((double)tgt[i] - m[i]); }
            score[c] = s; dist[c] = d2;
            if (c == truth) s_true = s; else if (s > best_other) { best_other = s; arg_other = c; }
        }
        int rank = 1;
        int rank_l2 = 1;
        for (int c = 0; c < ncand; c++) if (c != truth && score[c] >= s_true) rank++;
        for (int c = 0; c < ncand; c++) if (c != truth && dist[c] <= dist[truth]) rank_l2++;
        free(score); free(dist);
        top1 += rank == 1; sum_rank += rank; sum_margin += s_true - best_other;
        top1_l2 += rank_l2 == 1; sum_rank_l2 += rank_l2;
        printf("deckrec key %d true_prefix %d rank %d score_true %.4f best_other %.4f (prefix %d) rank_l2 %d\n", k, truth, rank, s_true, best_other, arg_other, rank_l2);
        fflush(stdout);
    }
    printf("deckrec summary top1 %d of %d (%.1f %%) mean_rank %.2f random_mean_rank %.1f mean_margin %.4f\n",
           top1, nkeys, 100.0 * top1 / nkeys, sum_rank / nkeys, (ncand + 1) / 2.0, sum_margin / nkeys);
    printf("deckrec summary_l2 top1 %d of %d (%.1f %%) mean_rank %.2f   (squared distance: primary score from E-010 on; E-009 pre-registered the dot product above)\n",
           top1_l2, nkeys, 100.0 * top1_l2 / nkeys, sum_rank_l2 / nkeys);
    free(scheds); free(tmpl); free(tgt);
}

/* ---------------------------------------------------------------- 4. statistical battery */
/* NIST SP 800-22 style tests on one bit sequence; returns p-values */
enum { T_FREQ, T_BLOCKFREQ, T_RUNS, T_LONGRUN, T_BYTES, T_SERIAL, T_APEN, T_CUSUM, T_AUTO1, T_AUTO8, NT };
static const char *tname[] = { "frequency", "block_frequency", "runs", "longest_run", "byte_chi2", "serial_m4", "approx_entropy_m4",
                               "cumulative_sums", "autocorr_lag1", "autocorr_lag8" };

static inline int bit_at(const uint8_t *s, size_t i) { return s[i >> 3] >> (i & 7) & 1; }

static double psi2(const uint8_t *s, size_t n, int m)       /* serial test statistic psi^2_m (overlapping, wrap-around) */
{
    if (m <= 0) return 0.0;
    const size_t K = (size_t)1 << m;
    long *c = calloc(K, sizeof *c);
    unsigned v = 0;
    for (int i = 0; i < m - 1; i++) v = (v << 1) | (unsigned)bit_at(s, (size_t)i);
    for (size_t i = 0; i < n; i++) { v = ((v << 1) | (unsigned)bit_at(s, (i + (size_t)m - 1) % n)) & (unsigned)(K - 1); c[v]++; }
    double sum = 0;
    for (size_t j = 0; j < K; j++) sum += (double)c[j] * (double)c[j];
    free(c);
    return sum * (double)K / (double)n - (double)n;
}
static double phi_m(const uint8_t *s, size_t n, int m)      /* approximate entropy phi^(m) */
{
    const size_t K = (size_t)1 << m;
    long *c = calloc(K, sizeof *c);
    unsigned v = 0;
    for (int i = 0; i < m - 1; i++) v = (v << 1) | (unsigned)bit_at(s, (size_t)i);
    for (size_t i = 0; i < n; i++) { v = ((v << 1) | (unsigned)bit_at(s, (i + (size_t)m - 1) % n)) & (unsigned)(K - 1); c[v]++; }
    double sum = 0;
    for (size_t j = 0; j < K; j++) if (c[j]) { const double p = (double)c[j] / (double)n; sum += p * log(p); }
    free(c);
    return sum;
}

static void battery(const uint8_t *s, size_t n, double p[NT])
{
    long ones = 0;
    for (size_t i = 0; i < n / 8; i++) ones += __builtin_popcount(s[i]);
    const double sn = 2.0 * (double)ones - (double)n;
    p[T_FREQ] = erfc(fabs(sn) / sqrt((double)n) / sqrt(2.0));
    /* block frequency, M = 128 */
    { const size_t M = 128, N = n / M; double chi = 0;
      for (size_t b = 0; b < N; b++) { long o = 0; for (size_t i = 0; i < M / 8; i++) o += __builtin_popcount(s[b * M / 8 + i]);
          const double pi = (double)o / (double)M; chi += (pi - 0.5) * (pi - 0.5); }
      p[T_BLOCKFREQ] = igamc((double)N / 2.0, 4.0 * (double)M * chi / 2.0); }
    /* runs */
    { const double pi = (double)ones / (double)n; long v = 1;
      for (size_t i = 1; i < n; i++) v += bit_at(s, i) != bit_at(s, i - 1);
      p[T_RUNS] = fabs(pi - 0.5) >= 2.0 / sqrt((double)n) ? 0.0
                : erfc(fabs((double)v - 2.0 * (double)n * pi * (1 - pi)) / (2.0 * sqrt(2.0 * (double)n) * pi * (1 - pi))); }
    /* longest run of ones in 10000-bit blocks (NIST table: K = 6, v_0 <= 10 ... v_6 >= 16) */
    { static const double pr[7] = { 0.0882, 0.2092, 0.2483, 0.1933, 0.1208, 0.0675, 0.0727 };
      const size_t M = 10000, N = n / M; long v[7] = {0};
      for (size_t b = 0; b < N; b++) { int run = 0, best = 0;
          for (size_t i = 0; i < M; i++) { if (bit_at(s, b * M + i)) { if (++run > best) best = run; } else run = 0; }
          v[best <= 10 ? 0 : best >= 16 ? 6 : best - 10]++; }
      double chi = 0; for (int i = 0; i < 7; i++) chi += (v[i] - (double)N * pr[i]) * (v[i] - (double)N * pr[i]) / ((double)N * pr[i]);
      p[T_LONGRUN] = igamc(3.0, chi / 2.0); }
    /* byte frequencies */
    { long c[256] = {0}; const size_t nb = n / 8; for (size_t i = 0; i < nb; i++) c[s[i]]++;
      double chi = 0, e = (double)nb / 256; for (int i = 0; i < 256; i++) chi += (c[i] - e) * (c[i] - e) / e;
      p[T_BYTES] = igamc(255 / 2.0, chi / 2.0); }
    /* serial, m = 4 (first p-value) */
    { const double d1 = psi2(s, n, 4) - psi2(s, n, 3);
      p[T_SERIAL] = igamc(pow(2, 4 - 2), d1 / 2.0); }
    /* approximate entropy, m = 4 */
    { const double apen = phi_m(s, n, 4) - phi_m(s, n, 5);
      p[T_APEN] = igamc(pow(2, 4 - 1), 2.0 * (double)n * (log(2.0) - apen) / 2.0); }
    /* cumulative sums (forward) */
    { long S = 0, z = 0; for (size_t i = 0; i < n; i++) { S += bit_at(s, i) ? 1 : -1; if (labs(S) > z) z = labs(S); }
      const double sq = sqrt((double)n), Z = (double)z; double a = 0, b = 0;
      for (long k = (long)floor((-(double)n / Z + 1) / 4); k <= (long)floor(((double)n / Z - 1) / 4); k++)
          a += normal_cdf((4 * k + 1) * Z / sq) - normal_cdf((4 * k - 1) * Z / sq);
      for (long k = (long)floor((-(double)n / Z - 3) / 4); k <= (long)floor(((double)n / Z - 1) / 4); k++)
          b += normal_cdf((4 * k + 3) * Z / sq) - normal_cdf((4 * k + 1) * Z / sq);
      p[T_CUSUM] = 1.0 - a + b; if (p[T_CUSUM] > 1) p[T_CUSUM] = 1; if (p[T_CUSUM] < 0) p[T_CUSUM] = 0; }
    /* autocorrelation: A(d) = #(s_i != s_{i+d}) ~ N((n-d)/2, (n-d)/4) */
    for (int k = 0; k < 2; k++) { const size_t d = k ? 8 : 1; long a = 0;
      for (size_t i = 0; i + d < n; i++) a += bit_at(s, i) != bit_at(s, i + d);
      const double m = (double)(n - d);
      p[k ? T_AUTO8 : T_AUTO1] = erfc(fabs(2.0 * (double)a - m) / sqrt(m) / sqrt(2.0)); }
}

static void cmd_stats(int nstreams, long nbits)
{
    load_openssl();
    const size_t nbytes = (size_t)nbits / 8;
    printf("stats.streams %d bits %ld alpha 0.01 min_pass_proportion %.4f\n", nstreams, nbits,
           0.99 - 3 * sqrt(0.99 * 0.01 / nstreams));
    struct { int g, rounds; } cfg[] = {
        { G_KCI, 1 }, { G_KCI, 2 }, { G_KCI, 3 }, { G_KCI, 4 }, { G_KCI, 20 },
        { G_CHACHA, 1 }, { G_CHACHA, 2 }, { G_CHACHA, 3 }, { G_CHACHA, 4 }, { G_CHACHA, 20 },
        { G_AES, 10 }, { G_LCG, 0 } };
    for (size_t c = 0; c < sizeof cfg / sizeof cfg[0]; c++) {
        const int g = cfg[c].g, rounds = cfg[c].rounds;
        if (g == G_AES && !O.ok) { printf("stats %s skipped (no libcrypto.so.3)\n", gname[g]); continue; }
        double (*pv)[NT] = malloc((size_t)nstreams * sizeof *pv);
        #pragma omp parallel for schedule(dynamic, 1)
        for (int t = 0; t < nstreams; t++) {
            uint8_t *buf = malloc(nbytes);
            keystream(buf, nbytes, g, rounds, rng_seed(0x57a75 + (uint64_t)t, (uint64_t)(g * 64 + rounds)));
            battery(buf, (size_t)nbits, pv[t]);
            free(buf);
        }
        int all_ok = 1;
        for (int k = 0; k < NT; k++) {
            int pass = 0; long bins[10] = {0};
            for (int t = 0; t < nstreams; t++) {
                pass += pv[t][k] >= 0.01;
                int bi = (int)(pv[t][k] * 10); if (bi > 9) bi = 9; if (bi < 0) bi = 0; bins[bi]++;
            }
            double chi = 0, e = nstreams / 10.0;
            for (int i = 0; i < 10; i++) chi += (bins[i] - e) * (bins[i] - e) / e;
            const double unif = igamc(9 / 2.0, chi / 2.0), prop = (double)pass / nstreams;
            const int ok = prop >= 0.99 - 3 * sqrt(0.99 * 0.01 / nstreams) && unif >= 0.0001;
            all_ok &= ok;
            printf("stats %s r %d test %s pass %.4f uniformity_p %.4g %s\n", gname[g], rounds, tname[k], prop, unif, ok ? "ok" : "FAIL");
        }
        printf("stats %s r %d overall %s\n", gname[g], rounds, all_ok ? "PASS" : "FAIL");
        fflush(stdout);
        free(pv);
    }
}

/* ---------------------------------------------------------------- 5. tamper */
static void cmd_tamper(int n)
{
    long tried = 0, accepted = 0, roundtrip_bad = 0;
    uint64_t rs = 0x7a3e;
    for (int i = 0; i < n; i++) {
        uint8_t keyb[32], nonce[12], aad[24], pt[200], ct[200], back[200], tag[16];
        key_from_rng(keyb, &rs);
        for (int j = 0; j < 12; j++) nonce[j] = (uint8_t)splitmix(&rs);
        for (int j = 0; j < 24; j++) aad[j] = (uint8_t)splitmix(&rs);
        const size_t len = (size_t)(splitmix(&rs) % 200), alen = (size_t)(splitmix(&rs) % 25);
        for (size_t j = 0; j < len; j++) pt[j] = (uint8_t)splitmix(&rs);
        kci_key k; kci_key_setup(&k, keyb);
        kci_aead_encrypt(ct, tag, pt, len, aad, alen, &k, nonce);
        if (kci_aead_decrypt(back, ct, len, tag, aad, alen, &k, nonce) != KCI_OK || memcmp(back, pt, len)) roundtrip_bad++;
#define TRY(expr) do { tried++; accepted += (expr) == KCI_OK; } while (0)
        for (size_t b = 0; b < 8 * len; b++) { ct[b / 8] ^= (uint8_t)(1u << (b % 8)); TRY(kci_aead_decrypt(back, ct, len, tag, aad, alen, &k, nonce)); ct[b / 8] ^= (uint8_t)(1u << (b % 8)); }
        for (size_t b = 0; b < 128; b++) { tag[b / 8] ^= (uint8_t)(1u << (b % 8)); TRY(kci_aead_decrypt(back, ct, len, tag, aad, alen, &k, nonce)); tag[b / 8] ^= (uint8_t)(1u << (b % 8)); }
        for (size_t b = 0; b < 8 * alen; b++) { aad[b / 8] ^= (uint8_t)(1u << (b % 8)); TRY(kci_aead_decrypt(back, ct, len, tag, aad, alen, &k, nonce)); aad[b / 8] ^= (uint8_t)(1u << (b % 8)); }
        for (size_t b = 0; b < 96; b++) { nonce[b / 8] ^= (uint8_t)(1u << (b % 8)); TRY(kci_aead_decrypt(back, ct, len, tag, aad, alen, &k, nonce)); nonce[b / 8] ^= (uint8_t)(1u << (b % 8)); }
        if (len) TRY(kci_aead_decrypt(back, ct, len - 1, tag, aad, alen, &k, nonce));          /* truncated */
        if (len < 200) { ct[len] = 0; TRY(kci_aead_decrypt(back, ct, len + 1, tag, aad, alen, &k, nonce)); }   /* extended */
        if (alen) TRY(kci_aead_decrypt(back, ct, len, tag, aad, alen - 1, &k, nonce));        /* AAD truncated */
        { uint8_t k2b[32]; memcpy(k2b, keyb, 32); k2b[i % 32] ^= 1; kci_key k2; kci_key_setup(&k2, k2b);
          TRY(kci_aead_decrypt(back, ct, len, tag, aad, alen, &k2, nonce)); }                 /* key with one bit flipped */
#undef TRY
    }
    printf("tamper.messages %d\n", n);
    printf("tamper.roundtrip_failures %ld\n", roundtrip_bad);
    printf("tamper.forgeries_tried %ld\n", tried);
    printf("tamper.forgeries_accepted %ld\n", accepted);
}

int main(int argc, char **argv)
{
    if (argc >= 4 && !strcmp(argv[1], "schedule")) cmd_schedule(atol(argv[2]), atol(argv[3]));
    else if (argc >= 3 && !strcmp(argv[1], "diffusion")) cmd_diffusion(atoi(argv[2]));
    else if (argc >= 4 && !strcmp(argv[1], "portability")) cmd_portability(atoi(argv[2]), atoi(argv[3]), argc >= 5 ? atoi(argv[4]) : 16);
    else if (argc >= 7 && !strcmp(argv[1], "deckrec")) cmd_deckrec(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6]), argc >= 8 ? atoi(argv[7]) : 0);
    else if (argc >= 4 && !strcmp(argv[1], "stats")) cmd_stats(atoi(argv[2]), atol(argv[3]));
    else if (argc >= 3 && !strcmp(argv[1], "tamper")) cmd_tamper(atoi(argv[2]));
    else { fprintf(stderr, "usage: kci_compare schedule N M | diffusion LOGN | portability R LOGN [DECKS] | deckrec R D LOGN LOGT KEYS [P] | stats S BITS | tamper N\n"); return 2; }
    return 0;
}
