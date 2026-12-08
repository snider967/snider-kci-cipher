#!/bin/sh
# Cross-build the portable library + tests/test_kci.c for Cortex-M3 (AN385) and Cortex-M4 (AN386), run the tests in QEMU
# with semihosting, and print code size and per-function stack use. Needs gcc-arm-none-eabi, libnewlib-arm-none-eabi,
# qemu-system-arm (all free). Usage: sh tools/mcu/build_qemu.sh [OUTDIR]
set -e
cd "$(dirname "$0")/../.."
OUT=${1:-build-mcu}
mkdir -p "$OUT"
SRC="src/core/kci_round.c src/core/kci_deck.c src/core/kci_stream.c src/core/kci_poly1305.c src/core/kci_aead.c src/core/kci_sha256.c src/util/kci_wipe.c src/simd/kci_avx2.c src/simd/kci_neon.c src/simd/kci_poly1305_avx2.c src/simd/kci_poly1305_neon.c src/simd/kci_sha256_hw.c"
for t in "m3 cortex-m3 mps2-an385" "m4 cortex-m4 mps2-an386"; do
  set -- $t; name=$1; cpu=$2; board=$3
  CF="-mcpu=$cpu -mthumb -std=c11 -Os -Wall -Wextra -Iinclude -DKCI_NO_SIMD -ffunction-sections -fdata-sections"
  rm -f "$OUT"/*.su
  for f in $SRC; do arm-none-eabi-gcc $CF -fstack-usage -c "$f" -o "$OUT/$name-$(basename "$f" .c).o"; done
  arm-none-eabi-ar rcs "$OUT/libkci-$name.a" "$OUT"/$name-kci_*.o
  echo "== $name ($cpu, -Os): library size (text data bss)"
  arm-none-eabi-size -t "$OUT"/$name-kci_*.o | tail -1
  echo "== $name: largest stack frames"
  cat "$OUT"/*.su | sort -t"$(printf '\t')" -k2 -n -r | head -6
  arm-none-eabi-gcc $CF --specs=rdimon.specs -T tools/mcu/mps2.ld -Wl,--gc-sections tools/mcu/startup.c tests/test_kci.c \
      "$OUT/libkci-$name.a" -lrdimon -o "$OUT/test-$name.elf"
  echo "== $name: tests in QEMU $board"
  timeout 600 qemu-system-arm -M "$board" -nographic -semihosting-config enable=on,target=native -kernel "$OUT/test-$name.elf" | tail -3
done
