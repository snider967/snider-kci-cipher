# Before/after: NEON keystream on ARM64 (GitHub ubuntu-24.04-arm runner) (2026-12-07-neon-keystream)

- date: `2026-12-07T13:57:11+00:00`
- date_end: `2026-12-07T14:13:00+00:00`
- git_new: `db5e3f263b9ab9e14c6a5143ddf1d3582c2e6473 + working tree`
- git_old: `2aa44f2f369e3c6900a2b96fe91e375dd6e95e91`
- runs: `4`
- rounds: `40`
- batch_ms: `4`
- loadavg_start: `0.77 0.37 0.20 1/248 2804`
- loadavg_end: `1.14 1.11 0.83 1/241 3070`
- clang-new: clang -O2 (this tree); core clock median 3.392 GHz
- clang-old: clang -O2 (base origin/main); core clock median 3.392 GHz
- gcc-new: gcc -O2 (this tree); core clock median 3.392 GHz
- gcc-old: gcc -O2 (base origin/main); core clock median 3.392 GHz
- correctness gate (`kci_perf check`): check-clang-new.csv: pass, check-clang-old.csv: pass, check-gcc-new.csv: pass, check-gcc-old.csv: pass

## gcc: speed-up old/new (time ratio; > 1 = new is faster), 95 % conservative interval

| Op | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | 0.997 [0.995, 0.997] | 0.999 [0.998, 1.000] | 1.360 [1.359, 1.361] | 1.477 [1.475, 1.479] | 1.468 [1.467, 1.469] | 1.512 [1.510, 1.513] | 1.523 [1.521, 1.524] | 1.527 [1.525, 1.529] | 1.527 [1.524, 1.529] | 1.526 [1.525, 1.527] |
| kci KCI-20-Poly1305 aead-dec | 0.988 [0.987, 0.989] | 0.997 [0.996, 0.998] | 1.344 [1.343, 1.345] | 1.470 [1.469, 1.471] | 1.463 [1.462, 1.464] | 1.508 [1.507, 1.509] | 1.520 [1.519, 1.522] | 1.523 [1.522, 1.525] | 1.522 [1.521, 1.524] | 1.526 [1.525, 1.527] |
| kci-engine ChaCha20-Poly1305 aead-enc | 0.994 [0.991, 0.994] | 0.997 [0.996, 0.998] | 1.359 [1.357, 1.360] | 1.477 [1.475, 1.478] | 1.467 [1.466, 1.468] | 1.510 [1.509, 1.512] | 1.522 [1.520, 1.524] | 1.526 [1.524, 1.527] | 1.526 [1.524, 1.528] | 1.526 [1.525, 1.527] |
| kci-engine ChaCha20-Poly1305 aead-dec | 0.989 [0.988, 0.990] | 0.997 [0.996, 0.998] | 1.344 [1.343, 1.345] | 1.470 [1.469, 1.471] | 1.464 [1.463, 1.464] | 1.508 [1.507, 1.509] | 1.520 [1.519, 1.521] | 1.523 [1.522, 1.525] | 1.522 [1.521, 1.525] | 1.525 [1.524, 1.526] |
| kci KCI-20 stream | 1.000 [0.999, 1.001] | 1.002 [0.994, 1.007] | 1.678 [1.675, 1.684] | 1.718 [1.717, 1.720] | 1.682 [1.680, 1.685] | 1.727 [1.725, 1.728] | 1.729 [1.728, 1.730] | 1.729 [1.728, 1.730] | 1.730 [1.728, 1.733] | 1.736 [1.735, 1.737] |
| openssl ChaCha20-Poly1305 aead-enc | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 1.005 [0.998, 1.007] | 1.001 [0.999, 1.003] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.001] | 1.001 [0.999, 1.002] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.000] |
| libsodium ChaCha20-Poly1305 aead-enc | 1.002 [1.001, 1.005] | 1.000 [0.999, 1.004] | 1.000 [1.000, 1.001] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] |
| openssl AES-256-GCM aead-enc | 0.992 [0.991, 1.000] | 0.995 [0.992, 1.000] | 0.996 [0.994, 1.001] | 0.998 [0.997, 1.001] | 0.999 [0.998, 1.000] | 1.000 [0.999, 1.000] | 1.000 [1.000, 1.001] | 1.000 [1.000, 1.001] | 0.999 [0.997, 1.003] | 1.000 [0.998, 1.002] |

### gcc: throughput, MB/s and core cycles/byte (median)

