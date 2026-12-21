/* Rotation-set search for KCI-20 spec v0.4 (draft, Q20), and checks of a rotation table.
 *
 * Why: the first analysis found that the 3-round single-bit differential bias
 * depends only on the first three loops of the deck, and that some v0.3 loops (0 and 4) and some mixtures of loops are
 * much weaker than ChaCha there. The 3-round bias is the starting point of the PNB attacks on reduced-round ChaCha.
 *
 * Criterion (the v0.4 filter): for EVERY deck start (s0, s1, s2) in 8^3 = 512, the 3-round max |eps| must not exceed
 * ChaCha's, measured with the same samples and seeds. The 3-round bias of a deck is fully determined by its start, so
 * checking all 512 starts covers every one of the 8^20 decks for this metric.
 *
 * Search (deterministic):
 *   Loops are filled in order 0..7. For loop s, first try the v0.3 set (keep what is already good), then candidates
 *   drawn from splitmix64 seeded with the loop's packed vector packed[s] (the 2023 KCI loop heritage, spec 4.3), under the
 *   spec 4.3 rules. A candidate is accepted when every start made of it and the loops accepted so far passes the criterion.
 *
 *   usage: build/kci_rotsearch starts|search|verify|verify-v04|verify-v06d|retune|retune2|retune3|verify3 [log2_samples [tolerance]]
 *          build/kci_rotsearch verify-table TABLE [log2_samples [tolerance]]
 *          verify-table: the `verify-v06d` checks and output for any table: TABLE is v05, v06c, v06d or an explicit
 *                   "a,b,c,d;..." (8 loops of 4 rotations, each 1..31; no rule of spec 4.3 is applied). For measuring candidate
 *                   tables against the 3-round bias bar without editing the library's table. Here log2_samples (1..40) and
 *                   tolerance (> 0) must be plain numbers with nothing after them, or nothing is measured (exit 2).
 *          retune: the D-034 re-search from loop 4 with the 16 rule (rho1/rho3 must include 16).
 *          retune2: the D-035 re-search from loop 0 on the D-034 table, adding rho1 = 8 for every loop.
 *          retune3: the v0.6 re-search (D-053, D-061) from loop 0 on the v0.5 table: retune2's rules and forward criterion, plus the
 *                   backward criterion selected by E-022: every backward triple's `diff` no weaker than ChaCha20's, at both parities.
 *          verify3: the backward criterion of the v0.5 table (all 512 triples, both parities).
 *          verify: checks of the v0.5 table (= the D-035 output, D-036); verify-v04: the same checks of the v0.4 table.
 *          verify-v06d: the same checks of the library's table (kci_loop_rot = v0.6, the frozen v06d), printing every start's
 *                   3-round max|eps| before the summary (E-028, the v0.6 table's turn through the v0.5 bias bar).
 *          starts: 3-round bias of all 512 starts of the v0.3 table; search: run the search and print the new table;
 *          tolerance (default 1.0): the bar is tolerance x ChaCha's bias,
 *          which allows for the estimation noise when deciding whether to keep a v0.3 set.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "analysis_common.h"

#define SEED3 0xC0FFEEull + 3          /* same seed as kci_diffbias for 3 rounds */

static int all[NIN];

static double bias_start(const uint8_t table[KCI_LOOPS][4], int a, int b, int c, int rounds, int logn) {
    uint8_t deck[KCI_ROUNDS];
    for (int r = 0; r < KCI_ROUNDS; r++) deck[r] = (uint8_t)((int[]){a, b, c}[r < 3 ? r : 2]);
    sched S;
    sched_from_table(&S, table, deck);
    return measure(&S, rounds, logn, all, NIN, SEED3 + (uint64_t)(rounds - 3)).max_eps;
}

static double chacha_bias(int rounds, int logn) {
    sched S;
    sched_chacha(&S);
    return measure(&S, rounds, logn, all, NIN, SEED3 + (uint64_t)(rounds - 3)).max_eps;
}

