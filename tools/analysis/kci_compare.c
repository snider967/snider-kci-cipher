/* kci_compare: side-by-side measurements of KCI-20 against ChaCha20 (and AES-128-CTR for the statistics) for the evaluation
 * report (docs/). Every result line is "key value ..." so tools/analysis/compare_report.py can read it. Deterministic seeds.
 *
 *   kci_compare schedule  N M        key-chosen schedules: distinct decks among N keys, loop balance, schedule avalanche (M keys)
 *   kci_compare diffusion LOGN       avalanche per round, rounds 1..8: attacker-bit flips and key-bit flips
 *   kci_compare portability R LOGN   is a distinguisher found for one schedule still good for other keys?  (R rounds)
 *   kci_compare deckrec R D LOGN LOGT KEYS [P]   deck recovery: rank of the true picks P..P+D-1 from R-round output under one key
 *   kci_compare pnb R r LOGN DECKS   PNB key recovery (Aumasson et al.): ChaCha20 vs KCI-20 with known deck, and with wrong picks
 *   kci_compare pnbsweep R r LOGN DECKS   same, PNB-set size swept and the cheapest re-measured (E-012, post hoc)
 *   kci_compare pnbtail R r LOGN D0 D1    pnbsweep on KCI decks D0..D1-1 only, with their picks (E-013, weak-deck tail)
 *   kci_compare pnbrepeat R r LOGN LOGG SEEDX LIST   pnbsweep on listed instances (chacha / deck index), 2^LOGG neutrality samples,
 *                                    seeds XOR (SEEDX << 40); SEEDX 0, LOGG 12 = E-012/E-013 exactly (E-021 Parts A, B)
 *   kci_compare pnbback R r LOGN P0..P(r-1)   fixed forward prefix, every backward pick tuple swept (E-021 Part C)
 *   kci_compare [--table v05|v06c|v06d|SPEC] [--seedx S] pnbtopk R r LOGN LOGG K LIST   per instance: pnbsweep for each of the K strongest
 *                                    (ID, OD) pairs, cheapest kept (v0.6 acceptance sweep, D-060; candidate 0 = pnbrepeat's pick).
 *                                    --table deals the decks and builds the schedules with that rotation table (default v05 = the
 *                                    v0.5 table, the library's until v0.6, so E-013-era output is unchanged; v06d = the v0.6 table;
 *                                    SPEC = an explicit table "a,b,c,d;..." of 8 loops, each rotation 1..31, for the
 *                                    v06d search, tools/analysis/v06d_search.py); --seedx S (1..15) XORs S << 40 into every search and sweep seed, a repeat search
 *                                    as in pnbrepeat (E-023); S 0 or absent = the original seeds, output unchanged.
 *                                    A LIST entry is `chacha`, a key index (its dealt deck), or pPPPPPP[@D] (E-027): the picks of
 *                                    rounds 1..R given directly, named kci_picksPPPPPP; with @D it uses key index D's seeds, so the
 *                                    picks of deck D with @D repeat that deck's run exactly, and without it seeds no key index uses
 *   kci_compare backproxy R r LOGN [OD..]   v0.6 backward criterion candidates: key-bit neutrality through the inverse rounds r..R-1
 *                                    for every backward pick tuple and ChaCha20, prefix-independent (calibrated on E-021 Part C)
 *   kci_compare pnbprefix R r LOGS LOGN TOP NBACK   all 8^r forward prefixes screened, strongest TOP x NBACK backward picks swept (E-013b)
 *   kci_compare dlbias R LOGN DECKS      differential-linear masks (single, adjacent pair, column pair, column parity) at R rounds (E-015)
 *   kci_compare relkey N                 related keys: do 1-/2-bit key flips keep deck picks more often than chance? (B5)
 *   kci_compare pnbmask R r LOGN DECKS   pnbsweep with a multi-bit OD (best dlbias-family mask at r rounds) (B3, E-019)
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
    kci_deal_deck(deck, key);
    sched_from_deck(S, deck);
}

static int deck_of_key_packed(const uint8_t key[32], uint64_t *packed)
{
    uint8_t deck[KCI_ROUNDS];
    kci_deal_deck(deck, key);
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
        kci_deal_deck(deck, key);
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

/* ---------------------------------------------------------------- 3c. PNB key recovery and the deck (E-011) */
/* A key-recovery attack in the style of Aumasson et al. (FSE 2008), the basis of the best published attacks on ChaCha: a forward
 * differential over r rounds (ID bit in the nonce/counter, OD bit q of the raw round-r state, bias eps_d), then guess the significant
 * key bits, set the probabilistic neutral bits (PNBs) to anything, invert the last R - r rounds from the output and look for the bias
 * eps = eps_a * eps_d. For KCI-20 the inversion also needs the picks of rounds r..R-1; the deck comes from a separate setup block,
 * so key guesses do not give it. Measured here: PNBs and eps for ChaCha20 and for KCI-20 with the deck known, and eps for KCI-20
 * with the correct key but wrong picks. */
static inline uint32_t pn_rl(uint32_t x, int n) { n &= 31; return n ? (x << n) | (x >> (32 - n)) : x; }
static inline uint32_t pn_rr(uint32_t x, int n) { n &= 31; return n ? (x >> n) | (x << (32 - n)) : x; }
static const int PN_Q[2][4][4] = { {{0, 4, 8, 12}, {1, 5, 9, 13}, {2, 6, 10, 14}, {3, 7, 11, 15}},
                                   {{0, 5, 10, 15}, {1, 6, 11, 12}, {2, 7, 8, 13}, {3, 4, 9, 14}} };
static void pn_fwd(uint32_t x[16], const sched *S, int r)
{
    const uint8_t *q = S->rot[r];
    x[r & 3] ^= S->rc[r];
    for (int i = 0; i < 4; i++) {
        uint32_t *a = &x[PN_Q[r & 1][i][0]], *b = &x[PN_Q[r & 1][i][1]], *c = &x[PN_Q[r & 1][i][2]], *d = &x[PN_Q[r & 1][i][3]];
        *a += *b; *d ^= *a; *d = pn_rl(*d, q[0]);  *c += *d; *b ^= *c; *b = pn_rl(*b, q[1]);
        *a += *b; *d ^= *a; *d = pn_rl(*d, q[2]);  *c += *d; *b ^= *c; *b = pn_rl(*b, q[3]);
    }
}
static void pn_inv(uint32_t x[16], const sched *S, int r)
{
    const uint8_t *q = S->rot[r];
    for (int i = 0; i < 4; i++) {
        uint32_t *a = &x[PN_Q[r & 1][i][0]], *b = &x[PN_Q[r & 1][i][1]], *c = &x[PN_Q[r & 1][i][2]], *d = &x[PN_Q[r & 1][i][3]];
        *b = pn_rr(*b, q[3]); *b ^= *c; *c -= *d;  *d = pn_rr(*d, q[2]); *d ^= *a; *a -= *b;
        *b = pn_rr(*b, q[1]); *b ^= *c; *c -= *d;  *d = pn_rr(*d, q[0]); *d ^= *a; *a -= *b;
    }
    x[r & 3] ^= S->rc[r];
}

typedef struct { int chacha; sched fixed; int universal; } pn_inst;   /* universal: a fresh random deck per sample */

static void pn_sched(const pn_inst *I, uint64_t *rs, sched *S)
{
    if (I->chacha || !I->universal) { *S = I->fixed; return; }
    uint8_t deck[KCI_ROUNDS];
    for (int r = 0; r < KCI_ROUNDS; r += 16) { uint64_t v = splitmix(rs); for (int j = 0; j < 16 && r + j < KCI_ROUNDS; j++) deck[r + j] = (uint8_t)(v >> (3 * j) & 7); }
    sched_from_deck(S, deck);
}

static void pn_input(uint32_t x[16], const sched *S, uint64_t *rs)
{
    memcpy(x, S->c, sizeof S->c);
    for (int j = 4; j < 16; j += 2) { uint64_t v = splitmix(rs); x[j] = (uint32_t)v; x[j + 1] = (uint32_t)(v >> 32); }
}

