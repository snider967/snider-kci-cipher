# Before/after: NEON byte-table rotations, 8 blocks per pass, NEON Poly1305 (GitHub ubuntu-24.04-arm runner) (2026-12-07-neon-8block-poly1305)

- date: `2026-12-07T14:47:29+00:00`
- date_end: `2026-12-07T15:01:16+00:00`
- git_new: `4d6655c1dc66e9ee6c8ebb2937440d739d5b6953 + working tree`
- git_old: `39e201a3b204a54483360a76c1019fc5193c3067`
- runs: `4`
- rounds: `36`
- batch_ms: `4`
- loadavg_start: `0.37 0.15 0.05 1/264 2706`
- loadavg_end: `1.12 1.07 0.71 1/249 2938`
- clang-new: clang -O2 (this tree); core clock median 3.392 GHz
- clang-old: clang -O2 (base origin/main); core clock median 3.392 GHz
- gcc-new: gcc -O2 (this tree); core clock median 3.392 GHz
- gcc-old: gcc -O2 (base origin/main); core clock median 3.392 GHz
- correctness gate (`kci_perf check`): check-clang-new.csv: pass, check-clang-old.csv: pass, check-gcc-new.csv: pass, check-gcc-old.csv: pass

## gcc: speed-up old/new (time ratio; > 1 = new is faster), 95 % conservative interval

| Op | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | 1.000 [0.999, 1.000] | 0.994 [0.993, 0.995] | 1.031 [1.030, 1.031] | 1.220 [1.220, 1.221] | 1.228 [1.228, 1.229] | 1.285 [1.284, 1.285] | 1.303 [1.302, 1.304] | 1.301 [1.300, 1.301] | 1.291 [1.290, 1.293] | 1.273 [1.272, 1.274] |
| kci KCI-20-Poly1305 aead-dec | 1.001 [1.000, 1.001] | 0.989 [0.988, 0.990] | 1.031 [1.031, 1.032] | 1.219 [1.218, 1.219] | 1.227 [1.227, 1.228] | 1.284 [1.284, 1.285] | 1.303 [1.303, 1.304] | 1.303 [1.302, 1.304] | 1.290 [1.289, 1.292] | 1.275 [1.274, 1.276] |
| kci-engine ChaCha20-Poly1305 aead-enc | 1.000 [0.999, 1.001] | 0.995 [0.994, 0.997] | 1.032 [1.031, 1.032] | 1.220 [1.220, 1.221] | 1.228 [1.228, 1.229] | 1.285 [1.284, 1.286] | 1.303 [1.303, 1.304] | 1.301 [1.300, 1.301] | 1.291 [1.290, 1.293] | 1.273 [1.272, 1.274] |
| kci-engine ChaCha20-Poly1305 aead-dec | 1.000 [0.999, 1.001] | 0.989 [0.987, 0.990] | 1.031 [1.030, 1.031] | 1.219 [1.218, 1.220] | 1.227 [1.227, 1.228] | 1.284 [1.284, 1.285] | 1.303 [1.302, 1.304] | 1.303 [1.302, 1.303] | 1.291 [1.289, 1.293] | 1.274 [1.273, 1.275] |
| kci KCI-20 stream | 0.993 [0.992, 0.993] | 1.002 [0.999, 1.004] | 1.139 [1.139, 1.139] | 1.240 [1.240, 1.241] | 1.219 [1.219, 1.220] | 1.245 [1.245, 1.246] | 1.247 [1.246, 1.247] | 1.239 [1.238, 1.240] | 1.227 [1.225, 1.229] | 1.204 [1.203, 1.205] |
| openssl ChaCha20-Poly1305 aead-enc | 1.002 [1.001, 1.002] | 1.001 [1.000, 1.001] | 1.005 [1.002, 1.008] | 1.001 [1.000, 1.002] | 1.001 [1.000, 1.002] | 1.000 [1.000, 1.001] | 1.000 [1.000, 1.001] | 0.999 [0.998, 1.000] | 1.000 [0.999, 1.001] | 1.000 [1.000, 1.001] |
| libsodium ChaCha20-Poly1305 aead-enc | 1.005 [1.005, 1.006] | 1.005 [1.004, 1.006] | 1.001 [1.001, 1.002] | 1.000 [1.000, 1.001] | 1.001 [1.000, 1.001] | 1.000 [0.999, 1.001] | 1.000 [1.000, 1.001] | 1.000 [1.000, 1.001] | 1.001 [1.000, 1.002] | 1.001 [1.000, 1.001] |
| openssl AES-256-GCM aead-enc | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 0.999 [0.999, 1.000] | 0.999 [0.998, 1.000] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.001] | 0.995 [0.993, 0.999] | 1.002 [0.999, 1.005] |

