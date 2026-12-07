# Before/after: AVX2 tail path for short keystream runs (2026-12-07-simd-tail-path)

- date: `2026-12-07T09:04:25-04:00`
- date_end: `2026-12-07T09:17:45-04:00`
- git_new: `4c20f3fc9a3c6eeed20bc3e8dcdbcfd6c459d4b5 + working tree`
- git_old: `4c20f3fc9a3c6eeed20bc3e8dcdbcfd6c459d4b5`
- runs: `5`
- rounds: `60`
- batch_ms: `4`
- loadavg_start: `1.68 1.34 1.17 2/1428 16007`
- loadavg_end: `1.04 1.22 1.20 1/1415 17355`
- gcc-new: gcc -O2 (this tree); core clock median 3.978 GHz
- gcc-old: gcc -O2 (base main); core clock median 3.977 GHz
- correctness gate (`kci_perf check`): check-gcc-new.csv: pass, check-gcc-old.csv: pass

## gcc: speed-up old/new (time ratio; > 1 = new is faster), 95 % conservative interval

| Op | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | 1.003 [1.001, 1.006] | 0.989 [0.987, 0.991] | 1.648 [1.646, 1.650] | 1.948 [1.946, 1.950] | 2.791 [2.790, 2.793] | 1.432 [1.431, 1.433] | 1.136 [1.134, 1.136] | 1.035 [1.034, 1.035] | 1.001 [1.000, 1.003] | 1.000 [0.998, 1.001] |
| kci KCI-20-Poly1305 aead-dec | 1.000 [0.999, 1.002] | 0.991 [0.989, 0.992] | 1.562 [1.560, 1.565] | 1.889 [1.888, 1.891] | 2.651 [2.649, 2.653] | 1.426 [1.425, 1.427] | 1.138 [1.137, 1.139] | 1.036 [1.035, 1.036] | 1.002 [1.001, 1.002] | 0.999 [0.998, 1.000] |
| kci-engine ChaCha20-Poly1305 aead-enc | 1.000 [0.999, 1.002] | 0.988 [0.987, 0.990] | 1.646 [1.644, 1.649] | 1.949 [1.946, 1.951] | 2.791 [2.789, 2.792] | 1.432 [1.431, 1.433] | 1.136 [1.135, 1.136] | 1.034 [1.034, 1.035] | 1.001 [1.000, 1.003] | 1.000 [0.999, 1.001] |
| kci-engine ChaCha20-Poly1305 aead-dec | 1.000 [0.999, 1.001] | 0.990 [0.989, 0.991] | 1.561 [1.559, 1.563] | 1.889 [1.888, 1.891] | 2.652 [2.650, 2.654] | 1.426 [1.425, 1.426] | 1.138 [1.137, 1.139] | 1.035 [1.035, 1.036] | 1.001 [1.001, 1.002] | 0.999 [0.998, 1.000] |
| kci KCI-20 stream | 1.011 [1.010, 1.012] | 0.990 [0.988, 0.992] | 2.501 [2.497, 2.505] | 3.139 [3.137, 3.140] | 4.728 [4.724, 4.731] | 1.738 [1.736, 1.739] | 1.202 [1.201, 1.203] | 1.051 [1.050, 1.052] | 1.002 [1.001, 1.004] | 1.000 [0.999, 1.001] |
| openssl ChaCha20-Poly1305 aead-enc | 1.000 [1.000, 1.001] | 1.000 [1.000, 1.000] | 1.002 [1.001, 1.002] | 1.001 [1.000, 1.002] | 1.004 [1.001, 1.005] | 1.001 [1.000, 1.002] | 1.001 [1.001, 1.002] | 1.001 [1.000, 1.001] | 1.003 [1.000, 1.005] | 1.001 [1.000, 1.002] |
| libsodium ChaCha20-Poly1305 aead-enc | 1.000 [1.000, 1.001] | 1.000 [0.999, 1.000] | 1.000 [1.000, 1.000] | 0.999 [0.999, 1.001] | 1.000 [0.999, 1.000] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 1.000 [0.999, 1.001] | 1.000 [0.998, 1.002] | 1.000 [0.999, 1.001] |
| openssl AES-256-GCM aead-enc | 0.997 [0.995, 1.001] | 1.003 [1.002, 1.003] | 1.002 [1.001, 1.003] | 1.002 [1.001, 1.003] | 1.002 [1.001, 1.002] | 1.001 [1.000, 1.001] | 1.000 [1.000, 1.001] | 1.000 [1.000, 1.001] | 1.000 [0.999, 1.002] | 1.000 [0.999, 1.001] |

### gcc: throughput, MB/s and core cycles/byte (median)