/* output with feed-forward after R rounds */
static void pn_out(uint32_t z[16], const uint32_t x[16], const sched *S, int R)
{
    memcpy(z, x, 64);
    for (int r = 0; r < R; r++) pn_fwd(z, S, r);
    for (int i = 0; i < 16; i++) z[i] += x[i];
}

/* attacker's backward step: state at round r from output z, guessed input xh (key guess inside), guessed schedule */
static void pn_back(uint32_t y[16], const uint32_t z[16], const uint32_t xh[16], const sched *G, int R, int r)
{
    for (int i = 0; i < 16; i++) y[i] = z[i] - xh[i];
    for (int k = R - 1; k >= r; k--) pn_inv(y, G, k);
}

static int pn_check(void)
{
    uint64_t rs = 0xc0ffee;
    for (int t = 0; t < 1000; t++) {
        sched S; uint8_t deck[KCI_ROUNDS];
        for (int r = 0; r < KCI_ROUNDS; r++) deck[r] = (uint8_t)(splitmix(&rs) & 7);
        if (t & 1) sched_from_deck(&S, deck); else sched_chacha(&S);
        uint32_t x[16], z[16], ref[16], y[16];
        pn_input(x, &S, &rs);
        const int R = 1 + t % KCI_ROUNDS;
        pn_out(z, x, &S, R);
        kci_core(ref, x, (const uint8_t (*)[4])S.rot, S.rc, R);
        if (memcmp(z, ref, 64)) return 0;
        pn_back(y, z, x, &S, R, 0);
        if (memcmp(y, x, 64)) return 0;
    }
    return 1;
}

typedef struct { int id, od; double eps; int nod, ods[4]; } pn_diff;   /* OD = parity of ods[0..nod-1] (nod = 1: the single bit od) */
static inline int pn_par(const uint32_t a[16], const uint32_t b[16], const pn_diff *D)
{
    int p = 0;
    for (int i = 0; i < D->nod; i++) p ^= (int)((a[D->ods[i] / 32] ^ b[D->ods[i] / 32]) >> (D->ods[i] % 32) & 1);
    return p;
}

/* best (ID, OD) at r rounds on the raw state difference */
static pn_diff pn_best(const pn_inst *I, int r, int logn, uint64_t seed)
{
    const long n = 1L << logn;
    pn_diff best = { -1, -1, 0.0, 1, { 0, 0, 0, 0 } };
    #pragma omp parallel for schedule(dynamic, 1)
    for (int t = 0; t < NIN; t++) {
        uint32_t cnt[NOUT]; memset(cnt, 0, sizeof cnt);
        uint64_t rs = seed ^ (0xa5a5ull * (uint64_t)(t + 1));
        for (long i = 0; i < n; i++) {
            sched S; pn_sched(I, &rs, &S);
            uint32_t x[16], x2[16];
            pn_input(x, &S, &rs);
            memcpy(x2, x, 64); x2[12 + t / 32] ^= 1u << (t % 32);
            for (int k = 0; k < r; k++) { pn_fwd(x, &S, k); pn_fwd(x2, &S, k); }
            for (int j = 0; j < 16; j++) { uint32_t d = x[j] ^ x2[j]; while (d) { cnt[32 * j + __builtin_ctz(d)]++; d &= d - 1; } }
        }
        int bo = 0; double be = 0;
        for (int o = 0; o < NOUT; o++) { double e = 2.0 * cnt[o] / (double)n - 1.0; if (fabs(e) > fabs(be)) { be = e; bo = o; } }
        #pragma omp critical
        if (fabs(be) > fabs(best.eps)) { best.id = t; best.od = bo; best.eps = be; best.ods[0] = bo; }
    }
    return best;
}

/* one sample of the attack: returns the OD bit difference the attacker computes.
 * pnb_mask: key bits the attacker randomises; flip_bit >= 0: flip that key bit instead; wrong: picks replaced (bit j of `wrong` = round j) */
static int pn_sample(const pn_inst *I, const pn_diff *D, int R, int r, const uint32_t pnb_mask[8], int flip_bit, uint32_t wrong,
                     uint64_t *rs, int *truth)
{
    sched S; pn_sched(I, rs, &S);
    uint32_t x[16], x2[16], z[16], z2[16], y[16], y2[16], xh[16], xh2[16];
    pn_input(x, &S, rs);
    memcpy(x2, x, 64); x2[12 + D->id / 32] ^= 1u << (D->id % 32);
    pn_out(z, x, &S, R); pn_out(z2, x2, &S, R);
    memcpy(xh, x, 64);
    if (pnb_mask) for (int j = 0; j < 8; j++) xh[4 + j] ^= (uint32_t)splitmix(rs) & pnb_mask[j];
    if (flip_bit >= 0) xh[4 + flip_bit / 32] ^= 1u << (flip_bit % 32);
    memcpy(xh2, xh, 64); xh2[12 + D->id / 32] ^= 1u << (D->id % 32);
    sched G = S;
    if (wrong && !I->chacha) {
        uint8_t deck[KCI_ROUNDS];
        for (int k = 0; k < KCI_ROUNDS; k++) {                     /* recover the picks from the schedule: rc identifies the loop */
            deck[k] = 0;
            for (int l = 0; l < KCI_LOOPS; l++) if (S.rc[k] == kci_loop_packed[l] + (uint32_t)(k + 1) * KCI_PHI) deck[k] = (uint8_t)l;
            if (wrong >> k & 1) deck[k] = (uint8_t)((deck[k] + 1 + splitmix(rs) % 7) & 7);
        }
        sched_from_deck(&G, deck);
    }
    pn_back(y, z, xh, &G, R, r); pn_back(y2, z2, xh2, &G, R, r);
    if (truth) {                                                   /* the true round-r difference, for reference */
        uint32_t a[16], b[16]; memcpy(a, x, 64); memcpy(b, x2, 64);
        for (int k = 0; k < r; k++) { pn_fwd(a, &S, k); pn_fwd(b, &S, k); }
        *truth = pn_par(a, b, D);
    }
    return pn_par(y, y2, D);
}

static double pn_eps(const pn_inst *I, const pn_diff *D, int R, int r, const uint32_t pnb_mask[8], uint32_t wrong, int logn, uint64_t seed)
{
    const long n = 1L << logn;
    long ones = 0;
    #pragma omp parallel for reduction(+:ones) schedule(static)
    for (int t = 0; t < 64; t++) {
        uint64_t rs = seed ^ (0x51ull * (uint64_t)(t + 1));
        for (long i = t; i < n; i += 64) ones += pn_sample(I, D, R, r, pnb_mask, -1, wrong, &rs, NULL);
    }
    return 2.0 * (double)ones / (double)n - 1.0;
}

static double pn_log2_time(int m, double eps)
{
    double best = 1e9;
    for (double a = 1; a <= m; a += 0.25) {
        const double N = pow((sqrt(a * log(4.0)) + 3.0 * sqrt(1.0 - eps * eps)) / fabs(eps), 2.0);
        const double t = log2(pow(2.0, m - 200) * N + pow(2.0, 256 - a - 200)) + 200;   /* scaled to avoid overflow */
        if (t < best) best = t;
    }
    return best;
}

static int pn_glog = 12;                                           /* log2 neutrality samples per key bit (E-012/E-013: 12) */
static void pn_gamma(const pn_inst *I, const pn_diff *D, int R, int r, uint64_t seed, double gam[256])
{
    #pragma omp parallel for schedule(dynamic, 4)
    for (int i = 0; i < 256; i++) {
        uint64_t rs = seed ^ 0x9e11ull ^ ((uint64_t)i << 20);
        long same = 0; const long n = 1L << pn_glog;
        for (long k = 0; k < n; k++) {
            uint64_t r0 = rs;                                       /* same sample twice: correct key, then key bit i flipped */
            const int b0 = pn_sample(I, D, R, r, NULL, -1, 0, &rs, NULL);
            rs = r0;
            const int b1 = pn_sample(I, D, R, r, NULL, i, 0, &rs, NULL);
            same += b0 == b1;
        }
        gam[i] = 2.0 * (double)same / (double)n - 1.0;
    }
}

static int pn_mask(const double gam[256], double thr, uint32_t mask[8])
{
    int n = 0; memset(mask, 0, 8 * sizeof mask[0]);
    for (int i = 0; i < 256; i++) if (gam[i] >= thr) { mask[i / 32] |= 1u << (i % 32); n++; }
    return n;
}

