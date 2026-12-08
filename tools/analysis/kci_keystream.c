/* kci_keystream: raw keystream for external statistical batteries (B8: PractRand, TestU01).
 *   kci_keystream CIPHER ROUNDS SEED [BYTES]     write keystream to stdout (BYTES omitted: endless), for PractRand stdin
 *   kci_keystream --testu01 BATTERY CIPHER ROUNDS SEED   run TestU01 (small | crush | bigcrush | rabbit) in-process
 * CIPHER: kci (key-dealt deck, raw-mode constants, as kci_raw_init) | chacha (ChaCha20 rotations, RFC constants, rc = 0).
 * One key (from SEED via splitmix64), nonce 0, counter from 1, block = core(R rounds) with feed-forward, little-endian words.
 * At ROUNDS = 20 the kci stream is cross-checked against the library's kci_raw_init/kci_stream_xor before any output.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "analysis_common.h"
#include "kci/kci.h"
#ifdef KCI_TESTU01
#include "unif01.h"
#include "bbattery.h"
#endif

static sched S;
static uint32_t X[16];             /* input block: constants, key, counter, nonce */
static int ROUNDS;
static uint32_t buf[16];
static int pos = 16;

static void next_block(void)
{
    kci_core(buf, X, (const uint8_t (*)[4])S.rot, S.rc, ROUNDS);
    X[12]++;
    if (X[12] == 0) X[13]++;       /* long runs: carry into the first nonce word (stream stays distinct) */
    pos = 0;
}

static uint32_t next32(void) { if (pos == 16) next_block(); return buf[pos++]; }

static void setup(const char *cipher, int rounds, uint64_t seed)
{
    uint8_t key[32];
    uint64_t rs = seed;
    for (int i = 0; i < 32; i += 8) { uint64_t v = splitmix(&rs); memcpy(key + i, &v, 8); }
    ROUNDS = rounds;
    if (!strcmp(cipher, "chacha")) sched_chacha(&S);
    else if (!strcmp(cipher, "kci")) {
        uint8_t deck[KCI_ROUNDS];
        kci_shuffle_deck(deck, key);
        sched_from_deck(&S, deck);
        for (int i = 0; i < 4; i++) S.c[i] = kci_raw_const[i];
    } else { fprintf(stderr, "cipher must be kci or chacha\n"); exit(2); }
    memcpy(X, S.c, 16);
    for (int i = 0; i < 8; i++) X[4 + i] = kci_load32(key + 4 * i);
    X[12] = 1; X[13] = X[14] = X[15] = 0;
    if (!strcmp(cipher, "kci") && rounds == KCI_ROUNDS) {          /* cross-check against the library */
        kci_key k; kci_stream st; uint8_t nonce[12] = {0}, ref[1024] = {0}, mine[1024];
        kci_key_setup(&k, key); kci_raw_init(&st, &k, nonce);
        kci_stream_xor(&st, ref, ref, sizeof ref);
        for (int i = 0; i < 256; i++) { uint32_t w = next32(); memcpy(mine + 4 * i, &w, 4); }
        if (memcmp(ref, mine, sizeof ref)) { fprintf(stderr, "kci_keystream: cross-check against the library FAILED\n"); exit(1); }
        X[12] = 1; X[13] = 0; pos = 16;
        kci_key_wipe(&k); kci_stream_wipe(&st);
    }
}

#ifdef KCI_TESTU01
static unsigned long u01_bits(void *p, void *s) { (void)p; (void)s; return next32(); }
static double u01_double(void *p, void *s) { (void)p; (void)s; return next32() * (1.0 / 4294967296.0); }
static void u01_write(void *s) { (void)s; printf("kci_keystream state\n"); }
#endif

int main(int argc, char **argv)
{
#ifdef KCI_TESTU01
    if (argc >= 6 && !strcmp(argv[1], "--testu01")) {
        setup(argv[3], atoi(argv[4]), strtoull(argv[5], NULL, 0));
        char name[64]; snprintf(name, sizeof name, "%s-R%d-seed%s", argv[3], ROUNDS, argv[5]);
        unif01_Gen g = { NULL, NULL, name, u01_double, u01_bits, u01_write };
        if (!strcmp(argv[2], "small")) bbattery_SmallCrush(&g);
        else if (!strcmp(argv[2], "crush")) bbattery_Crush(&g);
        else if (!strcmp(argv[2], "bigcrush")) bbattery_BigCrush(&g);
        else if (!strcmp(argv[2], "rabbit")) bbattery_Rabbit(&g, 1048576.0 * 8 * 256);
        else { fprintf(stderr, "battery: small | crush | bigcrush | rabbit\n"); return 2; }
        return 0;
    }
#endif
    if (argc < 4) {
        fprintf(stderr, "usage: kci_keystream kci|chacha ROUNDS SEED [BYTES]%s\n",
#ifdef KCI_TESTU01
                " | --testu01 small|crush|bigcrush|rabbit kci|chacha ROUNDS SEED"
#else
                ""
#endif
        );
        return 2;
    }
    setup(argv[1], atoi(argv[2]), strtoull(argv[3], NULL, 0));
    unsigned long long left = argc > 4 ? strtoull(argv[4], NULL, 0) : ~0ull;
    static uint32_t out[4096];
    while (left) {
        for (int i = 0; i < 4096; i++) out[i] = next32();
        size_t n = left < sizeof out ? (size_t)left : sizeof out;
        if (fwrite(out, 1, n, stdout) != n) return 0;          /* reader closed the pipe */
        left -= n;
    }
    return 0;
}