/* spec 4.3 rules */
static int valid(const uint8_t p[4]) {
    if (p[0] % 8 || p[2] % 8 || p[0] == p[2] || p[0] < 8 || p[0] > 24 || p[2] < 8 || p[2] > 24) return 0;
    if (p[1] % 8 == 0 || p[3] % 8 == 0 || p[1] == p[3] || p[1] > 31 || p[3] > 31) return 0;
    return (p[1] | p[3]) & 1;
}

/* D-034, the 16 rule: the byte rotations rho1/rho3 must include 16 (8/24 pairs give 3-round trails of weight 10, Session 03) */
static int has16(const uint8_t p[4]) { return p[0] == 16 || p[2] == 16; }

/* all 512 starts: distribution, worst, worst per loop; each_start also prints every start's value (E-028) */
static void table_starts(const uint8_t table[KCI_LOOPS][4], int logn, double t, int worst_start[3], int each_start) {
    double worst = 0, per_loop[KCI_LOOPS] = {0};
    int wa = 0, wb = 0, wc = 0, over = 0, hist[8] = {0};
    for (int a = 0; a < 8; a++) for (int b = 0; b < 8; b++) for (int c = 0; c < 8; c++) {
        double e = bias_start(table, a, b, c, 3, logn);
        if (each_start) printf("  start (%d,%d,%d) 3-round max|eps| = %.4f%s\n", a, b, c, e, e > t ? "  ABOVE the bar" : "");
        if (e > t) over++;
        int h = (int)(e / 0.1); hist[h > 7 ? 7 : h]++;
        if (e > worst) { worst = e; wa = a; wb = b; wc = c; }
        if (e > per_loop[a]) per_loop[a] = e;
        if (e > per_loop[b]) per_loop[b] = e;
        if (e > per_loop[c]) per_loop[c] = e;
    }
    if (worst_start) { worst_start[0] = wa; worst_start[1] = wb; worst_start[2] = wc; }
    printf("  starts above the bar (%.4f): %d of 512; worst start (%d,%d,%d) = %.4f\n", t, over, wa, wb, wc, worst);
    printf("  histogram of 3-round max|eps|:");
    for (int h = 0; h < 8; h++) printf("  %.1f-%.1f: %d", h / 10.0, h == 7 ? 1.0 : (h + 1) / 10.0, hist[h]);
    printf("\n  worst start containing each loop:");
    for (int s = 0; s < KCI_LOOPS; s++) printf("  %d: %.3f", s, per_loop[s]);
    printf("\n");
}

static const uint8_t V03[KCI_LOOPS][4] = {
    {24, 4, 8, 13}, {8, 11, 16, 25}, {8, 5, 16, 10}, {16, 3, 24, 31},
    {8, 29, 24, 10}, {24, 25, 16, 18}, {16, 21, 24, 30}, {8, 22, 16, 27},
};
/* the search result (filled in after running `search`; see the spec v0.4 draft) */
/* v0.5 (D-036): output of `retune` then `retune2` below; rho1 = 8, rho3 = 16 for every loop */
static const uint8_t V05[KCI_LOOPS][4] = {
    {8, 13, 16, 14}, {8, 11, 16, 25}, {8, 5, 16, 10}, {8, 13, 16, 2},
    {8, 10, 16, 1}, {8, 3, 16, 30}, {8, 4, 16, 25}, {8, 12, 16, 1},
};
static const uint8_t V04[KCI_LOOPS][4] = {   /* `search 14` (strict, tolerance 1.0), 2026-11-27 */
    {16, 3, 24, 27}, {8, 11, 16, 25}, {8, 5, 16, 10}, {8, 13, 16, 2},
    {8, 14, 24, 17}, {8, 3, 16, 14}, {8, 4, 16, 25}, {8, 12, 16, 1},
};