static void pn_run(const char *name, const pn_inst *I, int R, int r, int logn, uint64_t seed)
{
    const double noise = 6.0 / sqrt((double)(1L << logn)), noise20 = 6.0 / sqrt((double)(1L << 20));
    pn_diff D = pn_best(I, r, 18, seed);
    double gam[256]; pn_gamma(I, &D, R, r, seed, gam);
    uint32_t mask[8]; const int npnb = pn_mask(gam, 0.5, mask);
    const double eps_full = pn_eps(I, &D, R, r, NULL, 0, 20, seed ^ 0xf011);
    const double eps = pn_eps(I, &D, R, r, mask, 0, logn, seed ^ 0xe95);
    printf("pnb %s R %d r %d id %d od %d eps_d %.5f pnbs %d eps_correct_key %.5f eps_pnb %.6f noise %.6f",
           name, R, r, D.id, D.od, D.eps, npnb, eps_full, eps, noise);
    if (fabs(eps) > noise) printf(" log2_time %.1f\n", pn_log2_time(256 - npnb, eps)); else printf(" log2_time unmeasurable\n");
    if (!I->chacha) {
        for (int j = r; j < R; j++)
            printf("pnb %s wrong_pick round %d eps_correct_key %.5f noise %.5f\n", name, j, pn_eps(I, &D, R, r, NULL, 1u << j, 20, seed ^ (0x3e00u + (uint64_t)j)), noise20);
        uint32_t all = 0; for (int j = r; j < R; j++) all |= 1u << j;
        printf("pnb %s wrong_pick all_backward eps_correct_key %.5f noise %.5f\n", name, pn_eps(I, &D, R, r, NULL, all, 20, seed ^ 0x3eff), noise20);
    }
    fflush(stdout);
}

/* E-012 (post-hoc): rank the 256 key bits by neutrality and sweep the size n of the PNB set (the n most neutral bits; the rest are
   guessed, m = 256 - n). A pure threshold sweep cannot go below the count of perfectly neutral bits, and the final brute force costs
   2^n, so surplus neutral bits must be moved into the guessed set (as in the PNB literature). The cheapest size is then re-measured
   with a fresh seed (the minimum over sizes is optimistic; confirm_log2_time is the figure to quote). Same (ID, OD), seeds and
   neutrality data as pnb. */
static const double *pn_rank_gam;
static int pn_rank_cmp(const void *a, const void *b)
{
    const int i = *(const int *)a, j = *(const int *)b;
    if (pn_rank_gam[i] != pn_rank_gam[j]) return pn_rank_gam[i] < pn_rank_gam[j] ? 1 : -1;
    return i - j;
}

static void pn_top(const int order[256], int n, uint32_t mask[8])
{
    memset(mask, 0, 8 * sizeof mask[0]);
    for (int k = 0; k < n; k++) mask[order[k] / 32] |= 1u << (order[k] % 32);
}

static pn_diff (*PN_BEST)(const pn_inst *, int, int, uint64_t) = pn_best;   /* pnbmask switches to the multi-bit search */
static const char *pn_od_name(const pn_diff *D);
static double pn_last_confirm = 1e9;                                       /* confirmed cost of the last pn_sweep_d (1e9 = none) */
static void pn_sweep_d(const char *name, const pn_inst *I, const pn_diff *Dp, int R, int r, int logn, uint64_t seed);
static void pn_sweep(const char *name, const pn_inst *I, int R, int r, int logn, uint64_t seed)
{
    const pn_diff D = PN_BEST(I, r, 18, seed);
    pn_sweep_d(name, I, &D, R, r, logn, seed);
}

/* pn_sweep with the (ID, OD) given: pnbback reuses one forward search for every backward tuple */
static void pn_sweep_d(const char *name, const pn_inst *I, const pn_diff *Dp, int R, int r, int logn, uint64_t seed)
{
    static const int size[] = { 64, 80, 96, 104, 112, 116, 120, 124, 128, 132, 136, 140, 144, 148, 152, 156, 160, 168, 176, 192, 208, 224 };
    const int ns = (int)(sizeof size / sizeof size[0]);
    const double noise = 6.0 / sqrt((double)(1L << logn));
    const pn_diff D = *Dp;
    double gam[256]; pn_gamma(I, &D, R, r, seed, gam);
    int order[256]; for (int i = 0; i < 256; i++) order[i] = i;
    pn_rank_gam = gam; qsort(order, 256, sizeof order[0], pn_rank_cmp);
    int n05 = 0, n1 = 0; for (int i = 0; i < 256; i++) { n05 += gam[i] >= 0.5; n1 += gam[i] >= 1.0; }
    printf("sweep %s R %d r %d id %d od %d eps_d %.5f bits_gamma_ge_0.5 %d bits_gamma_1 %d%s%s\n", name, R, r, D.id, D.od, D.eps, n05, n1,
           D.nod > 1 ? " od_mask " : "", D.nod > 1 ? pn_od_name(&D) : "");
    double best_t = 1e9; int best_n = -1;
    for (int k = 0; k < ns; k++) {
        uint32_t mask[8]; pn_top(order, size[k], mask);
        const double eps = pn_eps(I, &D, R, r, mask, 0, logn, seed ^ 0xe95 ^ ((uint64_t)k << 32));
        printf("sweep %s R %d r %d pnbs %d min_gamma %.3f eps %.6f noise %.6f", name, R, r, size[k], gam[order[size[k] - 1]], eps, noise);
        if (fabs(eps) > noise) {
            const double t = pn_log2_time(256 - size[k], eps);
            printf(" log2_time %.1f\n", t);
            if (t < best_t) { best_t = t; best_n = size[k]; }
        } else printf(" log2_time unmeasurable\n");
        fflush(stdout);
    }
    pn_last_confirm = 1e9;
    if (best_n < 0) { printf("sweep %s best none\n", name); fflush(stdout); return; }
    uint32_t mask[8]; pn_top(order, best_n, mask);
    const double eps = pn_eps(I, &D, R, r, mask, 0, logn, seed ^ 0xabcdefc0f1ull);
    printf("sweep %s best pnbs %d log2_time %.1f confirm_eps %.6f", name, best_n, best_t, eps);
    if (fabs(eps) > noise) { pn_last_confirm = pn_log2_time(256 - best_n, eps); printf(" confirm_log2_time %.1f\n", pn_last_confirm); }
    else printf(" confirm_log2_time unmeasurable\n");
    fflush(stdout);
}

static void cmd_pnb(int R, int r, int logn, int ndecks, int sweep)
{
    void (*run)(const char *, const pn_inst *, int, int, int, uint64_t) = sweep ? pn_sweep : pn_run;
    if (!pn_check()) { fprintf(stderr, "pnb: forward/inverse round self-check failed\n"); exit(1); }
    printf("pnb.self_check ok\npnb.params R %d r %d logn %d decks %d gamma %s neutrality_samples 4096 search_samples 262144\n", R, r, logn, ndecks, sweep ? "sweep" : "0.5");
    pn_inst I; memset(&I, 0, sizeof I);
    I.chacha = 1; sched_chacha(&I.fixed);
    run("chacha", &I, R, r, logn, 0xc4a);
    I.chacha = 0;
    uint64_t rs = 0xdec4;
    for (int d = 0; d < ndecks; d++) {
        uint8_t key[32]; key_from_rng(key, &rs);
        kci_sched_of_key(&I.fixed, key);
        char nm[32]; snprintf(nm, sizeof nm, "kci_deck%d", d);
        run(nm, &I, R, r, logn, 0x1000 + (uint64_t)d);
    }
    I.universal = 1;
    run("kci_universal", &I, R, r, logn, 0x7777);
}

/* E-013: pn_sweep over KCI decks D0..D1-1 only (no ChaCha, no universal instance). Same key stream (0xdec4) and per-deck seeds
   (0x1000 + d) as pnbsweep, so decks 0..7 reproduce E-012 exactly; prints each deck's first R picks for the analysis. */
