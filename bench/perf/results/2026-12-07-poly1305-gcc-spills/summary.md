# Before/after: gcc spills in the AVX2 Poly1305 (2026-12-07-poly1305-gcc-spills)

- date: `2026-12-07T08:39:28-04:00`
- date_end: `2026-12-07T08:52:47-04:00`
- git_new: `a87249d0fc7ae574769146f4a4e6b7b8f218c6b3 + working tree`
- git_old: `a87249d0fc7ae574769146f4a4e6b7b8f218c6b3`
- runs: `5`
- rounds: `60`
- batch_ms: `4`
- loadavg_start: `0.83 0.89 0.60 1/1382 10256`
- loadavg_end: `1.80 1.71 1.27 1/1389 11866`
- gcc-new: gcc -O2 (this tree); core clock median 3.959 GHz
- gcc-old: gcc -O2 (base main); core clock median 3.926 GHz
- correctness gate (`kci_perf check`): check-gcc-new.csv: pass, check-gcc-old.csv: pass

## gcc: speed-up old/new (time ratio; > 1 = new is faster), 95 % conservative interval

| Op | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | 1.003 [0.997, 1.012] | 1.000 [0.996, 1.010] | 1.019 [1.013, 1.033] | 1.047 [1.037, 1.061] | 1.036 [1.030, 1.045] | 1.091 [1.085, 1.098] | 1.131 [1.122, 1.141] | 1.160 [1.153, 1.171] | 1.163 [1.158, 1.178] | 1.147 [1.140, 1.159] |
| kci KCI-20-Poly1305 aead-dec | 0.993 [0.989, 1.009] | 0.996 [0.987, 1.011] | 1.023 [1.018, 1.033] | 1.047 [1.040, 1.057] | 1.039 [1.032, 1.051] | 1.088 [1.086, 1.096] | 1.137 [1.129, 1.150] | 1.158 [1.152, 1.171] | 1.168 [1.160, 1.182] | 1.152 [1.146, 1.160] |
| kci-engine ChaCha20-Poly1305 aead-enc | 1.004 [0.998, 1.012] | 1.004 [0.998, 1.018] | 1.020 [1.012, 1.030] | 1.040 [1.035, 1.058] | 1.040 [1.033, 1.047] | 1.094 [1.088, 1.111] | 1.136 [1.131, 1.150] | 1.162 [1.151, 1.174] | 1.166 [1.157, 1.180] | 1.152 [1.144, 1.167] |
| kci-engine ChaCha20-Poly1305 aead-dec | 0.995 [0.989, 1.010] | 0.992 [0.987, 1.002] | 1.019 [1.014, 1.032] | 1.039 [1.034, 1.047] | 1.036 [1.031, 1.045] | 1.089 [1.083, 1.108] | 1.133 [1.124, 1.139] | 1.160 [1.149, 1.169] | 1.164 [1.157, 1.175] | 1.159 [1.148, 1.167] |
| kci KCI-20 stream | 1.005 [0.995, 1.012] | 1.006 [0.998, 1.010] | 1.004 [0.999, 1.013] | 1.001 [0.996, 1.005] | 1.008 [0.996, 1.019] | 1.009 [1.002, 1.017] | 1.005 [0.998, 1.017] | 1.006 [1.001, 1.018] | 1.003 [0.998, 1.010] | 1.007 [1.001, 1.017] |
| openssl ChaCha20-Poly1305 aead-enc | 1.003 [0.998, 1.018] | 1.004 [1.001, 1.010] | 1.013 [1.002, 1.022] | 1.004 [0.999, 1.011] | 1.003 [0.996, 1.012] | 1.007 [1.001, 1.021] | 1.006 [1.001, 1.015] | 1.008 [0.997, 1.021] | 0.999 [0.995, 1.008] | 1.003 [0.997, 1.009] |
| libsodium ChaCha20-Poly1305 aead-enc | 0.995 [0.981, 1.014] | 1.006 [0.984, 1.024] | 1.001 [0.978, 1.010] | 0.998 [0.979, 1.012] | 0.998 [0.987, 1.015] | 1.002 [0.995, 1.010] | 1.001 [0.994, 1.015] | 0.997 [0.992, 1.005] | 1.004 [0.996, 1.017] | 1.003 [0.995, 1.015] |
| openssl AES-256-GCM aead-enc | 1.012 [1.005, 1.025] | 1.002 [0.994, 1.023] | 0.998 [0.988, 1.010] | 1.005 [0.998, 1.025] | 1.008 [0.997, 1.020] | 1.003 [0.996, 1.018] | 1.009 [1.000, 1.024] | 1.003 [0.995, 1.013] | 1.006 [1.001, 1.017] | 1.006 [0.999, 1.022] |

### gcc: throughput, MB/s and core cycles/byte (median)