/* ---- v0.6 backward criterion (E-022 proxy `diff`, D-061) ----
 * diff = mean over the 256 key bits i and the 512 state bits j of P(bit j of the round-r state flips) when key bit i is flipped
 * through the inverse rounds R-1..r (u uniform, x_w uniform, flip applied as u + (x_w - x^_w)); full diffusion = 0.5. Lower = more
 * key bits pass the inversion unchanged = cheaper PNB attacks (E-022: Spearman +0.63 with the measured 6-round cost, both prefixes).
 * Same procedure and seeds as `kci_compare backproxy` (tools/analysis/kci_compare.c, bp_measure), so verify3 at parity 3 reproduces
 * docs/data/2026-12-10-x86_64/backproxy-r6-r3.txt. Parity 3: rounds 3..5 inverted from 6 (R 6, r 3); parity 4: rounds 4..6 from 7. */
static const int BQ[2][4][4] = { {{0, 4, 8, 12}, {1, 5, 9, 13}, {2, 6, 10, 14}, {3, 7, 11, 15}},
                                 {{0, 5, 10, 15}, {1, 6, 11, 12}, {2, 7, 8, 13}, {3, 4, 9, 14}} };
static inline uint32_t brr(uint32_t x, int n) { n &= 31; return n ? (x >> n) | (x << (32 - n)) : x; }
static void b_inv(uint32_t x[16], const sched *S, int r) {
    const uint8_t *q = S->rot[r];
    for (int i = 0; i < 4; i++) {
        uint32_t *a = &x[BQ[r & 1][i][0]], *b = &x[BQ[r & 1][i][1]], *c = &x[BQ[r & 1][i][2]], *d = &x[BQ[r & 1][i][3]];
        *b = brr(*b, q[3]); *b ^= *c; *c -= *d;  *d = brr(*d, q[2]); *d ^= *a; *a -= *b;
        *b = brr(*b, q[1]); *b ^= *c; *c -= *d;  *d = brr(*d, q[0]); *d ^= *a; *a -= *b;
    }
    x[r & 3] ^= S->rc[r];
}
static double b_diff(const sched *S, int R, int r, int logn, uint64_t seed) {
    const long n = 1L << logn;
    double fl = 0;
    #pragma omp parallel for schedule(dynamic, 4) reduction(+:fl)
    for (int i = 0; i < 256; i++) {
        uint64_t rs = seed ^ ((uint64_t)(i + 1) * 0x9e3779b97f4a7c15ull), tot = 0;
        const int w = 4 + i / 32; const uint32_t bit = 1u << (i % 32);
        for (long k = 0; k < n; k++) {
            uint32_t a[16], b[16];
            for (int j = 0; j < 16; j += 2) { uint64_t v = splitmix(&rs); a[j] = (uint32_t)v; a[j + 1] = (uint32_t)(v >> 32); }
            const uint32_t xw = (uint32_t)splitmix(&rs);
            memcpy(b, a, 64); b[w] += xw - (xw ^ bit);
            for (int q = R - 1; q >= r; q--) { b_inv(a, S, q); b_inv(b, S, q); }
            for (int j = 0; j < 16; j++) tot += (uint64_t)__builtin_popcount(a[j] ^ b[j]);
        }
        fl += (double)tot / (double)n;
    }
    return fl / (256.0 * 512.0);
}
#define BLOGN 12
static double chacha_bdiff[2];                                  /* parity 3, parity 4 */
static double triple_bdiff(const uint8_t table[KCI_LOOPS][4], int par, int a, int b, int c) {
    const int r = par ? 4 : 3, R = r + 3, t = 64 * a + 8 * b + c;  /* t = pnbback / backproxy numbering (round r most significant) */
    uint8_t deck[KCI_ROUNDS]; memset(deck, 0, sizeof deck);
    deck[r] = (uint8_t)a; deck[r + 1] = (uint8_t)b; deck[r + 2] = (uint8_t)c;
    sched S; sched_from_table(&S, table, deck);
    return b_diff(&S, R, r, BLOGN, 0xb000 + (uint64_t)t + ((uint64_t)par << 16));
}
static void bchacha(void) {
    sched S; sched_chacha(&S);
    chacha_bdiff[0] = b_diff(&S, 6, 3, BLOGN, 0xb0c4);
    chacha_bdiff[1] = b_diff(&S, 7, 4, BLOGN, 0xb0c4 + (1ull << 16));
}
/* every triple made of loops 0..s that contains s (both parities): diff >= ChaCha20's */
static int baccept(const uint8_t table[KCI_LOOPS][4], int s, double *worst) {
    *worst = 1.0;
    for (int par = 0; par < 2; par++)
        for (int a = 0; a <= s; a++) for (int b = 0; b <= s; b++) for (int c = 0; c <= s; c++) {
            if (a != s && b != s && c != s) continue;
            const double d = triple_bdiff(table, par, a, b, c) - chacha_bdiff[par];
            if (d < *worst) *worst = d;
            if (d < 0) return 0;
        }
    return 1;
}
static void table_back(const uint8_t table[KCI_LOOPS][4]) {
    for (int par = 0; par < 2; par++) {
        int below = 0, per[3][KCI_LOOPS] = {{0}}; double mn = 1, mx = 0; int wt = 0;
        for (int t = 0; t < 512; t++) {
            const int a = t / 64, b = t / 8 % 8, c = t % 8;
            const double d = triple_bdiff(table, par, a, b, c);
            if (d < chacha_bdiff[par]) { below++; per[0][a]++; per[1][b]++; per[2][c]++; }
            if (d < mn) { mn = d; wt = t; }
            if (d > mx) mx = d;
        }
        printf("  parity %d: ChaCha20 diff %.4f; triples below: %d of 512; KCI range %.4f..%.4f, worst triple (%d,%d,%d)\n",
               par ? 4 : 3, chacha_bdiff[par], below, mn, mx, wt / 64, wt / 8 % 8, wt % 8);
        printf("    below, by loop at positions 1/2/3:");
        for (int l = 0; l < KCI_LOOPS; l++) printf("  %d: %d/%d/%d", l, per[0][l], per[1][l], per[2][l]);
        printf("\n");
        fflush(stdout);
    }
}