static void cmd_pnbtail(int R, int r, int logn, int d0, int d1)
{
    if (!pn_check()) { fprintf(stderr, "pnb: forward/inverse round self-check failed\n"); exit(1); }
    printf("pnb.self_check ok\npnbtail.params R %d r %d logn %d decks %d..%d neutrality_samples 4096 search_samples 262144\n", R, r, logn, d0, d1 - 1);
    pn_inst I; memset(&I, 0, sizeof I);
    uint64_t rs = 0xdec4;
    for (int d = 0; d < d1; d++) {
        uint8_t key[32]; key_from_rng(key, &rs);
        if (d < d0) continue;
        uint8_t deck[KCI_ROUNDS]; kci_deal_deck(deck, key);
        sched_from_deck(&I.fixed, deck);
        char nm[32]; snprintf(nm, sizeof nm, "kci_deck%d", d);
        printf("deck %s picks", nm); for (int k = 0; k < R; k++) printf(" %d", deck[k]); printf("\n");
        pn_sweep(nm, &I, R, r, logn, 0x1000 + (uint64_t)d);
    }
}

/* E-021 Part A/B: pn_sweep on a fixed list of instances ("chacha" or E-013 deck indices from key stream 0xdec4), with 2^LOGG
   neutrality samples per key bit and every seed XORed with SEEDX << 40. Seeds as pnbsweep/pnbtail (ChaCha 0xc4a, deck d 0x1000 + d),
   so SEEDX 0 with LOGG 12 reproduces E-012/E-013 line for line. */
static void cmd_pnbrepeat(int R, int r, int logn, int logg, uint64_t seedx, int nlist, char **list)
{
    if (!pn_check()) { fprintf(stderr, "pnb: forward/inverse round self-check failed\n"); exit(1); }
    if (logg < 4 || logg > 24) { fprintf(stderr, "pnbrepeat: LOGG out of range\n"); exit(2); }
    pn_glog = logg;
    const uint64_t x = seedx << 40;
    printf("pnb.self_check ok\npnbrepeat.params R %d r %d logn %d neutrality_samples %ld seedx %llu search_samples 262144 instances %d\n",
           R, r, logn, 1L << logg, (unsigned long long)seedx, nlist);
    for (int a = 0; a < nlist; a++) {
        pn_inst I; memset(&I, 0, sizeof I);
        if (!strcmp(list[a], "chacha")) {
            I.chacha = 1; sched_chacha(&I.fixed);
            char nm[32]; snprintf(nm, sizeof nm, "chacha_s%llu", (unsigned long long)seedx);
            pn_sweep(nm, &I, R, r, logn, 0xc4a ^ x);
            continue;
        }
        char *end; const long d = strtol(list[a], &end, 10);
        if (*end || d < 0 || d > 65535) { fprintf(stderr, "pnbrepeat: bad instance '%s'\n", list[a]); exit(2); }
        uint64_t rs = 0xdec4; uint8_t key[32];
        for (long k = 0; k <= d; k++) key_from_rng(key, &rs);
        uint8_t deck[KCI_ROUNDS]; kci_deal_deck(deck, key);
        sched_from_deck(&I.fixed, deck);
        char nm[32]; snprintf(nm, sizeof nm, "kci_deck%ld", d);
        printf("deck %s picks", nm); for (int k = 0; k < R; k++) printf(" %d", deck[k]); printf("\n");
        pn_sweep(nm, &I, R, r, logn, (0x1000 + (uint64_t)d) ^ x);
    }
}

/* E-021 Part C: forward prefix P0..P(r-1) fixed, so one (ID, OD) search (the r-round bias depends on picks 0..r-1 only); then every
   backward tuple (picks r..R-1, 8^(R-r) of them) gets the pn_sweep PNB procedure. Picks from round R on do not enter and are 0. */
static void cmd_pnbback(int R, int r, int logn, const int *pfx)
{
    if (!pn_check()) { fprintf(stderr, "pnb: forward/inverse round self-check failed\n"); exit(1); }
    if (R - r < 1 || R - r > 4 || R > KCI_ROUNDS) { fprintf(stderr, "pnbback: need 1 <= R - r <= 4\n"); exit(2); }
    int nt = 1; for (int i = r; i < R; i++) nt *= 8;
    uint64_t pid = 0;
    for (int i = 0; i < r; i++) { if (pfx[i] < 0 || pfx[i] > 7) { fprintf(stderr, "pnbback: picks are 0..7\n"); exit(2); } pid = pid * 8 + (uint64_t)pfx[i]; }
    printf("pnb.self_check ok\npnbback.params R %d r %d logn %d neutrality_samples %ld search_samples 262144 prefix", R, r, logn, 1L << pn_glog);
    for (int i = 0; i < r; i++) printf(" %d", pfx[i]);
    printf(" tuples %d\n", nt);
    pn_inst I; memset(&I, 0, sizeof I);
    uint8_t deck[KCI_ROUNDS]; memset(deck, 0, sizeof deck);
    for (int i = 0; i < r; i++) deck[i] = (uint8_t)pfx[i];
    sched_from_deck(&I.fixed, deck);
    const pn_diff D = pn_best(&I, r, 18, 0x8800 + pid);
    printf("prefix id %d od %d eps_d %.5f\n", D.id, D.od, D.eps);
    fflush(stdout);
    for (int t = 0; t < nt; t++) {
        for (int i = R - 1, v = t; i >= r; i--, v /= 8) deck[i] = (uint8_t)(v % 8);   /* t = picks r..R-1 in base 8, round r first */
        sched_from_deck(&I.fixed, deck);
        char nm[32]; snprintf(nm, sizeof nm, "back%d", t);
        printf("deck %s picks", nm); for (int k = 0; k < R; k++) printf(" %d", deck[k]); printf("\n");
        pn_sweep_d(nm, &I, &D, R, r, logn, 0x90000 + pid * 4096 + (uint64_t)t);
    }
}

/* D-060: the K strongest (ID, OD) pairs of the r-round forward search (same samples and seeds as pn_best, so candidate 0 is
   pn_best's pick up to exact ties), strongest first. */
static int pn_topk(const pn_inst *I, int r, int logn, uint64_t seed, int k, pn_diff *out)
{
    const long n = 1L << logn;
    int have = 0;
    #pragma omp parallel for schedule(dynamic, 1)
    for (int t = 0; t < NIN; t++) {
        uint32_t cnt[NOUT]; memset(cnt, 0, sizeof cnt);
        uint64_t rs = seed ^ (0xa5a5ull * (uint64_t)(t + 1));
        for (long i = 0; i < n; i++) {
            sched S; pn_sched(I, &rs, &S);
            uint32_t x[16], x2[16];
            pn_input(x, &S, &rs);
            memcpy(x2, x, 64); x2[12 + t / 32] ^= 1u << (t % 32);
            for (int q = 0; q < r; q++) { pn_fwd(x, &S, q); pn_fwd(x2, &S, q); }
            for (int j = 0; j < 16; j++) { uint32_t d = x[j] ^ x2[j]; while (d) { cnt[32 * j + __builtin_ctz(d)]++; d &= d - 1; } }
        }
        #pragma omp critical
        for (int o = 0; o < NOUT; o++) {
            const double e = 2.0 * cnt[o] / (double)n - 1.0;
            if (have == k && fabs(e) <= fabs(out[k - 1].eps)) continue;
            int pos = have < k ? have++ : k - 1;
            while (pos > 0 && (fabs(e) > fabs(out[pos - 1].eps) ||
                               (fabs(e) == fabs(out[pos - 1].eps) && (t < out[pos - 1].id || (t == out[pos - 1].id && o < out[pos - 1].od))))) {
                out[pos] = out[pos - 1]; pos--;
            }
            pn_diff d = { t, o, e, 1, { o, 0, 0, 0 } };
            out[pos] = d;
        }
    }
    return have;
}