### gcc: throughput, MB/s and core cycles/byte (median)

| Op | build | 64 B | 1500 B | 16 KiB | 1 MiB | cpb at 1 MiB |
|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | old | 164 | 460 | 508 | 508 | 6.67 |
| kci KCI-20-Poly1305 aead-enc | new | 163 | 565 | 662 | 656 | 5.17 |
| kci KCI-20-Poly1305 aead-dec | old | 155 | 457 | 507 | 508 | 6.68 |
| kci KCI-20-Poly1305 aead-dec | new | 153 | 561 | 661 | 656 | 5.17 |
| kci-engine ChaCha20-Poly1305 aead-enc | old | 163 | 460 | 508 | 508 | 6.67 |
| kci-engine ChaCha20-Poly1305 aead-enc | new | 163 | 565 | 661 | 656 | 5.17 |
| kci-engine ChaCha20-Poly1305 aead-dec | old | 155 | 457 | 507 | 508 | 6.68 |
| kci-engine ChaCha20-Poly1305 aead-dec | new | 153 | 561 | 661 | 656 | 5.17 |
| openssl ChaCha20-Poly1305 aead-enc | old | 151 | 716 | 954 | 965 | 3.51 |
| openssl ChaCha20-Poly1305 aead-enc | new | 151 | 717 | 955 | 966 | 3.51 |

### gcc: KCI AEAD / OpenSSL ChaCha20-Poly1305 time, paired per round (same process)

| build | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| old | 0.824 [0.824, 0.824] | 0.923 [0.922, 0.924] | 1.118 [1.117, 1.119] | 1.603 [1.603, 1.604] | 1.556 [1.555, 1.556] | 1.815 [1.814, 1.816] | 1.880 [1.880, 1.881] | 1.897 [1.896, 1.898] | 1.900 [1.899, 1.901] | 1.902 [1.901, 1.903] |
| new | 0.826 [0.826, 0.826] | 0.928 [0.928, 0.929] | 1.091 [1.088, 1.093] | 1.316 [1.315, 1.317] | 1.268 [1.268, 1.269] | 1.413 [1.413, 1.414] | 1.444 [1.443, 1.444] | 1.457 [1.456, 1.458] | 1.472 [1.470, 1.473] | 1.493 [1.492, 1.494] |

## clang: speed-up old/new (time ratio; > 1 = new is faster), 95 % conservative interval

