/* Shared by the analysis tools: schedules, the reduced-round permutation and the single-bit differential bias measurement.
 * See kci_diffbias.c for the method. Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#ifndef KCI_ANALYSIS_COMMON_H
#define KCI_ANALYSIS_COMMON_H
#include "../../src/core/kci_internal.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NIN  128               /* input bits under attacker control: words 12..15 */
#define NOUT 512

typedef struct { uint8_t rot[KCI_ROUNDS][4]; uint32_t rc[KCI_ROUNDS]; uint32_t c[4]; } sched;

static inline uint64_t splitmix(uint64_t *s) {
    uint64_t z = (*s += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}

/* schedule for a deck under any rotation table (the library's table, or a candidate one) */
static inline void sched_from_table(sched *S, const uint8_t table[KCI_LOOPS][4], const uint8_t deck[KCI_ROUNDS]) {
    for (int r = 0; r < KCI_ROUNDS; r++) {
        memcpy(S->rot[r], table[deck[r]], 4);
        S->rc[r] = kci_loop_packed[deck[r]] + (uint32_t)(r + 1) * KCI_PHI;
    }
    memcpy(S->c, kci_stack_const, sizeof S->c);
}

static inline void sched_from_deck(sched *S, const uint8_t deck[KCI_ROUNDS]) {
    sched_from_table(S, kci_loop_rot, deck);
}

/* The v0.5 rotation table (D-034..D-036; tools/kci_ref.py FROZEN_V05), the library's table before v0.6. `kci_compare --table v05`
 * (and its default) still means this table, so the E-013/E-021/E-022 outputs stay reproducible. */
static const uint8_t kci_table_v05[KCI_LOOPS][4] = {
    {8, 13, 16, 14}, {8, 11, 16, 25}, {8,  5, 16, 10}, {8, 13, 16,  2},
    {8, 10, 16,  1}, {8,  3, 16, 30}, {8,  4, 16, 25}, {8, 12, 16,  1},
};

/* v0.6 candidate rotation table (retune3, D-061/D-062; docs/data/2026-12-10-design/retune3.txt). Failed its held-out test (E-023); never adopted. */
static const uint8_t kci_table_v06c[KCI_LOOPS][4] = {
    {8, 11, 16,  3}, {8, 11, 16, 25}, {8, 13, 16, 25}, {8, 11, 16, 14},
    {8,  5, 16, 21}, {8, 13, 16, 17}, {8, 13, 16, 23}, {8, 13, 16, 12},
};

/* The v06d table (the v06d search, D-067 to D-070; docs/data/v06d-frozen.txt), adopted as the v0.6 table (D-076): equal to the
 * library's kci_loop_rot. Kept under its own name so that the E-025 to E-027 commands read the same. */
static const uint8_t kci_table_v06d[KCI_LOOPS][4] = {
    {8, 11, 16,  3}, {8, 25, 16, 25}, {8, 13, 16, 10}, {8, 11, 16, 14},
    {8,  5, 16, 21}, {8, 13, 16, 17}, {8, 13, 16, 23}, {8, 13, 16, 31},
};

/* An explicit table "a,b,c,d;...": exactly KCI_LOOPS groups of 4 rotations, each 1..31. 1 on success. No rule of spec 4.3 is
 * applied: this is for measuring candidate tables (`kci_compare --table`, `kci_rotsearch verify-table`). */
static inline int parse_table(const char *s, uint8_t t[KCI_LOOPS][4]) {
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

/* Deal a deck (spec 4.2) under any rotation table: the setup block runs the public schedule s_r = r mod 8 of that table, so a
 * new table also changes which deck a key gets. With kci_loop_rot this equals kci_deal_deck (checked by deal_table_check).
 * Not constant-time: analysis only. */
static inline void deal_deck_table(uint8_t deck[KCI_ROUNDS], const uint8_t key[KCI_KEY_BYTES], const uint8_t table[KCI_LOOPS][4]) {
    uint8_t rot[KCI_ROUNDS][4]; uint32_t rc[KCI_ROUNDS], in[16], w[16];
    for (int r = 0; r < KCI_ROUNDS; r++) {
        memcpy(rot[r], table[r % KCI_LOOPS], 4);
        rc[r] = kci_loop_packed[r % KCI_LOOPS] + (uint32_t)(r + 1) * KCI_PHI;
    }
    for (int i = 0; i < 4; i++) in[i] = kci_deck_const[i];
    for (int i = 0; i < 8; i++) in[4 + i] = kci_load32(key + 4 * i);
    for (int i = 12; i < 16; i++) in[i] = 0;
    kci_core(w, in, (const uint8_t (*)[4])rot, rc, KCI_ROUNDS);
    for (int r = 0; r < KCI_ROUNDS; r++) deck[r] = (uint8_t)((w[r / 10] >> (3 * (r % 10))) & 7u);
}

/* 1 if deal_deck_table(kci_loop_rot) agrees with the library's kci_deal_deck on n keys */
static inline int deal_table_check(int n) {
    uint64_t rs = 0x5eed; uint8_t key[32], a[KCI_ROUNDS], b[KCI_ROUNDS];
    for (int t = 0; t < n; t++) {
        for (int i = 0; i < 32; i += 8) { uint64_t v = splitmix(&rs); memcpy(key + i, &v, 8); }
        kci_deal_deck(a, key); deal_deck_table(b, key, kci_loop_rot);
        if (memcmp(a, b, sizeof a)) return 0;
    }
    return 1;
}

static inline void sched_chacha(sched *S) {
    static const uint8_t cr[4] = {16, 12, 8, 7};
    static const uint32_t cc[4] = {0x61707865u, 0x3320646eu, 0x79622d32u, 0x6b206574u};
    for (int r = 0; r < KCI_ROUNDS; r++) { memcpy(S->rot[r], cr, 4); S->rc[r] = 0; }
    memcpy(S->c, cc, sizeof S->c);
}

/* P after `rounds` rounds = core output minus the feed-forward */
static inline void perm(uint32_t y[16], const uint32_t x[16], const sched *S, int rounds) {
    kci_core(y, x, (const uint8_t (*)[4])S->rot, S->rc, rounds);
    for (int i = 0; i < 16; i++) y[i] -= x[i];
}

typedef struct { double max_eps; int in_bit, out_bit, n_sig; } result;

/* max |eps| over the input bits in[0..nin-1] and all 512 output bits, N = 2^logn samples each */
static inline result measure(const sched *S, int rounds, int logn, const int *in, int nin, uint64_t seed) {
    const long n = 1L << logn;
    const double thresh = 6.0 / sqrt((double)n);
    result res = {0.0, -1, -1, 0};
    #pragma omp parallel for schedule(dynamic, 1)
    for (int t = 0; t < nin; t++) {
        uint32_t cnt[NOUT];
        memset(cnt, 0, sizeof cnt);
        uint64_t rs = seed ^ (0x1000003ull * (uint64_t)(in[t] + 1));
        const int w = 12 + in[t] / 32, b = in[t] % 32;
        for (long i = 0; i < n; i++) {
            uint32_t x[16], x2[16], y[16], y2[16];
            memcpy(x, S->c, sizeof S->c);
            for (int j = 4; j < 16; j += 2) { uint64_t v = splitmix(&rs); x[j] = (uint32_t)v; x[j + 1] = (uint32_t)(v >> 32); }
            memcpy(x2, x, sizeof x);
            x2[w] ^= 1u << b;
            perm(y, x, S, rounds);
            perm(y2, x2, S, rounds);
            for (int j = 0; j < 16; j++) {
                uint32_t d = y[j] ^ y2[j];
                while (d) { cnt[32 * j + __builtin_ctz(d)]++; d &= d - 1; }
            }
        }
        double best = 0.0; int bo = -1, sig = 0;
        for (int o = 0; o < NOUT; o++) {
            double e = fabs(2.0 * (double)cnt[o] / (double)n - 1.0);
            if (e > thresh) sig++;
            if (e > best) { best = e; bo = o; }
        }
        #pragma omp critical
        {
            res.n_sig += sig;
            if (best > res.max_eps) { res.max_eps = best; res.in_bit = in[t]; res.out_bit = bo; }
        }
    }
    return res;
}

static inline void print_res(const char *name, int rounds, int logn, result r) {
    const double thresh = 6.0 / sqrt((double)(1L << logn));
    printf("%-22s r=%d  max|eps|=%.4f %s  (in w%d.b%02d -> out w%02d.b%02d)  significant pairs=%d\n",
           name, rounds, r.max_eps, r.max_eps > thresh ? "BIASED" : "random",
           12 + r.in_bit / 32, r.in_bit % 32, r.out_bit / 32, r.out_bit % 32, r.n_sig);
}

#endif