static void cmd_pnbtopk(int R, int r, int logn, int logg, int k, int nlist, char **list, const char *tname, const uint8_t table[KCI_LOOPS][4],
                        uint64_t seedx)
{
    if (!pn_check()) { fprintf(stderr, "pnb: forward/inverse round self-check failed\n"); exit(1); }
    if (!deal_table_check(1000)) { fprintf(stderr, "pnbtopk: deal_deck_table disagrees with kci_deal_deck\n"); exit(1); }
    if (logg < 4 || logg > 24 || k < 1 || k > 32) { fprintf(stderr, "pnbtopk: LOGG 4..24, K 1..32\n"); exit(2); }
    pn_glog = logg;
    printf("pnb.self_check ok\npnbtopk.params R %d r %d logn %d neutrality_samples %ld k %d search_samples 262144 instances %d\n",
           R, r, logn, 1L << logg, k, nlist);
    if (strcmp(tname, "v05")) printf("pnbtopk.table %s\n", tname);   /* v05 prints nothing, so its output stays byte-identical to E-013 runs */
    if (seedx) printf("pnbtopk.seedx %llu\n", (unsigned long long)seedx);   /* likewise absent for seedx 0 */
    const uint64_t x = seedx << 40;   /* bits 40..43; candidate index c << 44 sits above it */
    for (int a = 0; a < nlist; a++) {
        pn_inst I; memset(&I, 0, sizeof I);
        char nm[48]; uint64_t seed;
        if (!strcmp(list[a], "chacha")) { I.chacha = 1; sched_chacha(&I.fixed); snprintf(nm, sizeof nm, "chacha"); seed = 0xc4a ^ x; }
        else if (list[a][0] == 'p') {   /* E-027: the picks of rounds 1..R given directly, pPPPPPP[@D]; later picks do not enter */
            const char *s = list[a] + 1; uint8_t deck[KCI_ROUNDS]; memset(deck, 0, sizeof deck);
            int n = 0; uint64_t v = 0; long d = -1;
            while (n < R && n < 12 && s[n] >= '0' && s[n] <= '7') { deck[n] = (uint8_t)(s[n] - '0'); v = v * 8 + (uint64_t)deck[n]; n++; }
            if (s[n] == '@') { char *end; d = strtol(s + n + 1, &end, 10); if (!s[n + 1] || *end || d < 0 || d > 65535) n = -1; }
            else if (s[n]) n = -1;
            if (n != R) { fprintf(stderr, "pnbtopk: bad picks '%s' (p, then R picks 0..7, R <= 12, then optionally @D)\n", list[a]); exit(2); }
            sched_from_table(&I.fixed, table, deck);
            snprintf(nm, sizeof nm, "kci_picks%.*s", R, s);
            seed = (0x1000 + (d >= 0 ? (uint64_t)d : 0x10000 + v)) ^ x;   /* @D: key index D's seeds; else seeds no key index uses */
            printf("deck %s picks", nm); for (int q = 0; q < R; q++) printf(" %d", deck[q]); printf("\n");
        }
        else {
            char *end; const long d = strtol(list[a], &end, 10);
            if (*end || d < 0 || d > 65535) { fprintf(stderr, "pnbtopk: bad instance '%s'\n", list[a]); exit(2); }
            uint64_t rs = 0xdec4; uint8_t key[32];
            for (long q = 0; q <= d; q++) key_from_rng(key, &rs);
            uint8_t deck[KCI_ROUNDS]; deal_deck_table(deck, key, table);
            sched_from_table(&I.fixed, table, deck);
            snprintf(nm, sizeof nm, "kci_deck%ld", d); seed = (0x1000 + (uint64_t)d) ^ x;
            printf("deck %s picks", nm); for (int q = 0; q < R; q++) printf(" %d", deck[q]); printf("\n");
        }
        pn_diff cand[32];
        const int nc = pn_topk(&I, r, 18, seed, k, cand);
        double best = 1e9; int bc = -1;
        for (int c = 0; c < nc; c++) {
            char cn[64]; snprintf(cn, sizeof cn, "%s_c%d", nm, c);
            pn_sweep_d(cn, &I, &cand[c], R, r, logn, seed ^ ((uint64_t)c << 44));
            if (pn_last_confirm < best) { best = pn_last_confirm; bc = c; }
        }
        if (bc < 0) printf("topk %s min unmeasurable\n", nm);
        else printf("topk %s min %.1f cand %d id %d od %d\n", nm, best, bc, cand[bc].id, cand[bc].od);
        fflush(stdout);
    }
}

/* v0.6 backward criterion (D-053), candidate proxies. In the PNB attack the attacker inverts rounds R-1..r from
   y = z - x^ where z = u + x (u = state before the feed-forward); a wrong key bit i in x^ starts the inversion from u + (x_w - x^_w).
   After a few forward rounds u is close to uniform, so the backward behaviour of a pick tuple can be measured without any forward
   prefix: u uniform, x_w uniform, flip key bit i, invert, count which round-r bits change. gamma_ij = 1 - 2 P(bit j flips).
   Proxies per tuple (single path, not the differential bit; Part C decides which, if any, tracks the attack cost):
     nmax  = max over the 512 bits j of #{key bits i : gamma_ij >= 0.5}
     nmean = mean over j of the same count
     n_od  = the count at each OD bit given on the command line (the E-021 Part C prefixes' OD bits)
     diff  = mean over i, j of P(bit j flips) (backward diffusion; ChaCha-like full diffusion = 0.5)
   ChaCha20 (same rounds, its rotations, no constants) first, then every tuple; picks outside r..R-1 are 0 and do not enter. */
static void bp_measure(const sched *S, int R, int r, int logn, uint64_t seed, int nod, const int *ods, int *nmax, double *nmean, int *n_od, double *diff)
{
    const long n = 1L << logn;
    static uint32_t cnt[256][512];
    #pragma omp parallel for schedule(dynamic, 4)
    for (int i = 0; i < 256; i++) {
        uint32_t *c = cnt[i]; memset(c, 0, 512 * sizeof c[0]);
        uint64_t rs = seed ^ ((uint64_t)(i + 1) * 0x9e3779b97f4a7c15ull);
        const int w = 4 + i / 32; const uint32_t bit = 1u << (i % 32);
        for (long k = 0; k < n; k++) {
            uint32_t a[16], b[16];
            for (int j = 0; j < 16; j += 2) { uint64_t v = splitmix(&rs); a[j] = (uint32_t)v; a[j + 1] = (uint32_t)(v >> 32); }
            const uint32_t xw = (uint32_t)splitmix(&rs);
            memcpy(b, a, 64); b[w] += xw - (xw ^ bit);
            for (int q = R - 1; q >= r; q--) { pn_inv(a, S, q); pn_inv(b, S, q); }
            for (int j = 0; j < 16; j++) { uint32_t d = a[j] ^ b[j]; while (d) { c[32 * j + __builtin_ctz(d)]++; d &= d - 1; } }
        }
    }
    int best = 0; double sum = 0, fl = 0;
    for (int o = 0; o < 512; o++) {
        int m = 0;
        for (int i = 0; i < 256; i++) { const double p = cnt[i][o] / (double)n; m += 1.0 - 2.0 * p >= 0.5; fl += p; }
        if (m > best) best = m;
        sum += m;
    }
    for (int t = 0; t < nod; t++) { int m = 0; for (int i = 0; i < 256; i++) m += 1.0 - 2.0 * cnt[i][ods[t]] / (double)n >= 0.5; n_od[t] = m; }
    *nmax = best; *nmean = sum / 512.0; *diff = fl / (256.0 * 512.0);
}

static void cmd_backproxy(int R, int r, int logn, int nod, const int *ods)
{
    if (!pn_check()) { fprintf(stderr, "pnb: forward/inverse round self-check failed\n"); exit(1); }
    if (R - r < 1 || R - r > 4 || R > KCI_ROUNDS) { fprintf(stderr, "backproxy: need 1 <= R - r <= 4\n"); exit(2); }
    int nt = 1; for (int i = r; i < R; i++) nt *= 8;
    printf("pnb.self_check ok\nbackproxy.params R %d r %d logn %d tuples %d ods", R, r, logn, nt);
    for (int t = 0; t < nod; t++) printf(" %d", ods[t]);
    printf("\n");
    int nmax, n_od[16]; double nmean, diff;
    sched S; sched_chacha(&S);
    bp_measure(&S, R, r, logn, 0xb0c4, nod, ods, &nmax, &nmean, n_od, &diff);
    printf("backproxy chacha nmax %d nmean %.2f diff %.4f n_od", nmax, nmean, diff);
    for (int t = 0; t < nod; t++) printf(" %d", n_od[t]);
    printf("\n"); fflush(stdout);
    uint8_t deck[KCI_ROUNDS];
    for (int t = 0; t < nt; t++) {
        memset(deck, 0, sizeof deck);
        for (int i = R - 1, v = t; i >= r; i--, v /= 8) deck[i] = (uint8_t)(v % 8);   /* same numbering as pnbback */
        sched_from_deck(&S, deck);
        bp_measure(&S, R, r, logn, 0xb000 + (uint64_t)t, nod, ods, &nmax, &nmean, n_od, &diff);
        printf("backproxy back%d picks", t); for (int i = r; i < R; i++) printf(" %d", deck[i]);
        printf(" nmax %d nmean %.2f diff %.4f n_od", nmax, nmean, diff);
        for (int q = 0; q < nod; q++) printf(" %d", n_od[q]);
        printf("\n"); fflush(stdout);
    }
}