/* does every start built from loops 0..s (with loop s = cand) pass? Constant start first: it fails most often. */
static int accept(uint8_t table[KCI_LOOPS][4], int s, const uint8_t cand[4], int logn, double t, double *worst) {
    memcpy(table[s], cand, 4);
    *worst = bias_start((const uint8_t (*)[4])table, s, s, s, 3, logn);
    if (*worst > t) return 0;
    for (int a = 0; a <= s; a++) for (int b = 0; b <= s; b++) for (int c = 0; c <= s; c++) {
        if ((a != s && b != s && c != s) || (a == s && b == s && c == s)) continue;
        double e = bias_start((const uint8_t (*)[4])table, a, b, c, 3, logn);
        if (e > *worst) *worst = e;
        if (e > t) return 0;
    }
    return 1;
}

/* Re-run the search from loop `from` on the table `base` with the D-034 16 rule (and, if rho1_8, the D-035 rule rho1 = 8). Loops before
 * `from` keep their sets; from it on, each loop first tries its current set (as v0.4 first tried v0.3), then its own candidate sequence.
 * A candidate equal to any other loop's current set is skipped. */
static int rule_ok(const uint8_t p[4], int rho1_8) { return has16(p) && (!rho1_8 || p[0] == 8); }

static int back_rule = 0;                                       /* retune3: also the backward criterion */
static int full_accept(uint8_t table[KCI_LOOPS][4], int s, const uint8_t cand[4], int logn, double t, double *w, double *bw) {
    *bw = 0;
    if (!accept(table, s, cand, logn, t, w)) return 0;           /* leaves table[s] = cand */
    return !back_rule || baccept((const uint8_t (*)[4])table, s, bw);
}
static int retune(const uint8_t base[KCI_LOOPS][4], const char *base_name, int from, int rho1_8, int logn, double t) {
    uint8_t table[KCI_LOOPS][4];
    memcpy(table, base, sizeof table);
    printf("# retune from loop %d on the %s table; rules: 16 rule%s%s\n", from, base_name, rho1_8 ? ", rho1 = 8" : "",
           back_rule ? ", backward diff >= ChaCha20 at both parities" : "");
    for (int s = from; s < KCI_LOOPS; s++) {
        double w, bw;
        const uint8_t *b = base[s];
        if (rule_ok(b, rho1_8) && full_accept(table, s, b, logn, t, &w, &bw)) {
            printf("  loop %d: kept %s set {%d,%d,%d,%d}, worst start %.4f, worst backward margin %+.4f\n", s, base_name, b[0], b[1], b[2], b[3], w, bw);
            continue;
        }
        printf("  loop %d: %s set {%d,%d,%d,%d} %s; searching\n", s, base_name, b[0], b[1], b[2], b[3],
               !rule_ok(b, rho1_8) ? "breaks a rule" : w > t ? "fails the bias rule" : "fails the backward rule");
        memcpy(table[s], b, 4);
        uint64_t seed = kci_loop_packed[s];
        int tried = 0, found = 0;
        while (!found && tried < 5000) {
            uint64_t v = splitmix(&seed);
            uint8_t c[4] = {(uint8_t)(8 * (1 + v % 3)), (uint8_t)(1 + (v >> 8) % 31),
                            (uint8_t)(8 * (1 + (v >> 16) % 3)), (uint8_t)(1 + (v >> 24) % 31)};
            if (!valid(c) || !rule_ok(c, rho1_8)) continue;
            int dup = 0;
            for (int j = 0; j < KCI_LOOPS; j++) dup |= j != s && memcmp(table[j], c, 4) == 0;
            if (dup) continue;
            tried++;
            if (full_accept(table, s, c, logn, t, &w, &bw)) {
                printf("  loop %d: candidate %d (of the sets meeting the rules) {%d,%d,%d,%d} accepted, worst start %.4f, worst backward margin %+.4f\n",
                       s, tried, c[0], c[1], c[2], c[3], w, bw);
                found = 1;
            } else {
                printf("  loop %d: candidate %d {%d,%d,%d,%d} fails (%s %.4f)\n", s, tried, c[0], c[1], c[2], c[3],
                       w > t ? "forward" : "backward", w > t ? w : bw);
            }
            fflush(stdout);
        }
        if (!found) { printf("  loop %d: no candidate in %d passed; stop\n", s, tried); return 1; }
    }
    printf("\n## retuned table\n");
    for (int s = 0; s < KCI_LOOPS; s++) printf("  {%d, %d, %d, %d},\n", table[s][0], table[s][1], table[s][2], table[s][3]);
    printf("\n## retuned table, all 512 starts\n");
    table_starts((const uint8_t (*)[4])table, logn, t, NULL, 0);
    if (back_rule) { printf("\n## retuned table, backward criterion, all 512 triples\n"); table_back((const uint8_t (*)[4])table); }
    return 0;
}

