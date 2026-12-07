# Before/after: per-message cost of short messages (2026-12-07-short-message-overhead)

- date: `2026-12-07T09:26:28-04:00`
- date_end: `2026-12-07T09:39:38-04:00`
- git_new: `ae3cd2dca8514f6caabcc8d1f1af7a41395bf6ec + working tree`
- git_old: `ae3cd2dca8514f6caabcc8d1f1af7a41395bf6ec`
- runs: `5`
- rounds: `60`
- batch_ms: `4`
- loadavg_start: `1.11 0.73 0.89 1/1411 21332`
- loadavg_end: `1.35 1.38 1.23 1/1415 23121`
- gcc-new: gcc -O2 (this tree); core clock median 3.968 GHz
- gcc-old: gcc -O2 (base main); core clock median 3.955 GHz
- correctness gate (`kci_perf check`): check-gcc-new.csv: pass, check-gcc-old.csv: pass

## gcc: speed-up old/new (time ratio; > 1 = new is faster), 95 % conservative interval

| Op | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | 1.890 [1.886, 1.899] | 1.928 [1.921, 1.935] | 1.942 [1.935, 1.951] | 1.271 [1.268, 1.277] | 1.208 [1.206, 1.213] | 1.110 [1.107, 1.113] | 1.029 [1.027, 1.031] | 1.008 [1.006, 1.012] | 1.002 [0.998, 1.007] | 1.001 [0.998, 1.005] |
| kci KCI-20-Poly1305 aead-dec | 2.083 [2.080, 2.090] | 2.109 [2.106, 2.113] | 2.111 [2.108, 2.117] | 1.346 [1.344, 1.353] | 1.267 [1.265, 1.274] | 1.141 [1.138, 1.142] | 1.039 [1.038, 1.045] | 1.008 [1.006, 1.010] | 1.002 [0.999, 1.006] | 0.999 [0.997, 1.003] |
| kci-engine ChaCha20-Poly1305 aead-enc | 1.890 [1.886, 1.896] | 1.926 [1.922, 1.936] | 1.942 [1.935, 1.953] | 1.274 [1.269, 1.281] | 1.213 [1.208, 1.219] | 1.109 [1.107, 1.110] | 1.030 [1.028, 1.036] | 1.008 [1.007, 1.010] | 1.002 [0.998, 1.006] | 1.003 [0.999, 1.008] |
| kci-engine ChaCha20-Poly1305 aead-dec | 2.093 [2.087, 2.102] | 2.112 [2.107, 2.118] | 2.111 [2.106, 2.116] | 1.347 [1.344, 1.352] | 1.267 [1.265, 1.269] | 1.141 [1.139, 1.146] | 1.039 [1.037, 1.041] | 1.010 [1.009, 1.013] | 1.002 [1.000, 1.004] | 1.001 [0.999, 1.007] |
| kci KCI-20 stream | 1.284 [1.275, 1.292] | 1.271 [1.264, 1.279] | 1.200 [1.199, 1.205] | 1.140 [1.135, 1.145] | 1.093 [1.090, 1.101] | 1.045 [1.043, 1.049] | 1.010 [1.009, 1.013] | 1.003 [1.000, 1.007] | 1.001 [0.999, 1.008] | 1.002 [1.000, 1.004] |
| openssl ChaCha20-Poly1305 aead-enc | 1.002 [1.000, 1.008] | 0.999 [0.998, 1.001] | 1.001 [0.999, 1.003] | 0.999 [0.997, 1.000] | 0.999 [0.998, 1.002] | 1.000 [0.997, 1.002] | 1.000 [0.998, 1.004] | 1.002 [1.000, 1.004] | 1.002 [0.998, 1.005] | 1.000 [0.997, 1.005] |
| libsodium ChaCha20-Poly1305 aead-enc | 1.000 [0.978, 1.010] | 0.989 [0.978, 1.003] | 0.995 [0.993, 1.002] | 0.998 [0.995, 1.005] | 0.997 [0.997, 1.003] | 1.000 [0.998, 1.003] | 1.001 [1.000, 1.008] | 1.001 [0.999, 1.002] | 1.002 [0.998, 1.008] | 1.003 [0.998, 1.010] |
| openssl AES-256-GCM aead-enc | 0.999 [0.997, 1.002] | 0.997 [0.995, 1.001] | 1.003 [0.999, 1.006] | 0.998 [0.995, 1.004] | 0.999 [0.998, 1.000] | 1.000 [0.997, 1.008] | 1.000 [0.998, 1.006] | 1.000 [0.998, 1.001] | 1.001 [0.998, 1.004] | 1.001 [0.999, 1.005] |

### gcc: throughput, MB/s and core cycles/byte (median)