| Op | build | 64 B | 1500 B | 16 KiB | 1 MiB | cpb at 1 MiB |
|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | old | 164 | 314 | 333 | 333 | 10.19 |
| kci KCI-20-Poly1305 aead-enc | new | 164 | 460 | 508 | 509 | 6.67 |
| kci KCI-20-Poly1305 aead-dec | old | 156 | 313 | 334 | 334 | 10.16 |
| kci KCI-20-Poly1305 aead-dec | new | 155 | 457 | 507 | 508 | 6.67 |
| kci-engine ChaCha20-Poly1305 aead-enc | old | 164 | 314 | 334 | 333 | 10.18 |
| kci-engine ChaCha20-Poly1305 aead-enc | new | 164 | 460 | 508 | 508 | 6.67 |
| kci-engine ChaCha20-Poly1305 aead-dec | old | 156 | 313 | 334 | 334 | 10.15 |
| kci-engine ChaCha20-Poly1305 aead-dec | new | 155 | 457 | 507 | 508 | 6.67 |
| openssl ChaCha20-Poly1305 aead-enc | old | 151 | 717 | 955 | 966 | 3.51 |
| openssl ChaCha20-Poly1305 aead-enc | new | 151 | 717 | 955 | 966 | 3.51 |

### gcc: KCI AEAD / OpenSSL ChaCha20-Poly1305 time, paired per round (same process)

| build | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| old | 0.819 [0.818, 0.821] | 0.921 [0.921, 0.922] | 1.523 [1.521, 1.527] | 2.370 [2.368, 2.374] | 2.285 [2.284, 2.286] | 2.743 [2.741, 2.746] | 2.863 [2.861, 2.865] | 2.893 [2.891, 2.896] | 2.899 [2.897, 2.903] | 2.904 [2.902, 2.905] |
| new | 0.823 [0.823, 0.824] | 0.923 [0.922, 0.924] | 1.125 [1.120, 1.127] | 1.607 [1.605, 1.609] | 1.558 [1.557, 1.559] | 1.815 [1.814, 1.815] | 1.881 [1.880, 1.882] | 1.897 [1.896, 1.897] | 1.900 [1.898, 1.901] | 1.902 [1.902, 1.903] |

## clang: speed-up old/new (time ratio; > 1 = new is faster), 95 % conservative interval

| Op | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | 0.997 [0.995, 0.999] | 1.000 [0.997, 1.002] | 1.202 [1.200, 1.203] | 1.258 [1.256, 1.259] | 1.259 [1.258, 1.261] | 1.268 [1.267, 1.270] | 1.269 [1.268, 1.271] | 1.268 [1.267, 1.270] | 1.267 [1.265, 1.270] | 1.262 [1.261, 1.263] |
| kci KCI-20-Poly1305 aead-dec | 1.003 [1.000, 1.005] | 1.002 [1.001, 1.003] | 1.196 [1.195, 1.197] | 1.252 [1.251, 1.253] | 1.254 [1.252, 1.255] | 1.267 [1.266, 1.267] | 1.270 [1.269, 1.271] | 1.268 [1.267, 1.269] | 1.263 [1.261, 1.265] | 1.259 [1.258, 1.260] |
| kci-engine ChaCha20-Poly1305 aead-enc | 0.999 [0.997, 1.000] | 1.001 [0.998, 1.003] | 1.202 [1.201, 1.203] | 1.258 [1.257, 1.259] | 1.261 [1.259, 1.262] | 1.269 [1.268, 1.271] | 1.270 [1.269, 1.271] | 1.267 [1.267, 1.268] | 1.266 [1.264, 1.268] | 1.261 [1.260, 1.262] |
| kci-engine ChaCha20-Poly1305 aead-dec | 1.004 [1.004, 1.005] | 1.003 [1.001, 1.003] | 1.197 [1.197, 1.198] | 1.252 [1.251, 1.253] | 1.254 [1.252, 1.255] | 1.267 [1.266, 1.268] | 1.270 [1.269, 1.271] | 1.268 [1.268, 1.269] | 1.264 [1.262, 1.267] | 1.259 [1.257, 1.259] |
| kci KCI-20 stream | 1.001 [1.001, 1.003] | 1.001 [1.000, 1.002] | 1.363 [1.362, 1.366] | 1.370 [1.368, 1.371] | 1.356 [1.355, 1.358] | 1.370 [1.369, 1.372] | 1.370 [1.369, 1.371] | 1.369 [1.369, 1.371] | 1.361 [1.360, 1.363] | 1.361 [1.360, 1.362] |
| openssl ChaCha20-Poly1305 aead-enc | 1.001 [1.000, 1.002] | 1.000 [0.999, 1.001] | 0.996 [0.994, 1.001] | 0.999 [0.998, 1.001] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.001] | 1.000 [1.000, 1.001] | 1.000 [1.000, 1.001] |
| libsodium ChaCha20-Poly1305 aead-enc | 1.000 [0.999, 1.001] | 1.000 [0.998, 1.002] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 1.000 [1.000, 1.001] | 1.001 [1.000, 1.001] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 0.999 [0.998, 1.001] | 1.000 [0.999, 1.001] |
| openssl AES-256-GCM aead-enc | 0.998 [0.997, 1.000] | 0.997 [0.996, 0.998] | 0.999 [0.998, 1.000] | 0.999 [0.998, 1.000] | 0.999 [0.999, 1.000] | 0.999 [0.999, 1.000] | 1.000 [0.999, 1.001] | 1.000 [1.000, 1.000] | 1.000 [0.998, 1.002] | 0.999 [0.998, 1.002] |