/* the checks of one table: all 512 starts at 3 rounds, the worst start at 4 rounds, the eight constant decks at 4 rounds */
static int verify_table(const uint8_t T[KCI_LOOPS][4], const char *name, int logn, double t, int each_start) {
    printf("\n## %s table, all 512 starts\n", name);
    int ws[3];
    table_starts(T, logn, t, ws, each_start);
    printf("\n## worst start (%d,%d,%d) at 4 rounds, N = 2^%d\n", ws[0], ws[1], ws[2], logn + 6);
    printf("  r=4 max|eps| = %.4f (threshold %.4f); ChaCha r=4 = %.4f\n", bias_start(T, ws[0], ws[1], ws[2], 4, logn + 6),
           6.0 / sqrt((double)(1L << (logn + 6))), chacha_bias(4, logn + 6));
    printf("\n## %s constant decks, 4 rounds (N = 2^%d)\n", name, logn);
    for (int s = 0; s < KCI_LOOPS; s++)
        printf("  loop %d x20: r=4 max|eps| = %.4f (threshold %.4f)\n", s, bias_start(T, s, s, s, 4, logn), 6.0 / sqrt((double)(1L << logn)));
    printf("  chacha:      r=4 max|eps| = %.4f\n", chacha_bias(4, logn));
    return 0;
}