| Op | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | 0.996 [0.995, 0.997] | 1.000 [0.998, 1.002] | 1.074 [1.073, 1.074] | 1.203 [1.202, 1.204] | 1.210 [1.209, 1.211] | 1.248 [1.247, 1.248] | 1.259 [1.258, 1.259] | 1.260 [1.259, 1.261] | 1.254 [1.254, 1.256] | 1.243 [1.242, 1.244] |
| kci KCI-20-Poly1305 aead-dec | 0.988 [0.986, 0.989] | 0.995 [0.994, 0.995] | 1.075 [1.074, 1.076] | 1.203 [1.202, 1.203] | 1.209 [1.208, 1.209] | 1.246 [1.246, 1.247] | 1.259 [1.258, 1.260] | 1.261 [1.260, 1.262] | 1.257 [1.256, 1.258] | 1.259 [1.258, 1.260] |
| kci-engine ChaCha20-Poly1305 aead-enc | 0.996 [0.995, 0.998] | 1.001 [0.998, 1.002] | 1.074 [1.073, 1.074] | 1.204 [1.203, 1.204] | 1.210 [1.209, 1.211] | 1.247 [1.247, 1.248] | 1.258 [1.258, 1.259] | 1.260 [1.260, 1.261] | 1.254 [1.253, 1.256] | 1.243 [1.241, 1.245] |
| kci-engine ChaCha20-Poly1305 aead-dec | 0.988 [0.987, 0.988] | 0.997 [0.996, 0.998] | 1.075 [1.074, 1.075] | 1.203 [1.202, 1.203] | 1.209 [1.209, 1.210] | 1.247 [1.246, 1.247] | 1.259 [1.258, 1.259] | 1.261 [1.261, 1.262] | 1.257 [1.256, 1.258] | 1.259 [1.258, 1.260] |
| kci KCI-20 stream | 0.997 [0.996, 0.998] | 1.000 [1.000, 1.001] | 1.199 [1.199, 1.200] | 1.246 [1.245, 1.246] | 1.237 [1.236, 1.237] | 1.251 [1.251, 1.252] | 1.252 [1.252, 1.253] | 1.252 [1.252, 1.253] | 1.247 [1.246, 1.249] | 1.227 [1.225, 1.229] |
| openssl ChaCha20-Poly1305 aead-enc | 1.000 [0.999, 1.000] | 0.999 [0.999, 1.000] | 0.998 [0.993, 1.000] | 0.999 [0.998, 1.000] | 0.999 [0.998, 1.000] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.000] |
| libsodium ChaCha20-Poly1305 aead-enc | 0.999 [0.995, 0.999] | 0.998 [0.995, 1.000] | 1.000 [0.999, 1.000] | 1.000 [1.000, 1.001] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 1.000 [1.000, 1.001] | 1.001 [1.000, 1.002] | 1.000 [1.000, 1.001] |
| openssl AES-256-GCM aead-enc | 1.001 [1.001, 1.003] | 1.001 [1.000, 1.003] | 1.001 [1.000, 1.002] | 1.001 [1.000, 1.002] | 1.001 [1.000, 1.002] | 1.001 [1.000, 1.002] | 1.000 [1.000, 1.001] | 1.000 [1.000, 1.001] | 0.998 [0.997, 1.000] | 1.000 [0.997, 1.003] |

### clang: throughput, MB/s and core cycles/byte (median)

| Op | build | 64 B | 1500 B | 16 KiB | 1 MiB | cpb at 1 MiB |
|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | old | 194 | 492 | 535 | 537 | 6.31 |
| kci KCI-20-Poly1305 aead-enc | new | 194 | 596 | 674 | 674 | 5.03 |
| kci KCI-20-Poly1305 aead-dec | old | 186 | 490 | 535 | 537 | 6.32 |
| kci KCI-20-Poly1305 aead-dec | new | 185 | 592 | 674 | 675 | 5.02 |
| kci-engine ChaCha20-Poly1305 aead-enc | old | 194 | 492 | 536 | 537 | 6.31 |
| kci-engine ChaCha20-Poly1305 aead-enc | new | 194 | 596 | 674 | 674 | 5.03 |
| kci-engine ChaCha20-Poly1305 aead-dec | old | 185 | 490 | 535 | 537 | 6.32 |
| kci-engine ChaCha20-Poly1305 aead-dec | new | 185 | 592 | 674 | 675 | 5.03 |
| openssl ChaCha20-Poly1305 aead-enc | old | 151 | 717 | 954 | 966 | 3.51 |
| openssl ChaCha20-Poly1305 aead-enc | new | 151 | 716 | 954 | 966 | 3.51 |

### clang: KCI AEAD / OpenSSL ChaCha20-Poly1305 time, paired per round (same process)

| build | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| old | 0.753 [0.752, 0.753] | 0.777 [0.777, 0.778] | 1.032 [1.028, 1.034] | 1.509 [1.508, 1.510] | 1.456 [1.455, 1.457] | 1.720 [1.719, 1.720] | 1.783 [1.782, 1.784] | 1.796 [1.794, 1.796] | 1.799 [1.797, 1.800] | 1.801 [1.800, 1.802] |
| new | 0.755 [0.755, 0.756] | 0.778 [0.777, 0.778] | 0.957 [0.956, 0.957] | 1.253 [1.252, 1.253] | 1.202 [1.202, 1.202] | 1.378 [1.377, 1.379] | 1.416 [1.416, 1.417] | 1.425 [1.425, 1.426] | 1.434 [1.433, 1.435] | 1.449 [1.448, 1.450] |

## Constant time (dudect, Welch t by crop percentile)

