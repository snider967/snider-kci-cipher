/* Exhaustive bounded check of kci_stream_xor's keystream accounting (src/core/kci_stream.c, included below and run as is).
 * Build and run: sh tests/formal/run.sh (see .claude/skills/verify-kci-stream/SKILL.md).
 *
 * Properties, for every case in the scope below:
 *   P1 byte p of the stream (counted over all calls) is in[p] XOR keystream byte p % B of block ctr0 + p / B:
 *      no keystream byte is used twice, skipped or taken from the wrong block, and no input byte from the wrong place;
 *   P2 no block counter at or past 2^32 is computed (the 32-bit counter never wraps), and next_ctr stays <= 2^32;
 *   P3 a call returns KCI_ERR_LIMIT exactly when it would run past the last counter, and then writes nothing.
 *
 * Why the values can be exact: every stream position in scope is < 65536, and keystream byte (block ctr0 + j, byte i) is
 * tagged with its own position j * B + i (passes 1-2: low and high byte, input zero), so out[p] must equal tag(p): any wrong
 * keystream byte shows. Passes 3-4 tag the input bytes the same way with keystream zero: any wrong input byte shows.
 * kci_stream_xor never branches on data bytes, only on lengths, counters and the SIMD choice, so other values behave
 * the same.
 *
 * Replaced, by their documented contracts in src/core/kci_internal.h (the only parts not checked):
 *   kci_block_words (one keystream block, renamed to model_block_words), kci_avx2_xor / kci_neon_xor ("computes blocks ctr .. ctr + (GROUP/B) *
 *   ceil(len / GROUP) - 1; if len % B != 0 the last, partly used block's keystream goes to last[]"),
 *   kci_simd_available (both answers enumerated for x86-64; always 1 for NEON), kci_wipe (no-op). kci_simd_xor stands for
 *   kci_avx2_xor or kci_neon_xor, whichever the build has.
 *
 * Scope, set by run.sh:
 *   SCALED build: block B = 4 bytes and SIMD sizes scaled in blocks (AVX2: group 8 blocks, SIMD from B + 1 bytes, no
 *     scalar tail; NEON: group 4 blocks, SIMD from 2B + 1, scalar tail up to 2B). Every (l1, l2, l3) with
 *     l1 + l2 + l3 <= 25 blocks, as call lengths in bytes.
 *   REAL build: B = 64 and the library's own SIMD sizes. Every (l1, l2, l3) from the edge lengths in EDGE below.
 *   Both: start counter ctr0 = 0, 1, and every value from 2^32 - 40 to 2^32 - 1. kci_stream_xor uses ctr0 only in
 *     comparisons with 2^32, so for streams of at most 25 + 8 blocks, any ctr0 below 2^32 - 40 behaves as ctr0 = 0.
 *   Both: SIMD available yes / no (AVX2 build); NEON build: always on, as in the library. Pass 1-4 values identify
 *   stream positions below 65536; the longest stream in scope is 3 * 513 bytes. */
#include "kci_internal.h"
#include <stdio.h>
#include <stdlib.h>

/* The SIMD path under check: -DPATH_NEON models the AArch64 build (NEON always on, 4-block groups) on any host; otherwise
 * the x86-64 build (AVX2 chosen at run time, 8-block groups; "no" also covers the portable build). kci_stream.c reaches
 * SIMD only through kci_simd_available / kci_simd_xor, renamed here to the contract model below. */
