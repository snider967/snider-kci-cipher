# C / Python interoperability

A file encrypted by the C tool decrypts with the independent Python implementation, and the other way round. This
catches a change that alters the format or the cipher on one side only.

## Sub-features

- `c-to-py` `kci enc` output decrypts with `tools/kci_file.py dec`.
- `py-to-c` `tools/kci_file.py enc` output decrypts with `kci dec`.

## How to get to it (user POV)

- `python3 -I tools/kci_file.py enc|dec --key-file KEYFILE IN OUT`, alongside the `kci` commands.

## Driving it with verify.sh

Preconditions: launch and doctor are green; `python3` available.

- **C to Python.** `kci enc -k key x x.kci` (5,000 bytes, the AVX2 path where the CPU has it), then
  `python3 -I tools/kci_file.py dec --key-file key x.kci x.py`. Exit 0; `x.py` equals `x`.
- **Python to C.** `python3 -I tools/kci_file.py enc --key-file key x y.kci`, then `kci dec -k key y.kci y.c`. Exit 0;
  `y.c` equals `x`.
- **Automated.** `verify.sh run interop-python`: 2 checks.

## Gotchas

- The Python tool is slow; keep inputs to a few KB.
- On an ARM machine the 5,000-byte file exercises the NEON path instead of AVX2; record the machine (`uname -m`) with
  the evidence when the change is SIMD-specific.