### clang: throughput, MB/s and core cycles/byte (median)

| Op | build | 64 B | 1500 B | 16 KiB | 1 MiB | cpb at 1 MiB |
|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | old | 194 | 391 | 422 | 424 | 8.00 |
| kci KCI-20-Poly1305 aead-enc | new | 194 | 492 | 535 | 537 | 6.31 |
| kci KCI-20-Poly1305 aead-dec | old | 185 | 391 | 421 | 426 | 7.97 |
| kci KCI-20-Poly1305 aead-dec | new | 186 | 490 | 535 | 537 | 6.31 |
| kci-engine ChaCha20-Poly1305 aead-enc | old | 194 | 391 | 422 | 424 | 7.99 |
| kci-engine ChaCha20-Poly1305 aead-enc | new | 195 | 493 | 536 | 537 | 6.31 |
| kci-engine ChaCha20-Poly1305 aead-dec | old | 185 | 391 | 421 | 425 | 7.98 |
| kci-engine ChaCha20-Poly1305 aead-dec | new | 185 | 490 | 535 | 537 | 6.31 |
| openssl ChaCha20-Poly1305 aead-enc | old | 151 | 717 | 955 | 966 | 3.51 |
| openssl ChaCha20-Poly1305 aead-enc | new | 151 | 717 | 955 | 967 | 3.51 |

### clang: KCI AEAD / OpenSSL ChaCha20-Poly1305 time, paired per round (same process)

| build | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| old | 0.748 [0.748, 0.750] | 0.776 [0.775, 0.777] | 1.241 [1.240, 1.243] | 1.899 [1.898, 1.901] | 1.834 [1.833, 1.837] | 2.182 [2.180, 2.182] | 2.264 [2.262, 2.266] | 2.279 [2.276, 2.281] | 2.278 [2.275, 2.282] | 2.273 [2.272, 2.274] |
| new | 0.752 [0.751, 0.753] | 0.777 [0.776, 0.777] | 1.030 [1.029, 1.033] | 1.510 [1.508, 1.511] | 1.456 [1.455, 1.457] | 1.720 [1.719, 1.720] | 1.783 [1.783, 1.784] | 1.795 [1.794, 1.796] | 1.799 [1.798, 1.800] | 1.802 [1.801, 1.803] |

## Constant time (dudect, Welch t by crop percentile)

| target | n | crop 1.000 | crop 0.999 | crop 0.990 | crop 0.950 | crop 0.900 | crop 0.750 | crop 0.500 | max abs t |
|---|---|---|---|---|---|---|---|---|---|
| aead1500 | 1000000 | -0.54 | -0.88 | -0.45 | -0.89 | -0.89 | -0.39 | 1.25 | 1.25 |
| aead1k | 1000000 | 1.00 | -0.15 | -0.36 | -0.13 | -0.13 | -0.13 | 0.31 | 1.00 |
| aead64 | 1000000 | -0.21 | -1.26 | -1.33 | -1.04 | -1.04 | -1.10 | -1.10 | 1.33 |
| memcmp | 1000000 | 1064.19 | 13014.55 | 13036.97 | 13036.97 | 13036.97 | 17289.43 | 11284.13 | 17289.43 |

## Pre-registered criteria (E-005)

