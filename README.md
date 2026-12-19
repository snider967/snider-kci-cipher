# snider-kci-cipher
This is a passion project merging my two interests, MtG and Cryptography. Within the code provided here, there are the fundemental building blocks to construct a Krark-Clan Ironworks simulator.
That being said the real purpose of this cipher is to attempt to construct a working, fast and secure cipher by using 'n' iterations of infinite loops.  

## KCI-20 (C rewrite, spec v0.5)
The C rewrite turns the idea into **KCI-20**, a new stream cipher whose key chooses which of 8
Krark-Clan Ironworks loops each of its 20 rounds plays.

- **Specification:** [docs/KCI-20-Specification.md](docs/KCI-20-Specification.md) ([PDF](docs/KCI-20-Specification.pdf))
- **Evaluation against ChaCha20 and AES:** [docs/KCI-20-Evaluation.md](docs/KCI-20-Evaluation.md) ([PDF](docs/KCI-20-Evaluation.pdf)):
  where KCI-20 differs, where it is level, and where it is behind. Raw data in `docs/data/`.
- **White paper (draft):** [docs/paper/kci20.pdf](docs/paper/kci20.pdf), LaTeX source `docs/paper/kci20.tex`: design,
  rationale and the pre-registered evaluation, including probabilistic-neutral-bit key recovery against ChaCha20.

Implementations: portable C11, AVX2 (x86-64, chosen at run time) and NEON (AArch64) for the keystream and Poly1305;
SHA-256 (for the password KDF) uses x86 SHA-NI or ARMv8 SHA-2 instructions when the CPU has them. The portable build and
tests also cross-compile for Cortex-M3/M4 and run under QEMU (`tools/mcu/build_qemu.sh`).

> **Warning:** KCI-20 is original, unreviewed cryptography. It is a research and hobby project; do not use it to protect real data.

**CI** (`.github/workflows/ci.yml`): gcc and clang on Linux x86-64 and Linux ARM64, plus ASan/UBSan, portable,
32-bit and CMake builds. `.github/workflows/study.yml` runs one-off ARM64 measurements on `study/**` branches (free ARM runner). macOS ARM64 (Apple clang) runs separately on every push to main and on demand
(`.github/workflows/macos.yml`), because GitHub's macOS runners are often slow to start. Hard rule: the project costs $0 — free standard runners on the public repo only, checked by
`tools/check_ci_cost.py` before anything else runs.

Build and test (GNU make + a C11 compiler):
```
make test        # library + known-answer tests
make sanitize    # same tests under AddressSanitizer + UndefinedBehaviorSanitizer
make vectors     # regenerate tests/kat_vectors.h from tools/kci_ref.py
make analysis    # security-analysis tools (tools/analysis/), incl. kci_compare (KCI-20 vs ChaCha20 / AES)
python3 -I tools/docs/build_pdf.py   # docs/*.md -> docs/*.pdf (needs python3-markdown and Chrome/Chromium)
python3 -I tools/paper/make_figs.py && (cd docs/paper && latexmk -pdf kci20.tex)   # white paper (needs TeX Live)
```
Use (key file or password; output is written only after the integrity check passes):
```
build/kci keygen my.key
build/kci enc -k my.key secret.txt secret.kci
build/kci dec -k my.key secret.kci secret.txt
build/kci enc secret.txt secret.kci          # prompts for a password (PBKDF2, 600 000 iterations)
build/kci selftest && build/kci bench
```
Files from v0.5 and v0.6 start with `KCI\x03`; files made by v0.4 (`KCI\x02`) or v0.3 (`KCI\x01`) cannot be decrypted by them
(new rotation table, specification §4.3). v0.6 changes the rotation table again but keeps format 3 until file format 4 lands,
so a file made by v0.5 fails authentication under v0.6 instead of being refused by its magic.
The original 2023 Python versions live in `legacy/python/`. Licensed under the Apache License 2.0 (`LICENSE`).