| Op | build | 64 B | 1500 B | 16 KiB | 1 MiB | cpb at 1 MiB |
|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | old | 86 | 370 | 1745 | 2131 | 1.87 |
| kci KCI-20-Poly1305 aead-enc | new | 85 | 1034 | 1982 | 2133 | 1.86 |
| kci KCI-20-Poly1305 aead-dec | old | 75 | 360 | 1722 | 2123 | 1.87 |
| kci KCI-20-Poly1305 aead-dec | new | 75 | 956 | 1960 | 2127 | 1.87 |
| kci-engine ChaCha20-Poly1305 aead-enc | old | 86 | 370 | 1745 | 2130 | 1.87 |
| kci-engine ChaCha20-Poly1305 aead-enc | new | 85 | 1034 | 1982 | 2134 | 1.86 |
| kci-engine ChaCha20-Poly1305 aead-dec | old | 75 | 360 | 1722 | 2124 | 1.87 |
| kci-engine ChaCha20-Poly1305 aead-dec | new | 75 | 955 | 1960 | 2127 | 1.87 |
| openssl ChaCha20-Poly1305 aead-enc | old | 165 | 1371 | 2275 | 2356 | 1.69 |
| openssl ChaCha20-Poly1305 aead-enc | new | 165 | 1377 | 2278 | 2363 | 1.68 |

### gcc: KCI AEAD / OpenSSL ChaCha20-Poly1305 time, paired per round (same process)

| build | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| old | 1.836 [1.833, 1.838] | 1.912 [1.910, 1.915] | 2.871 [2.868, 2.873] | 2.966 [2.964, 2.968] | 3.708 [3.703, 3.712] | 1.800 [1.799, 1.801] | 1.304 [1.303, 1.304] | 1.156 [1.156, 1.157] | 1.107 [1.106, 1.108] | 1.100 [1.099, 1.101] |
| new | 1.830 [1.828, 1.833] | 1.932 [1.931, 1.935] | 1.742 [1.741, 1.744] | 1.524 [1.523, 1.525] | 1.331 [1.330, 1.332] | 1.259 [1.258, 1.259] | 1.150 [1.149, 1.150] | 1.118 [1.117, 1.118] | 1.108 [1.107, 1.109] | 1.102 [1.101, 1.102] |

## Constant time (dudect, Welch t by crop percentile)

| target | n | crop 1.000 | crop 0.999 | crop 0.990 | crop 0.950 | crop 0.900 | crop 0.750 | crop 0.500 | max abs t |
|---|---|---|---|---|---|---|---|---|---|
| aead1500 | 5000000 | 1.09 | 0.02 | 1.20 | -0.12 | -0.71 | -0.46 | 1.17 | 1.20 |
| aead1k | 5000000 | 2.11 | 0.77 | 0.37 | -1.48 | -0.43 | 0.55 | 1.46 | 2.11 |
| aead64 | 5000000 | 0.01 | 0.92 | 1.37 | -0.48 | 0.05 | -0.12 | -0.59 | 1.37 |
| memcmp | 5000000 | 1366.62 | 10064.31 | 10176.64 | 10155.19 | 10155.19 | 17602.99 | 17914.82 | 17914.82 |
| poly1k | 5000000 | -0.34 | 1.06 | 1.07 | 0.89 | 0.57 | 0.74 | 0.77 | 1.07 |

## Pre-registered criteria (E-003)

- T1 gcc: KCI-20 stream 1500 B speed-up 4.728 [4.724, 4.731]; needs lower bound >= 3.0 (predicted 3.5-5.5): **pass** (prediction met)
- T2 gcc: KCI-20 stream 256 B speed-up 2.501 [2.497, 2.505]; needs lower bound >= 2.0 (predicted 2.0-3.0): **pass** (prediction met)
- T2 gcc: KCI-20 stream 1 KiB speed-up 3.139 [3.137, 3.140]; needs lower bound >= 2.0 (predicted 2.5-3.5): **pass** (prediction met)
- T3 gcc: KCI-20-Poly1305 aead-enc 1500 B speed-up 2.791 [2.790, 2.793]; needs lower bound >= 1.5 (predicted 1.8-3.0): **pass** (prediction met)
- T3 gcc: KCI-20-Poly1305 aead-enc 256 B speed-up 1.648 [1.646, 1.650]; needs lower bound >= 1.2 (predicted 1.3-2.0): **pass** (prediction met)
- T4 gcc: KCI-20 stream 16 B ratio 1.011 [1.010, 1.012]: **pass**
- T4 gcc: KCI-20 stream 64 B ratio 0.990 [0.988, 0.992]: **pass**
- T4 gcc: KCI-20-Poly1305 aead-enc 16 B ratio 1.003 [1.001, 1.006]: **pass**
- T4 gcc: KCI-20-Poly1305 aead-enc 64 B ratio 0.989 [0.987, 0.991]: **pass**
- T5 gcc: KCI-20 stream >= 64 KiB, lower bound >= 0.97 (no regression): all: **pass**
- T5 gcc: KCI-20-Poly1305 aead-enc >= 64 KiB, lower bound >= 0.97 (no regression): all: **pass**
- T6 gcc: control openssl ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- T6 gcc: control libsodium ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- T6 note: corrected after the run; the first analysis also counted the KCI stream (the treatment) as a control and failed on it
- T7 aead1500: max |t| = 1.20; needs < 4.5: **pass**
- T7 aead1k: max |t| = 2.11; needs < 4.5: **pass**
- T7 aead64: max |t| = 1.37; needs < 4.5: **pass**
- T7 poly1k: max |t| = 1.07; needs < 4.5: **pass**
- T7 control memcmp: max |t| = 17914.8; must be > 10: **pass**