- V1 gcc: KCI-20-Poly1305 aead-enc 16 B speed-up 0.997 [0.995, 0.997]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- V1 gcc: KCI-20-Poly1305 aead-enc 64 B speed-up 0.999 [0.998, 1.000]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- V1 gcc: KCI-20-Poly1305 aead-dec 16 B speed-up 0.988 [0.987, 0.989]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- V2 gcc: KCI-20 stream 64 B ratio 1.002 [0.994, 1.007] (scalar in both): **pass**
- V3 gcc: KCI-20 stream 256 B speed-up 1.678 [1.675, 1.684]; needs lower bound >= 1.25 (predicted 1.6-1.8): **pass** (prediction met)
- V4 gcc: KCI-20-Poly1305 aead-enc 256 B speed-up 1.360 [1.359, 1.361]; needs lower bound >= 1.05 (predicted 1.25-1.45): **pass** (prediction met)
- V5 gcc: KCI-20-Poly1305 aead-enc 1 KiB speed-up 1.477 [1.475, 1.479]; needs lower bound >= 1.15 (predicted 1.4-1.55): **pass** (prediction met)
- V5 gcc: KCI-20-Poly1305 aead-enc 1500 B speed-up 1.468 [1.467, 1.469]; needs lower bound >= 1.15 (predicted 1.4-1.55): **pass** (prediction met)
- V6 gcc: KCI-20-Poly1305 aead-enc 1 MiB speed-up 1.527 [1.524, 1.529]; needs lower bound >= 1.2 (predicted 1.45-1.6): **pass** (prediction met)
- V6 gcc: KCI-20 stream 1 MiB speed-up 1.730 [1.728, 1.733]; needs lower bound >= 1.25 (predicted 1.65-1.8): **pass** (prediction met)
- V7 gcc: KCI-20 stream >= 256 B, lower bound >= 1.0: all: **pass**
- V7 gcc: KCI-20-Poly1305 aead-enc >= 256 B, lower bound >= 1.0: all: **pass**
- V8 gcc: control openssl ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- V8 gcc: control libsodium ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- V1 clang: KCI-20-Poly1305 aead-enc 16 B speed-up 0.997 [0.995, 0.999]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- V1 clang: KCI-20-Poly1305 aead-enc 64 B speed-up 1.000 [0.997, 1.002]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- V1 clang: KCI-20-Poly1305 aead-dec 16 B speed-up 1.003 [1.000, 1.005]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- V2 clang: KCI-20 stream 64 B ratio 1.001 [1.000, 1.002] (scalar in both): **pass**
- V3 clang: KCI-20 stream 256 B speed-up 1.363 [1.362, 1.366]; needs lower bound >= 1.25 (predicted 1.3-1.45): **pass** (prediction met)
- V4 clang: KCI-20-Poly1305 aead-enc 256 B speed-up 1.202 [1.200, 1.203]; needs lower bound >= 1.05 (predicted 1.1-1.25): **pass** (prediction met)
- V5 clang: KCI-20-Poly1305 aead-enc 1 KiB speed-up 1.258 [1.256, 1.259]; needs lower bound >= 1.15 (predicted 1.2-1.32): **pass** (prediction met)
- V5 clang: KCI-20-Poly1305 aead-enc 1500 B speed-up 1.259 [1.258, 1.261]; needs lower bound >= 1.15 (predicted 1.2-1.32): **pass** (prediction met)
- V6 clang: KCI-20-Poly1305 aead-enc 1 MiB speed-up 1.267 [1.265, 1.270]; needs lower bound >= 1.2 (predicted 1.22-1.35): **pass** (prediction met)
- V6 clang: KCI-20 stream 1 MiB speed-up 1.361 [1.360, 1.363]; needs lower bound >= 1.25 (predicted 1.3-1.45): **pass** (prediction met)
- V7 clang: KCI-20 stream >= 256 B, lower bound >= 1.0: all: **pass**
- V7 clang: KCI-20-Poly1305 aead-enc >= 256 B, lower bound >= 1.0: all: **pass**
- V8 clang: control openssl ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- V8 clang: control libsodium ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- V9 aead1500: max |t| = 1.25; needs < 4.5: **pass**
- V9 aead1k: max |t| = 1.00; needs < 4.5: **pass**
- V9 aead64: max |t| = 1.33; needs < 4.5: **pass**
- V9 control memcmp: max |t| = 17289.4; must be > 10: **pass**