/* E-013b: exhaustive forward-prefix screen. With the deck known, the r-round forward bias eps_d depends only on picks 0..r-1, so all
   8^r prefixes are screened (best ID/OD at 2^LOGS samples per ID), the TOP strongest re-measured at 2^22 with a fresh seed, and for
   each of those NBACK random backward pick tuples (picks r..R-1) get the full pnbsweep procedure at 2^LOGN. Deterministic seeds. */
static void cmd_pnbprefix(int R, int r, int logs, int logn, int top, int nback)
{
    if (!pn_check()) { fprintf(stderr, "pnb: forward/inverse round self-check failed\n"); exit(1); }
    int np = 1; for (int i = 0; i < r; i++) np *= 8;
    printf("pnb.self_check ok\npnbprefix.params R %d r %d screen_logn %d logn %d prefixes %d top %d nback %d\n", R, r, logs, logn, np, top, nback);
    pn_inst I; memset(&I, 0, sizeof I);
    double *eps = malloc((size_t)np * sizeof *eps), *conf = malloc((size_t)np * sizeof *conf);
    uint8_t deck[KCI_ROUNDS];
    for (int p = 0; p < np; p++) {
        memset(deck, 0, sizeof deck);
        for (int i = 0, v = p; i < r; i++, v /= 8) deck[i] = (uint8_t)(v % 8);
        sched_from_deck(&I.fixed, deck);
        pn_diff D = pn_best(&I, r, logs, 0x5000 + (uint64_t)p);
        eps[p] = fabs(D.eps); conf[p] = -1;
        printf("prefix %d picks", p); for (int i = 0; i < r; i++) printf(" %d", deck[i]);
        printf(" id %d od %d eps_d %.5f\n", D.id, D.od, D.eps);
        fflush(stdout);
    }
    int *ord = malloc((size_t)np * sizeof *ord);
    for (int i = 0; i < np; i++) ord[i] = i;
    for (int i = 0; i < np; i++) for (int j = i + 1; j < np; j++) if (eps[ord[j]] > eps[ord[i]]) { int t = ord[i]; ord[i] = ord[j]; ord[j] = t; }
    const int nconf = top * 4 < np ? top * 4 : np;              /* re-measure 4x TOP candidates, keep the TOP confirmed */
    for (int k = 0; k < nconf; k++) {
        const int p = ord[k];
        memset(deck, 0, sizeof deck);
        for (int i = 0, v = p; i < r; i++, v /= 8) deck[i] = (uint8_t)(v % 8);
        sched_from_deck(&I.fixed, deck);
        pn_diff D = pn_best(&I, r, 22, 0x6000 + (uint64_t)p);
        conf[p] = fabs(D.eps);
        printf("confirm prefix %d screen %.5f confirm_eps_d %.5f id %d od %d\n", p, eps[p], D.eps, D.id, D.od);
        fflush(stdout);
    }
    for (int i = 0; i < nconf; i++) for (int j = i + 1; j < nconf; j++) if (conf[ord[j]] > conf[ord[i]]) { int t = ord[i]; ord[i] = ord[j]; ord[j] = t; }
    uint64_t rs = 0xb4c4;
    for (int k = 0; k < top && k < nconf; k++) {
        const int p = ord[k];
        for (int b = 0; b < nback; b++) {
            memset(deck, 0, sizeof deck);
            for (int i = 0, v = p; i < r; i++, v /= 8) deck[i] = (uint8_t)(v % 8);
            for (int i = r; i < KCI_ROUNDS; i++) deck[i] = (uint8_t)(splitmix(&rs) & 7);
            sched_from_deck(&I.fixed, deck);
            char nm[48]; snprintf(nm, sizeof nm, "pfx%d_b%d", p, b);
            printf("deck %s picks", nm); for (int i = 0; i < R; i++) printf(" %d", deck[i]); printf("\n");
            pn_sweep(nm, &I, R, r, logn, 0x7000 + (uint64_t)p * 64 + (uint64_t)b);
        }
    }
    free(eps); free(conf); free(ord);
}

/* E-015 (B4): differential-linear masks at R rounds. Input difference: one nonce bit (ID); output: parity of the round-R state
   difference under a mask. Mask families: single bits (512), adjacent-bit pairs b ^ b+1 within a word (496, carry-style), same-bit
   pairs of two words in one column (6 x 4 x 32 = 768) and the four-word column parity (4 x 32 = 128): 1904 masks. For each of
   all 128 nonce input bits the bias of every mask is counted at 2^LOGN samples (243 712 tests per instance, null max ~4.9 sigma);
   the best (ID, mask) is re-measured at 2^(LOGN+2) with a fresh seed. Instances: ChaCha20,
   DECKS known KCI decks (key stream 0xdec4, as pnb), and the universal instance (fresh deck per sample). */
enum { DL_SINGLE = 512, DL_ADJ = 16 * 31, DL_COLPAIR = 6 * 4 * 32, DL_COL4 = 4 * 32, DL_N = DL_SINGLE + DL_ADJ + DL_COLPAIR + DL_COL4 };
static const int DL_PAIRS[6][2] = { {0,1}, {0,2}, {0,3}, {1,2}, {1,3}, {2,3} };

static void dl_count(const uint32_t d[16], uint32_t *cnt)
{
    int o = 0;
    for (int w = 0; w < 16; w++) { uint32_t v = d[w]; while (v) { cnt[o + 32 * w + __builtin_ctz(v)]++; v &= v - 1; } }
    o = DL_SINGLE;
    for (int w = 0; w < 16; w++) { uint32_t v = (d[w] ^ (d[w] >> 1)) & 0x7fffffffu; while (v) { cnt[o + 31 * w + __builtin_ctz(v)]++; v &= v - 1; } }
    o = DL_SINGLE + DL_ADJ;
    for (int c = 0; c < 4; c++) for (int p = 0; p < 6; p++) {
        uint32_t v = d[c + 4 * DL_PAIRS[p][0]] ^ d[c + 4 * DL_PAIRS[p][1]];
        while (v) { cnt[o + 32 * (6 * c + p) + __builtin_ctz(v)]++; v &= v - 1; }
    }
    o = DL_SINGLE + DL_ADJ + DL_COLPAIR;
    for (int c = 0; c < 4; c++) { uint32_t v = d[c] ^ d[c + 4] ^ d[c + 8] ^ d[c + 12]; while (v) { cnt[o + 32 * c + __builtin_ctz(v)]++; v &= v - 1; } }
}

static void dl_name(int m, char *buf, size_t n)
{
    if (m < DL_SINGLE) snprintf(buf, n, "bit_w%d_b%d", m / 32, m % 32);
    else if ((m -= DL_SINGLE) < DL_ADJ) snprintf(buf, n, "adj_w%d_b%d^b%d", m / 31, m % 31, m % 31 + 1);
    else if ((m -= DL_ADJ) < DL_COLPAIR) { const int q = m / 32; snprintf(buf, n, "colpair_c%d_w%d^w%d_b%d", q / 6, q / 6 + 4 * DL_PAIRS[q % 6][0], q / 6 + 4 * DL_PAIRS[q % 6][1], m % 32); }
    else { m -= DL_COLPAIR; snprintf(buf, n, "col4_c%d_b%d", m / 32, m % 32); }
}