#ifdef PATH_NEON
#define MODEL_NEON 1
#else
#define MODEL_NEON 0
#endif
#undef KCI_HAVE_NEON
#define KCI_HAVE_NEON MODEL_NEON
#undef KCI_SIMD_GROUP_BYTES
#undef KCI_SIMD_MIN_BYTES
#undef KCI_SIMD_TAIL_SCALAR
#ifdef SCALED
#undef KCI_BLOCK_BYTES
#define KCI_BLOCK_BYTES 4
#endif
#if MODEL_NEON   /* library values, kci_internal.h: 256, 129, 128 = 4 blocks, 2 blocks + 1, 2 blocks */
#define KCI_SIMD_GROUP_BYTES (4 * KCI_BLOCK_BYTES)
#define KCI_SIMD_MIN_BYTES   (2 * KCI_BLOCK_BYTES + 1)
#define KCI_SIMD_TAIL_SCALAR (2 * KCI_BLOCK_BYTES)
#else            /* library values: 512, 65, 0 = 8 blocks, 1 block + 1, 0 */
#define KCI_SIMD_GROUP_BYTES (8 * KCI_BLOCK_BYTES)
#define KCI_SIMD_MIN_BYTES   (KCI_BLOCK_BYTES + 1)
#define KCI_SIMD_TAIL_SCALAR 0
#endif
static int model_simd_available(void);
static void model_simd_xor(uint8_t *out, const uint8_t *in, size_t len, const kci_key *k, const uint32_t nonce[3], uint32_t ctr, uint8_t *last);
#define kci_simd_available model_simd_available
#define kci_simd_xor model_simd_xor
static void model_block_words(uint8_t *out, const kci_key *k, uint32_t ctr, const uint32_t nonce[3], uint32_t scratch[32]);
#define kci_block_words model_block_words
#include "../../src/core/kci_stream.c"

#define B KCI_BLOCK_BYTES
#define CTR_END ((uint64_t)1 << 32)
#define MAXLEN 2048
const uint32_t kci_raw_const[4] = { 0, 0, 0, 0 };   /* used by kci_raw_init, not under check */

static uint64_t g_ctr0;
static int g_pass, g_simd;
/* Pass 1: keystream byte = low byte of its stream position, input 0. Pass 2: the high byte. Passes 3 and 4: keystream 0,
 * input byte = low / high byte of its position (XOR 0x5A). Together they name each position < 65536 exactly. */
static uint8_t ks_val(uint64_t pos) { return g_pass == 1 ? (uint8_t)pos : g_pass == 2 ? (uint8_t)(pos >> 8) : 0; }
static uint8_t in_val(uint64_t pos) { return g_pass == 3 ? (uint8_t)(pos ^ 0x5A) : g_pass == 4 ? (uint8_t)((pos >> 8) ^ 0x5A) : 0; }
static long failures;
static char where[160];

static void fail(const char *what)
{
    if (failures++ < 10) printf("FAIL %s: %s\n", what, where);
}
static uint8_t ks(uint64_t ctr, size_t i)
{
    if (ctr >= CTR_END) fail("P2 block counter at or past 2^32 computed");
    if (ctr < g_ctr0) fail("P2 block counter below the start (wrap) computed");
    return ks_val((ctr - g_ctr0) * B + i);
}
static void model_block_words(uint8_t *out, const kci_key *k, uint32_t ctr, const uint32_t nonce[3], uint32_t scratch[32])
{
    (void)k; (void)nonce; (void)scratch;
    for (size_t i = 0; i < B; i++) out[i] = ks(ctr, i);
}
static void simd_contract(uint8_t *out, const uint8_t *in, size_t len, uint32_t ctr, uint8_t last[KCI_BLOCK_BYTES])
{
    if (len < 1) fail("SIMD kernel called with len 0");
    const uint64_t groups = (len + KCI_SIMD_GROUP_BYTES - 1) / KCI_SIMD_GROUP_BYTES;
    (void)ks((uint64_t)ctr + groups * (KCI_SIMD_GROUP_BYTES / B) - 1, 0);   /* the last block it computes */
    for (size_t i = 0; i < len; i++) out[i] = in[i] ^ ks((uint64_t)ctr + i / B, i % B);
    if (len % B)
        for (size_t i = 0; i < B; i++) last[i] = ks((uint64_t)ctr + len / B, i);
}
static int model_simd_available(void) { return g_simd; }
static void model_simd_xor(uint8_t *out, const uint8_t *in, size_t len, const kci_key *k, const uint32_t nonce[3], uint32_t ctr, uint8_t *last)
{ (void)k; (void)nonce; simd_contract(out, in, len, ctr, last); }
int kci_avx2_available(void) { return g_simd; }   /* only kci_impl calls it now */
void kci_wipe(void *p, size_t n) { (void)p; (void)n; }

