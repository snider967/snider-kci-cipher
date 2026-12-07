/* Secure zeroing that the optimiser cannot remove.
 * GCC/Clang: memset, then an empty asm that takes the pointer and clobbers memory, so the compiler must assume the zeros are
 * read and cannot drop the stores (even with LTO). This runs at memset speed: the old byte-by-byte volatile loop cost about
 * 0.75 cycles per byte, a third of a 16-byte AEAD message. Other compilers keep the volatile byte loop.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include "kci/kci.h"
#include <string.h>

void kci_wipe(void *p, size_t n)
{
#if defined(__GNUC__) || defined(__clang__)
    if (n == 0) return;
    memset(p, 0, n);
    __asm__ __volatile__("" : : "r"(p) : "memory");
#else
    volatile uint8_t *v = (volatile uint8_t *)p;
    while (n--) *v++ = 0;
#endif
}

void kci_key_wipe(kci_key *k) { kci_wipe(k, sizeof *k); }
void kci_stream_wipe(kci_stream *s) { kci_wipe(s, sizeof *s); }