| target | n | crop 1.000 | crop 0.999 | crop 0.990 | crop 0.950 | crop 0.900 | crop 0.750 | crop 0.500 | max abs t |
|---|---|---|---|---|---|---|---|---|---|
| aead1500 | 1000000 | 0.75 | 1.00 | -1.47 | -1.76 | -1.76 | -0.63 | -0.63 | 1.76 |
| aead1k | 1000000 | -2.17 | -2.71 | -1.28 | -1.28 | -1.24 | -1.24 | -1.24 | 2.71 |
| aead64 | 1000000 | 0.62 | -0.97 | -0.95 | -0.74 | -1.97 | -1.97 | -0.77 | 1.97 |
| memcmp | 1000000 | 1766.37 | 13007.08 | 13037.95 | 13037.95 | 13037.95 | 17274.34 | 11573.90 | 17274.34 |
| poly1k | 1000000 | 1.39 | 0.32 | 0.59 | 0.59 | 0.59 | 0.69 | 0.69 | 1.39 |

## Pre-registered criteria (E-006)

- W1 gcc: KCI-20-Poly1305 aead-enc 16 B speed-up 1.000 [0.999, 1.000]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- W1 gcc: KCI-20-Poly1305 aead-enc 64 B speed-up 0.994 [0.993, 0.995]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- W2 gcc: KCI-20 stream 256 B speed-up 1.139 [1.139, 1.139]; needs lower bound >= 1.08 (predicted 1.12-1.17): **pass** (prediction met)
- W3 gcc: KCI-20 stream 1 MiB speed-up 1.227 [1.225, 1.229]; needs lower bound >= 1.15 (predicted 1.2-1.26): **pass** (prediction met)
- W4 gcc: KCI-20-Poly1305 aead-enc 1 KiB speed-up 1.220 [1.220, 1.221]; needs lower bound >= 1.12 (predicted 1.19-1.25): **pass** (prediction met)
- W5 gcc: KCI-20-Poly1305 aead-enc 1 MiB speed-up 1.291 [1.290, 1.293]; needs lower bound >= 1.2 (predicted 1.26-1.33): **pass** (prediction met)
- W5 gcc: KCI-20-Poly1305 aead-dec 1 MiB speed-up 1.290 [1.289, 1.292]; needs lower bound >= 1.2 (predicted 1.26-1.33): **pass** (prediction met)
- W6 gcc: KCI-20 stream >= 256 B, lower bound >= 1.0: all: **pass**
- W6 gcc: KCI-20-Poly1305 aead-enc >= 256 B, lower bound >= 1.0: all: **pass**
- W7 gcc: control openssl ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- W7 gcc: control libsodium ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- W1 clang: KCI-20-Poly1305 aead-enc 16 B speed-up 0.996 [0.995, 0.997]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- W1 clang: KCI-20-Poly1305 aead-enc 64 B speed-up 1.000 [0.998, 1.002]; needs lower bound >= 0.97 (predicted 0.98-1.02): **pass** (prediction met)
- W2 clang: KCI-20 stream 256 B speed-up 1.199 [1.199, 1.200]; needs lower bound >= 1.08 (predicted 1.17-1.22): **pass** (prediction met)
- W3 clang: KCI-20 stream 1 MiB speed-up 1.247 [1.246, 1.249]; needs lower bound >= 1.15 (predicted 1.22-1.28): **pass** (prediction met)
- W4 clang: KCI-20-Poly1305 aead-enc 1 KiB speed-up 1.203 [1.202, 1.204]; needs lower bound >= 1.12 (predicted 1.18-1.23): **pass** (prediction met)
- W5 clang: KCI-20-Poly1305 aead-enc 1 MiB speed-up 1.254 [1.254, 1.256]; needs lower bound >= 1.2 (predicted 1.23-1.29): **pass** (prediction met)
- W5 clang: KCI-20-Poly1305 aead-dec 1 MiB speed-up 1.257 [1.256, 1.258]; needs lower bound >= 1.2 (predicted 1.23-1.29): **pass** (prediction met)
- W6 clang: KCI-20 stream >= 256 B, lower bound >= 1.0: all: **pass**
- W6 clang: KCI-20-Poly1305 aead-enc >= 256 B, lower bound >= 1.0: all: **pass**
- W7 clang: control openssl ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- W7 clang: control libsodium ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- W8 aead1500: max |t| = 1.76; needs < 4.5: **pass**
- W8 aead1k: max |t| = 2.71; needs < 4.5: **pass**
- W8 aead64: max |t| = 1.97; needs < 4.5: **pass**
- W8 poly1k: max |t| = 1.39; needs < 4.5: **pass**
- W8 control memcmp: max |t| = 17274.3; must be > 10: **pass**

