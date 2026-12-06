#!/bin/sh
# Build kci_perf in four configurations: {gcc, clang} x {AVX2 dispatch, portable (-DKCI_NO_SIMD)}.
# Library flags are the project defaults (-O2, Makefile); the harness uses the same flags.
set -e
cd "$(dirname "$0")/../.."
for cc in gcc clang; do
  for v in avx2 portable; do
    b=build-perf-$cc-$v
    extra=""; [ $v = portable ] && extra="-DKCI_NO_SIMD"
    make -s BUILD=$b CC=$cc CFLAGS="-O2 $extra" $b/libkci.a
    $cc -std=c11 -O2 $extra -Wall -Wextra -Iinclude -Isrc/core \
        -DKCI_PERF_CFLAGS="\"$cc -O2 $extra (library: make CFLAGS='-O2 $extra')\"" \
        bench/perf/kci_perf.c $b/libkci.a -ldl -lpthread -lm -o $b/kci_perf
    echo "built $b/kci_perf"
  done
done
