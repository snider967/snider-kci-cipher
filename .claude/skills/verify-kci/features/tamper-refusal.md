# Tamper and wrong-key refusal

Any change to an encrypted file, or the wrong key, makes `kci dec` refuse and write nothing: no partial plaintext, no
temp file.

## Sub-features

- `tamper-header` a flipped bit in the header (offset 5) or in the key commitment (offset 40) is refused.
- `tamper-body` a flipped bit in the body (offset 1000) is refused.
- `tamper-tag` a flipped bit in the last tag byte is refused.
- `wrong-key` another key: exit 2 (authentication failure).
- `truncated` a file cut to 100 bytes is refused.
- `no-residue` no output and no `kci-tmp` file after any refusal.

## How to get to it (user POV)

- `kci dec -k KEYFILE IN OUT` on a damaged or forged file, or with the wrong key file.

## Driving it with verify.sh

Preconditions: launch and doctor are green; `python3` available (it flips the bits).

- **Make a good file.** `kci enc -k key plain.bin good.kci` on 70,000 random bytes.
- **Flip and decrypt.** For each offset in 5, 40, 1000, -1: copy `good.kci`, flip the low bit at that offset, run
  `kci dec -k key t<off>.kci out<off>`. Nonzero exit; no `out<off>`.
- **Wrong key.** `kci dec -k other good.kci wrongkey.out`. Exit 2; no output.
- **Truncate.** `head -c 100 good.kci > short.kci`; `kci dec -k key short.kci short.out`. Nonzero exit; no output.
- **Residue.** `ls -a` shows no `kci-tmp` file.
- **Automated.** `verify.sh run tamper-refusal`: 7 checks.

## Gotchas

- A header flip may exit 1 (malformed header) rather than 2 (authentication failure); both are refusals, so the journey
  accepts any nonzero exit for flips and requires exactly 2 only for the wrong key.
- The full tamper matrix (nonce, mode byte, reserved bytes, downgrade to raw, format 1/2 files) is in
  `tests/cli_test.sh`; this journey is the user-level spot check.