/* bias of every mask for input bit id; returns best mask in *bm and its eps */
static double dl_scan(const pn_inst *I, int R, int id, int logn, uint64_t seed, int *bm, double *eps_out)
{
    const long n = 1L << logn;
    uint32_t tot[DL_N]; memset(tot, 0, sizeof tot);
    #pragma omp parallel
    {
        uint32_t cnt[DL_N]; memset(cnt, 0, sizeof cnt);
        #pragma omp for schedule(static)
        for (long i = 0; i < n; i++) {
            uint64_t rs = seed ^ (0x9e3779b97f4a7c15ull * (uint64_t)(i + 1));
            sched S; pn_sched(I, &rs, &S);
            uint32_t x[16], x2[16], d[16];
            pn_input(x, &S, &rs);
            memcpy(x2, x, 64); x2[12 + id / 32] ^= 1u << (id % 32);
            for (int k = 0; k < R; k++) { pn_fwd(x, &S, k); pn_fwd(x2, &S, k); }
            for (int j = 0; j < 16; j++) d[j] = x[j] ^ x2[j];
            dl_count(d, cnt);
        }
        #pragma omp critical
        for (int m = 0; m < DL_N; m++) tot[m] += cnt[m];
    }
    int b = 0; double be = 0;
    for (int m = 0; m < DL_N; m++) { const double e = 1.0 - 2.0 * tot[m] / (double)n; if (fabs(e) > fabs(be)) { be = e; b = m; } if (eps_out) eps_out[m] = e; }
    *bm = b; return be;
}

static void dl_run(const char *name, const pn_inst *I, int R, int logn, uint64_t seed)
{
    const double noise = 6.0 / sqrt((double)(1L << logn));
    int best_id = -1, best_m = -1; double best = 0; int fam_best[4] = {0}; double fam_eps[4] = {0};
    static double e[DL_N];
    for (int id = 0; id < 128; id++) {
        int m; const double be = dl_scan(I, R, id, logn, seed ^ ((uint64_t)id << 40), &m, e);
        if (fabs(be) > fabs(best)) { best = be; best_id = id; best_m = m; }
        for (int f = 0, lo = 0; f < 4; f++) {
            const int hi = lo + (f == 0 ? DL_SINGLE : f == 1 ? DL_ADJ : f == 2 ? DL_COLPAIR : DL_COL4);
            for (int k = lo; k < hi; k++) if (fabs(e[k]) > fabs(fam_eps[f])) { fam_eps[f] = e[k]; fam_best[f] = k; }
            lo = hi;
        }
    }
    char nm[64]; dl_name(best_m, nm, sizeof nm);
    printf("dl %s R %d logn %d noise %.5f best id %d mask %s eps %.5f", name, R, logn, noise, best_id, nm, best);
    for (int f = 0; f < 4; f++) { char fn[64]; dl_name(fam_best[f], fn, sizeof fn); printf(" fam%d %s %.5f", f, fn, fam_eps[f]); }
    /* confirm the winner with a fresh seed: only that one (ID, mask) is read */
    int dummy; dl_scan(I, R, best_id, logn + 2, seed ^ 0xc0f1c0f1ull, &dummy, e);
    const double noise2 = 6.0 / sqrt((double)(1L << (logn + 2)));
    printf(" confirm_logn %d confirm_noise %.5f confirm_eps %.5f %s\n", logn + 2, noise2, e[best_m], fabs(e[best_m]) > noise2 ? "measurable" : "unmeasurable");
    fflush(stdout);
}

static void cmd_dlbias(int R, int logn, int ndecks)
{
    if (!pn_check()) { fprintf(stderr, "self-check failed\n"); exit(1); }
    printf("dl.params R %d logn %d decks %d masks %d ids 128 (all nonce bits); winner confirmed at logn+2, fresh seed\n", R, logn, ndecks, DL_N);
    pn_inst I; memset(&I, 0, sizeof I);
    I.chacha = 1; sched_chacha(&I.fixed);
    dl_run("chacha", &I, R, logn, 0xd1c4);
    I.chacha = 0;
    uint64_t rs = 0xdec4;
    for (int d = 0; d < ndecks; d++) {
        uint8_t key[32]; key_from_rng(key, &rs);
        kci_sched_of_key(&I.fixed, key);
        char nm[32]; snprintf(nm, sizeof nm, "kci_deck%d", d);
        dl_run(nm, &I, R, logn, 0xd100 + (uint64_t)d);
    }
    I.universal = 1;
    dl_run("kci_universal", &I, R, logn, 0xd1ff);
}

/* B5 (related keys, deck side): for every key bit i (and for 2-bit flips i, i+1), over N random keys, how often the flipped key
   keeps pick j (expected 1/8), the 3-pick prefix (2^-9) and the 6-pick prefix (2^-18). A related-key attack needs the two keys
   to share the picks it relies on. Deterministic seed. */
static void cmd_relkey(long n)
{
    printf("relkey.params keys %ld flips 1bit+2bit per key bit expected_pick 0.125 prefix3 %.6f prefix6 %.3g\n", n, 1.0 / 512, 1.0 / 262144);
    for (int two = 0; two < 2; two++) {
        double worst_pick = 0.125, worst_p3 = 0; int wp_i = -1, wp_j = -1, w3_i = -1; long p6_total = 0, p3_total = 0;
        #pragma omp parallel for schedule(dynamic, 4) reduction(+:p6_total, p3_total)
        for (int i = 0; i < 256; i++) {
            long same[KCI_ROUNDS] = {0}, p3 = 0, p6 = 0;
            uint64_t rs = 0x4e1c0000ull + (uint64_t)i * 7919 + (uint64_t)two * 0x100000;
            for (long t = 0; t < n; t++) {
                uint8_t key[32], key2[32], d1[KCI_ROUNDS], d2[KCI_ROUNDS];
                key_from_rng(key, &rs); memcpy(key2, key, 32);
                key2[i / 8] ^= (uint8_t)(1u << (i % 8));
                if (two) key2[((i + 1) % 256) / 8] ^= (uint8_t)(1u << (((i + 1) % 256) % 8));
                kci_deal_deck(d1, key); kci_deal_deck(d2, key2);
                int pre = 0; while (pre < KCI_ROUNDS && d1[pre] == d2[pre]) pre++;
                for (int j = 0; j < KCI_ROUNDS; j++) same[j] += d1[j] == d2[j];
                p3 += pre >= 3; p6 += pre >= 6;
            }
            p3_total += p3; p6_total += p6;
            #pragma omp critical
            {
                for (int j = 0; j < KCI_ROUNDS; j++) { const double f = (double)same[j] / (double)n; if (fabs(f - 0.125) > fabs(worst_pick - 0.125)) { worst_pick = f; wp_i = i; wp_j = j; } }
                const double f3 = (double)p3 / (double)n; if (f3 > worst_p3) { worst_p3 = f3; w3_i = i; }
            }
        }
        const double sd = sqrt(0.125 * 0.875 / (double)n);
        printf("relkey %s worst_pick_same %.5f (key bit %d, pick %d; expected 0.125, sd %.5f, z %.1f) worst_prefix3 %.5f (key bit %d) mean_prefix3 %.6f prefix6_hits %ld of %ld\n",
               two ? "2bit" : "1bit", worst_pick, wp_i, wp_j, sd, (worst_pick - 0.125) / sd, worst_p3, w3_i, (double)p3_total / (256.0 * (double)n), p6_total, 256 * n);
        fflush(stdout);
    }
}

/* B3 (E-019): PNB with a multi-bit OD. The forward search scans every nonce-bit ID against the dlbias mask families (single,
   adjacent pair, column pair, column parity) at r rounds and keeps the strongest (ID, mask); the rest of pnbsweep is unchanged
   (neutrality, PNB-set size sweep, fresh-seed confirmation). */