| Op | build | 64 B | 1500 B | 16 KiB | 1 MiB | cpb at 1 MiB |
|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | old | 85 | 1032 | 1978 | 2123 | 1.86 |
| kci KCI-20-Poly1305 aead-enc | new | 164 | 1247 | 2035 | 2128 | 1.87 |
| kci KCI-20-Poly1305 aead-dec | old | 74 | 954 | 1955 | 2122 | 1.86 |
| kci KCI-20-Poly1305 aead-dec | new | 157 | 1208 | 2032 | 2126 | 1.87 |
| kci-engine ChaCha20-Poly1305 aead-enc | old | 85 | 1029 | 1976 | 2124 | 1.86 |
| kci-engine ChaCha20-Poly1305 aead-enc | new | 164 | 1248 | 2036 | 2128 | 1.87 |
| kci-engine ChaCha20-Poly1305 aead-dec | old | 74 | 954 | 1956 | 2121 | 1.86 |
| kci-engine ChaCha20-Poly1305 aead-dec | new | 157 | 1209 | 2033 | 2125 | 1.87 |
| openssl ChaCha20-Poly1305 aead-enc | old | 165 | 1375 | 2273 | 2352 | 1.68 |
| openssl ChaCha20-Poly1305 aead-enc | new | 165 | 1374 | 2274 | 2357 | 1.68 |

### gcc: KCI AEAD / OpenSSL ChaCha20-Poly1305 time, paired per round (same process)

| build | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| old | 1.829 [1.827, 1.832] | 1.932 [1.930, 1.934] | 1.745 [1.744, 1.747] | 1.523 [1.522, 1.524] | 1.331 [1.330, 1.332] | 1.258 [1.258, 1.259] | 1.150 [1.148, 1.150] | 1.118 [1.117, 1.118] | 1.108 [1.107, 1.110] | 1.102 [1.101, 1.103] |
| new | 0.970 [0.969, 0.970] | 1.004 [1.003, 1.005] | 0.900 [0.900, 0.901] | 1.200 [1.199, 1.200] | 1.103 [1.102, 1.103] | 1.136 [1.136, 1.136] | 1.117 [1.116, 1.117] | 1.110 [1.110, 1.111] | 1.107 [1.106, 1.109] | 1.101 [1.100, 1.102] |

## Constant time (dudect, Welch t by crop percentile)

| target | n | crop 1.000 | crop 0.999 | crop 0.990 | crop 0.950 | crop 0.900 | crop 0.750 | crop 0.500 | max abs t |
|---|---|---|---|---|---|---|---|---|---|
| aead1500 | 5000000 | 0.99 | -0.84 | 0.72 | -0.14 | 1.67 | 1.20 | 1.81 | 1.81 |
| aead1k | 5000000 | 0.24 | -0.82 | 1.49 | 1.14 | 1.11 | 0.73 | -1.08 | 1.49 |
| aead64 | 5000000 | -1.69 | 0.69 | 0.61 | 0.48 | -1.51 | -0.97 | -0.29 | 1.69 |
| memcmp | 5000000 | 762.73 | 10088.55 | 10150.90 | 10199.40 | 10199.40 | 17664.88 | 18000.86 | 18000.86 |
| poly1k | 5000000 | 0.70 | 1.75 | 1.02 | 0.43 | 0.32 | -0.41 | -0.26 | 1.75 |

## Pre-registered criteria (E-004)

- S1 gcc: KCI-20-Poly1305 aead-enc 16 B speed-up 1.890 [1.886, 1.899]; needs lower bound >= 1.4 (predicted 1.6-2.2): **pass** (prediction met)
- S1 gcc: KCI-20-Poly1305 aead-enc 64 B speed-up 1.928 [1.921, 1.935]; needs lower bound >= 1.4 (predicted 1.6-2.2): **pass** (prediction met)
- S2 gcc: KCI-20-Poly1305 aead-dec 16 B speed-up 2.083 [2.080, 2.090]; needs lower bound >= 1.3 (predicted 1.5-2.2): **pass** (prediction met)
- S3 gcc: KCI-20-Poly1305 aead-enc 256 B speed-up 1.942 [1.935, 1.951]; needs lower bound >= 1.15 (predicted 1.3-1.6): **pass** (prediction missed)
- S4 gcc: KCI-20 stream 16 B speed-up 1.284 [1.275, 1.292]; needs lower bound >= 1.1 (predicted 1.2-1.35): **pass** (prediction met)
- S4 gcc: KCI-20 stream 64 B speed-up 1.271 [1.264, 1.279]; needs lower bound >= 1.1 (predicted 1.2-1.35): **pass** (prediction met)
- S5 gcc: KCI-20-Poly1305 aead-enc 1 KiB speed-up 1.271 [1.268, 1.277]; needs lower bound >= 1.0 (predicted 1.02-1.1): **pass** (prediction missed)
- S6 gcc: KCI-20 stream >= 64 KiB, lower bound >= 0.97 (no regression): all: **pass**
- S6 gcc: KCI-20-Poly1305 aead-enc >= 64 KiB, lower bound >= 0.97 (no regression): all: **pass**
- S7 gcc: control openssl ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- S7 gcc: control libsodium ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- S8 aead1500: max |t| = 1.81; needs < 4.5: **pass**
- S8 aead1k: max |t| = 1.49; needs < 4.5: **pass**
- S8 aead64: max |t| = 1.69; needs < 4.5: **pass**
- S8 poly1k: max |t| = 1.75; needs < 4.5: **pass**
- S8 control memcmp: max |t| = 18000.9; must be > 10: **pass**

