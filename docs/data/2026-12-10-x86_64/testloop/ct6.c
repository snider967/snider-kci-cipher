/* symmetric two-key timing test: keys A and B drawn the same way, separate fresh output buffers, classes interleaved at random */
#include <kci/kci.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <x86intrin.h>
static uint64_t s = 0x1234567;
static uint64_t rnd(void) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
static void fill(uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) p[i] = (uint8_t)rnd(); }
#define N 1000000
static uint64_t t[N]; static uint8_t cls[N];
static int cmpu(const void *x, const void *y) { uint64_t a = *(const uint64_t *)x, b = *(const uint64_t *)y; return a < b ? -1 : a > b; }
int main(int argc, char **argv) {
    const int len = argc > 1 ? atoi(argv[1]) : 16, sameout = argc > 2 && argv[2][0] == 's';
    static kci_key kk[2]; static uint8_t buf[4096], out[2][4096 + 64], tag[2][16], nonce[12], key[32];
    if (argc > 3) s = strtoull(argv[3], 0, 0);
    printf("len %d %s\n", len, sameout ? "shared output buffer" : "separate output buffers");
    for (int rep = 0; rep < 6; rep++) {
        for (int j = 0; j < 2; j++) { fill(key, 32); kci_key_setup(&kk[j], key); }
        fill(nonce, 12); fill(buf, sizeof buf);
        for (long i = 0; i < N; i++) {
            int c = cls[i] = rnd() & 1, o = sameout ? 0 : c;
            unsigned aux; uint64_t t0 = __rdtscp(&aux);
            kci_aead_encrypt(out[o], tag[o], buf, (size_t)len, NULL, 0, &kk[c], nonce);
            t[i] = __rdtscp(&aux) - t0;
        }
        uint64_t *srt = malloc(sizeof t); memcpy(srt, t, sizeof t); qsort(srt, N, sizeof *srt, cmpu);
        uint64_t crop = srt[N * 9 / 10]; free(srt);
        double n[2] = {0}, m[2] = {0}, q[2] = {0};
        for (long i = 0; i < N; i++) if (t[i] <= crop) { int c = cls[i]; n[c]++; double d = t[i] - m[c]; m[c] += d / n[c]; q[c] += d * (t[i] - m[c]); }
        double tt = (m[0] - m[1]) / sqrt(q[0] / (n[0] - 1) / n[0] + q[1] / (n[1] - 1) / n[1]);
        printf("  rep %d: key A %.2f  key B %.2f cyc  t = %+.2f\n", rep, m[0], m[1], tt);
    }
    return 0;
}