static int dl_bits(int m, int ods[4])
{
    if (m < DL_SINGLE) { ods[0] = m; return 1; }
    if ((m -= DL_SINGLE) < DL_ADJ) { const int w = m / 31, b = m % 31; ods[0] = 32 * w + b; ods[1] = 32 * w + b + 1; return 2; }
    if ((m -= DL_ADJ) < DL_COLPAIR) { const int q = m / 32, c = q / 6, b = m % 32;
        ods[0] = 32 * (c + 4 * DL_PAIRS[q % 6][0]) + b; ods[1] = 32 * (c + 4 * DL_PAIRS[q % 6][1]) + b; return 2; }
    m -= DL_COLPAIR; { const int c = m / 32, b = m % 32; for (int i = 0; i < 4; i++) ods[i] = 32 * (c + 4 * i) + b; return 4; }
}
static char pn_od_buf[128];
static const char *pn_od_name(const pn_diff *D)
{
    int o = 0; pn_od_buf[0] = 0;
    for (int i = 0; i < D->nod; i++) o += snprintf(pn_od_buf + o, sizeof pn_od_buf - (size_t)o, "%sw%d_b%d", i ? "^" : "", D->ods[i] / 32, D->ods[i] % 32);
    return pn_od_buf;
}
static pn_diff pn_best_ml(const pn_inst *I, int r, int logn, uint64_t seed)
{
    pn_diff best = { -1, -1, 0.0, 1, { 0, 0, 0, 0 } };
    for (int id = 0; id < NIN; id++) {
        int m; const double e = dl_scan(I, r, id, logn, seed ^ 0xb3b3ull ^ ((uint64_t)id << 36), &m, NULL);
        if (fabs(e) > fabs(best.eps)) { best.id = id; best.eps = e; best.nod = dl_bits(m, best.ods); best.od = best.ods[0]; }
    }
    return best;
}
static void cmd_pnbmask(int R, int r, int logn, int ndecks)
{
    if (!pn_check()) { fprintf(stderr, "pnb: forward/inverse round self-check failed\n"); exit(1); }
    PN_BEST = pn_best_ml;
    printf("pnb.self_check ok\npnbmask.params R %d r %d logn %d decks %d od multi-bit (dlbias families) search_samples 262144\n", R, r, logn, ndecks);
    pn_inst I; memset(&I, 0, sizeof I);
    I.chacha = 1; sched_chacha(&I.fixed);
    pn_sweep("chacha", &I, R, r, logn, 0xc4a);
    I.chacha = 0;
    uint64_t rs = 0xdec4;
    for (int d = 0; d < ndecks; d++) {
        uint8_t key[32]; key_from_rng(key, &rs);
        kci_sched_of_key(&I.fixed, key);
        char nm[32]; snprintf(nm, sizeof nm, "kci_deck%d", d);
        pn_sweep(nm, &I, R, r, logn, 0x1000 + (uint64_t)d);
    }
    I.universal = 1;
    pn_sweep("kci_universal", &I, R, r, logn, 0x7777);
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

/* An explicit table "a,b,c,d;...": exactly KCI_LOOPS groups of 4 rotations, each 1..31. 1 on success. */
static int parse_table(const char *s, uint8_t t[KCI_LOOPS][4]) {
    for (int l = 0; l < KCI_LOOPS; l++)
        for (int j = 0; j < 4; j++) {
            if (*s < '0' || *s > '9') return 0;   /* strtol would also take spaces and a sign */
            char *end; long v = strtol(s, &end, 10);
            if (end == s || v < 1 || v > 31) return 0;
            t[l][j] = (uint8_t)v;
            char want = j < 3 ? ',' : (l < KCI_LOOPS - 1 ? ';' : '\0');
            if (*end != want) return 0;
            s = end + (want != '\0');
        }
    return 1;
}

int main(int argc, char **argv)
{
    const char *tname = "v05"; const uint8_t (*table)[4] = kci_table_v05;
    static uint8_t explicit_table[KCI_LOOPS][4];
    uint64_t seedx = 0; int flags = 0;
    while (argc >= 3 && (!strcmp(argv[1], "--table") || !strcmp(argv[1], "--seedx"))) {
        if (!strcmp(argv[1], "--table")) {
            tname = argv[2];
            if (!strcmp(tname, "v06c")) table = kci_table_v06c;
            else if (!strcmp(tname, "v06d")) table = kci_table_v06d;
            else if (parse_table(tname, explicit_table)) table = (const uint8_t (*)[4])explicit_table;
            else if (strcmp(tname, "v05")) { fprintf(stderr, "kci_compare: --table v05 | v06c | v06d | a,b,c,d;... (8 loops of 4, each 1..31)\n"); return 2; }
        } else {
            char *end; seedx = strtoull(argv[2], &end, 10);
            if (*end || seedx > 15) { fprintf(stderr, "kci_compare: --seedx 0..15\n"); return 2; }
        }
        argc -= 2; argv += 2; flags = 1;
    }
    if (flags && (argc < 2 || strcmp(argv[1], "pnbtopk"))) { fprintf(stderr, "kci_compare: --table and --seedx are only for pnbtopk\n"); return 2; }
    if (argc >= 4 && !strcmp(argv[1], "schedule")) cmd_schedule(atol(argv[2]), atol(argv[3]));
    else if (argc >= 3 && !strcmp(argv[1], "diffusion")) cmd_diffusion(atoi(argv[2]));
    else if (argc >= 4 && !strcmp(argv[1], "portability")) cmd_portability(atoi(argv[2]), atoi(argv[3]), argc >= 5 ? atoi(argv[4]) : 16);
    else if (argc >= 7 && !strcmp(argv[1], "deckrec")) cmd_deckrec(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6]), argc >= 8 ? atoi(argv[7]) : 0);
    else if (argc >= 6 && !strcmp(argv[1], "pnb")) cmd_pnb(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), 0);
    else if (argc >= 6 && !strcmp(argv[1], "pnbmask")) cmd_pnbmask(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]));
    else if (argc >= 3 && !strcmp(argv[1], "relkey")) cmd_relkey(atol(argv[2]));
    else if (argc >= 5 && !strcmp(argv[1], "dlbias")) cmd_dlbias(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]));
    else if (argc >= 8 && !strcmp(argv[1], "pnbprefix")) cmd_pnbprefix(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6]), atoi(argv[7]));
    else if (argc >= 8 && !strcmp(argv[1], "pnbrepeat")) cmd_pnbrepeat(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), strtoull(argv[6], NULL, 10), argc - 7, argv + 7);
    else if (argc >= 5 && !strcmp(argv[1], "pnbback") && argc - 5 == atoi(argv[3])) {
        int pfx[KCI_ROUNDS]; for (int i = 0; i < argc - 5; i++) pfx[i] = atoi(argv[5 + i]);
        cmd_pnbback(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), pfx);
    }
    else if (argc >= 8 && !strcmp(argv[1], "pnbtopk")) cmd_pnbtopk(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6]), argc - 7, argv + 7, tname, table, seedx);
    else if (argc >= 5 && !strcmp(argv[1], "backproxy") && argc - 5 <= 16) {
        int ods[16]; for (int i = 0; i < argc - 5; i++) ods[i] = atoi(argv[5 + i]) & 511;
        cmd_backproxy(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), argc - 5, ods);
    }
    else if (argc >= 7 && !strcmp(argv[1], "pnbtail")) cmd_pnbtail(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6]));
    else if (argc >= 6 && !strcmp(argv[1], "pnbsweep")) cmd_pnb(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), 1);
    else if (argc >= 4 && !strcmp(argv[1], "stats")) cmd_stats(atoi(argv[2]), atol(argv[3]));
    else if (argc >= 3 && !strcmp(argv[1], "tamper")) cmd_tamper(atoi(argv[2]));
    else { fprintf(stderr, "usage: kci_compare schedule N M | diffusion LOGN | portability R LOGN [DECKS] | deckrec R D LOGN LOGT KEYS [P] | pnb R r LOGN DECKS | pnbsweep R r LOGN DECKS | pnbtail R r LOGN D0 D1 | pnbrepeat R r LOGN LOGG SEEDX LIST | pnbback R r LOGN P0..P(r-1) | [--table v05|v06c|v06d|SPEC] pnbtopk R r LOGN LOGG K LIST | backproxy R r LOGN [OD..] | pnbprefix R r LOGS LOGN TOP NBACK | dlbias R LOGN DECKS | relkey N | pnbmask R r LOGN DECKS | stats S BITS | tamper N\n"); return 2; }
    return 0;
}
