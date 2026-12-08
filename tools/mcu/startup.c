/* Minimal Cortex-M startup for QEMU's MPS2 boards (AN385 = Cortex-M3, AN386 = Cortex-M4): vector table at 0, reset goes to
 * newlib's crt0 _start (zeroes .bss, sets up semihosting with rdimon, calls main, exits through semihosting).
 * Code and data both sit in the board's ZBT SRAM at 0 (writable in QEMU), so no .data copy is needed.
 * Copyright 2026 snider967. Licensed under the Apache License, Version 2.0. */
#include <stdint.h>
extern void _start(void);
extern uint32_t __stack_top;
static void fault(void) { for (;;) { } }
__attribute__((section(".vectors"), used))
static const void *const vectors[16] = {
    &__stack_top, (void *)_start, (void *)fault, (void *)fault, (void *)fault, (void *)fault, (void *)fault,
    0, 0, 0, 0, (void *)fault, (void *)fault, 0, (void *)fault, (void *)fault,
};