static long cases;
static const char *ctr_name(uint64_t ctr0)
{
    static char b[32];
    if (ctr0 < 2) snprintf(b, sizeof b, "%llu", (unsigned long long)ctr0);
    else snprintf(b, sizeof b, "2^32-%llu", (unsigned long long)(CTR_END - ctr0));
    return b;
}
static void run_case(uint64_t ctr0, const size_t len[3])
{
    static uint8_t in[MAXLEN], out[MAXLEN];
    for (g_pass = 1; g_pass <= 4; g_pass++) {
        kci_key key = { 0 }; const uint8_t nonce[KCI_NONCE_BYTES] = { 0 };
        kci_stream s;
        g_ctr0 = ctr0;
        kci_stream_init(&s, &key, nonce, (uint32_t)ctr0);
        size_t tot = len[0] + len[1] + len[2];
        for (size_t i = 0; i < tot; i++) { in[i] = in_val(i); out[i] = 0xA5; }
        const uint64_t avail = (CTR_END - ctr0) * B;
        size_t p = 0;
        for (int c = 0; c < 3; c++) {
            snprintf(where, sizeof where, "pass %d, simd %d, ctr0 %s, lengths %zu %zu %zu, call %d",
                     g_pass, g_simd, ctr_name(ctr0), len[0], len[1], len[2], c + 1);
            const int rc = kci_stream_xor(&s, out + p, in + p, len[c]);
            if (s.next_ctr > CTR_END) fail("P2 next_ctr past 2^32");
            if (p + len[c] > avail) {
                if (rc != KCI_ERR_LIMIT) fail("P3 call past the last counter not refused");
                for (size_t i = p; i < p + len[c]; i++) if (out[i] != 0xA5) { fail("P3 refused call wrote output"); break; }
            } else {
                if (rc != KCI_OK) fail("P3 call within the limit refused");
                p += len[c];
            }
        }
        snprintf(where, sizeof where, "pass %d, simd %d, ctr0 %s, lengths %zu %zu %zu",
                 g_pass, g_simd, ctr_name(ctr0), len[0], len[1], len[2]);
        for (size_t q = 0; q < p; q++) {
            const uint8_t want = ks_val(q) ^ in_val(q);
            if (out[q] != want) { fail("P1 stream byte uses the wrong keystream or input byte"); break; }
        }
        cases++;
    }
}

static void all_ctr0(const size_t len[3])
{
    run_case(0, len); run_case(1, len);
    for (uint64_t k = 40; k >= 1; k--) run_case(CTR_END - k, len);
}

int main(void)
{
    int simd_choices = MODEL_NEON ? 1 : 2;   /* NEON is always on; AVX2 is a run-time choice */
    for (int sc = 0; sc < simd_choices; sc++) {
        g_simd = MODEL_NEON ? 1 : sc;
#ifdef SCALED
        const size_t maxtot = 25 * B;
        size_t len[3];
        for (len[0] = 0; len[0] <= maxtot; len[0]++)
            for (len[1] = 0; len[0] + len[1] <= maxtot; len[1]++)
                for (len[2] = 0; len[0] + len[1] + len[2] <= maxtot; len[2]++) all_ctr0(len);
#else
        static const size_t EDGE[] = { 0, 1, 63, 64, 65, 127, 128, 129, 255, 256, 257, 511, 512, 513 };
        const int ne = (int)(sizeof EDGE / sizeof EDGE[0]);
        for (int a = 0; a < ne; a++) for (int b = 0; b < ne; b++) for (int c = 0; c < ne; c++) {
            const size_t len[3] = { EDGE[a], EDGE[b], EDGE[c] };
            all_ctr0(len);
        }
#endif
    }
    printf("%s build, block %d bytes, SIMD group %d bytes: %ld cases, %ld failures\n",
           MODEL_NEON ? "NEON" : "AVX2/portable", B, KCI_SIMD_GROUP_BYTES, cases, failures);
    return failures != 0;
}