| Op | build | 64 B | 1500 B | 16 KiB | 1 MiB | cpb at 1 MiB |
|---|---|---|---|---|---|---|
| kci KCI-20-Poly1305 aead-enc | old | 86 | 357 | 1536 | 1821 | 2.16 |
| kci KCI-20-Poly1305 aead-enc | new | 86 | 370 | 1737 | 2118 | 1.87 |
| kci KCI-20-Poly1305 aead-dec | old | 74 | 346 | 1513 | 1815 | 2.16 |
| kci KCI-20-Poly1305 aead-dec | new | 74 | 359 | 1720 | 2120 | 1.87 |
| kci-engine ChaCha20-Poly1305 aead-enc | old | 86 | 356 | 1533 | 1816 | 2.16 |
| kci-engine ChaCha20-Poly1305 aead-enc | new | 86 | 370 | 1742 | 2117 | 1.87 |
| kci-engine ChaCha20-Poly1305 aead-dec | old | 75 | 347 | 1516 | 1821 | 2.16 |
| kci-engine ChaCha20-Poly1305 aead-dec | new | 74 | 359 | 1719 | 2119 | 1.87 |
| openssl ChaCha20-Poly1305 aead-enc | old | 164 | 1367 | 2260 | 2344 | 1.67 |
| openssl ChaCha20-Poly1305 aead-enc | new | 164 | 1372 | 2273 | 2342 | 1.69 |

### gcc: KCI AEAD / OpenSSL ChaCha20-Poly1305 time, paired per round (same process)

| build | 16 B | 64 B | 256 B | 1 KiB | 1500 B | 4 KiB | 16 KiB | 64 KiB | 1 MiB | 16 MiB |
|---|---|---|---|---|---|---|---|---|---|---|
| old | 1.828 [1.825, 1.833] | 1.909 [1.905, 1.913] | 2.900 [2.896, 2.904] | 3.075 [3.071, 3.077] | 3.839 [3.837, 3.841] | 1.954 [1.952, 1.955] | 1.476 [1.475, 1.477] | 1.334 [1.333, 1.335] | 1.285 [1.282, 1.288] | 1.262 [1.260, 1.264] |
| new | 1.826 [1.825, 1.829] | 1.913 [1.910, 1.916] | 2.857 [2.854, 2.861] | 2.959 [2.957, 2.962] | 3.714 [3.712, 3.716] | 1.798 [1.798, 1.800] | 1.304 [1.303, 1.305] | 1.156 [1.155, 1.157] | 1.107 [1.105, 1.109] | 1.101 [1.100, 1.102] |

## Constant time (dudect, Welch t by crop percentile)

| target | n | crop 1.000 | crop 0.999 | crop 0.990 | crop 0.950 | crop 0.900 | crop 0.750 | crop 0.500 | max abs t |
|---|---|---|---|---|---|---|---|---|---|
| aead1k | 5000000 | 1.03 | -1.49 | 1.50 | 1.68 | 0.82 | 1.59 | 0.30 | 1.68 |
| aead64 | 5000000 | 0.61 | 0.27 | 1.22 | 0.97 | 1.30 | 1.20 | 0.84 | 1.30 |
| memcmp | 5000000 | 926.22 | 10078.52 | 10216.74 | 10712.84 | 10773.62 | 18389.19 | 17978.55 | 18389.19 |
| poly1k | 5000000 | 0.33 | 0.84 | 1.02 | 0.50 | 0.96 | -1.17 | -1.77 | 1.77 |

## Pre-registered criteria (E-002)

- Q1 gcc: aead-enc 1 MiB speed-up 1.163 [1.158, 1.178]; needs lower bound > 1.00 (predicted 1.04-1.15): **pass** (prediction missed)
- Q2 gcc: aead-dec 1 MiB speed-up 1.168 [1.160, 1.182]; needs lower bound > 1.00 (predicted 1.04-1.15): **pass** (prediction missed)
- Q3 gcc: enc 256 B speed-up 1.019 [1.013, 1.033]; needs lower bound >= 0.99: **pass**
- Q4 gcc: enc 16 B ratio 1.003 [0.997, 1.012]: **pass**
- Q4 gcc: enc 64 B ratio 1.000 [0.996, 1.010]: **pass**
- Q5 gcc: control kci KCI-20 stream: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- Q5 gcc: control openssl ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- Q5 gcc: control libsodium ChaCha20-Poly1305 aead-enc: ratios outside 0.97-1.03 at 0 of 10 sizes : **pass**
- Q6 poly1k: max |t| = 1.77; needs < 4.5: **pass**
- Q6 aead1k: max |t| = 1.68; needs < 4.5: **pass**
- Q6 aead64: max |t| = 1.30; needs < 4.5: **pass**
- Q6 control memcmp: max |t| = 18389.2; must be > 10: **pass**