/* verify-table is for registered runs, so a mistyped sample count or tolerance is refused, not measured at another N: the count is
 * digits only and 1..40, the tolerance digits with at most one '.' and above 0, and nothing follows them. The older modes keep
 * atoi/atof as they were, so no record of theirs changes. */
static int counts_ok(int argc, char **argv) {
    if (argc > 5) return 0;
    if (argc > 3) {
        const char *s = argv[3];
        if (!*s || strlen(s) > 2 || strspn(s, "0123456789") != strlen(s) || atoi(s) < 1 || atoi(s) > 40) return 0;
    }
    if (argc > 4) {
        const char *s = argv[4], *dot = strchr(s, '.');
        if (!*s || strlen(s) > 12 || strspn(s, "0123456789.") != strlen(s) || (dot && strchr(dot + 1, '.')) || !(atof(s) > 0)) return 0;
    }
    return 1;
}

int main(int argc, char **argv) {
    const char *mode = argc > 1 ? argv[1] : "starts";
    /* verify-table takes the table before the sample count; it is read before anything is measured */
    const int given = strcmp(mode, "verify-table") == 0, n0 = given ? 3 : 2;
    static uint8_t explicit_table[KCI_LOOPS][4];
    const uint8_t (*given_table)[4] = NULL;
    if (given) {
        const char *spec = argc > 2 ? argv[2] : "";
        if (!strcmp(spec, "v05")) given_table = kci_table_v05;
        else if (!strcmp(spec, "v06c")) given_table = kci_table_v06c;
        else if (!strcmp(spec, "v06d")) given_table = kci_table_v06d;
        else if (parse_table(spec, explicit_table)) given_table = (const uint8_t (*)[4])explicit_table;
        else { fprintf(stderr, "kci_rotsearch: verify-table v05 | v06c | v06d | a,b,c,d;... (8 loops of 4, each 1..31)\n"); return 2; }
    }
    if (given && !counts_ok(argc, argv)) {
        fprintf(stderr, "kci_rotsearch: verify-table TABLE [log2_samples 1..40 [tolerance > 0]]: digits only, nothing after them\n");
        return 2;
    }
    const int logn = argc > n0 ? atoi(argv[n0]) : 14;
    const double tol = argc > n0 + 1 ? atof(argv[n0 + 1]) : 1.0;      /* bar = tol x ChaCha's bias */
    for (int i = 0; i < NIN; i++) all[i] = i;
    const double t = tol * chacha_bias(3, logn);
    printf("# KCI-20 rotation search, mode %s, N = 2^%d; bar = %.2f x ChaCha's 3-round max|eps| = %.4f\n", mode, logn, tol, t);

    if (strcmp(mode, "starts") == 0) {
        printf("\n## v0.3 table, all 512 starts\n");
        table_starts(V03, logn, t, NULL, 0);
        return 0;
    }
    if (strcmp(mode, "search") == 0) {
        uint8_t table[KCI_LOOPS][4];
        memset(table, 0, sizeof table);
        for (int s = 0; s < KCI_LOOPS; s++) {
            double w;
            if (accept(table, s, V03[s], logn, t, &w)) {
                printf("  loop %d: kept v0.3 set {%d,%d,%d,%d}, worst start %.4f\n", s, V03[s][0], V03[s][1], V03[s][2], V03[s][3], w);
                continue;
            }
            printf("  loop %d: v0.3 set {%d,%d,%d,%d} fails (%.4f); searching\n", s, V03[s][0], V03[s][1], V03[s][2], V03[s][3], w);
            uint64_t seed = kci_loop_packed[s];
            int tried = 0, found = 0;
            while (!found && tried < 5000) {
                uint64_t v = splitmix(&seed);
                uint8_t c[4] = {(uint8_t)(8 * (1 + v % 3)), (uint8_t)(1 + (v >> 8) % 31),
                                (uint8_t)(8 * (1 + (v >> 16) % 3)), (uint8_t)(1 + (v >> 24) % 31)};
                if (!valid(c)) continue;
                int dup = 0;
                for (int j = 0; j < s; j++) dup |= memcmp(table[j], c, 4) == 0;
                if (dup) continue;
                tried++;
                if (accept(table, s, c, logn, t, &w)) {
                    printf("  loop %d: candidate %d {%d,%d,%d,%d} accepted, worst start %.4f\n", s, tried, c[0], c[1], c[2], c[3], w);
                    found = 1;
                }
            }
            if (!found) { printf("  loop %d: no candidate in %d passed; stop\n", s, tried); return 1; }
        }
        printf("\n## new table\n");
        for (int s = 0; s < KCI_LOOPS; s++) printf("  {%d, %d, %d, %d},\n", table[s][0], table[s][1], table[s][2], table[s][3]);
        printf("\n## new table, all 512 starts\n");
        table_starts((const uint8_t (*)[4])table, logn, t, NULL, 0);
        return 0;
    }
    if (strcmp(mode, "verify") == 0 || strcmp(mode, "verify-v04") == 0 || strcmp(mode, "verify-v06d") == 0) {
        const int old = strcmp(mode, "verify-v04") == 0, lib = strcmp(mode, "verify-v06d") == 0;
        const uint8_t (*T)[4] = lib ? kci_loop_rot : old ? V04 : V05;
        return verify_table(T, lib ? "v0.6 (v06d, the library's kci_loop_rot)" : old ? "v0.4" : "v0.5", logn, t, lib);
    }
    if (given) {
        char name[160];
        int n = snprintf(name, sizeof name, "given (");
        for (int s = 0; s < KCI_LOOPS; s++)
            n += snprintf(name + n, sizeof name - (size_t)n, "%s%d,%d,%d,%d", s ? ";" : "",
                          given_table[s][0], given_table[s][1], given_table[s][2], given_table[s][3]);
        snprintf(name + n, sizeof name - (size_t)n, ")");
        return verify_table(given_table, name, logn, t, 1);
    }
    if (strcmp(mode, "retune") == 0)      /* D-034: from loop 4 on the v0.4 table, 16 rule */
        return retune(V04, "v0.4", 4, 0, logn, t);
    if (strcmp(mode, "retune2") == 0) {   /* D-035: from loop 0 on the D-034 table, 16 rule and rho1 = 8 */
        uint8_t base[KCI_LOOPS][4];
        memcpy(base, V04, sizeof base);
        memcpy(base[4], (uint8_t[4]){8, 10, 16, 1}, 4);
        memcpy(base[5], (uint8_t[4]){8, 3, 16, 30}, 4);
        return retune((const uint8_t (*)[4])base, "D-034", 0, 1, logn, t);
    }
    if (strcmp(mode, "retune3") == 0 || strcmp(mode, "verify3") == 0) {   /* v0.6: D-053, D-061 */
        bchacha();
        if (mode[0] == 'v') { printf("\n## v0.5 table, backward criterion (diff, 2^%d samples per key bit)\n", BLOGN); table_back(V05); return 0; }
        back_rule = 1;
        return retune(V05, "v0.5", 0, 1, logn, t);
    }
    fprintf(stderr, "usage: kci_rotsearch starts|search|verify|verify-v04|verify-v06d|retune|retune2|retune3|verify3 [log2_samples [tolerance]]\n"
                    "       kci_rotsearch verify-table v05|v06c|v06d|a,b,c,d;... [log2_samples [tolerance]]\n");
    return 2;
}
