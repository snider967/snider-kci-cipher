# Key-file round trip

A user encrypts a file with a key file and gets the identical file back by decrypting with the same key. The encrypted
file is the plaintext plus a 72-byte header and a 16-byte tag per chunk, and starts with the format-4 header.

## Sub-features

- `kf-enc` encrypts; output size is input + 72 bytes (40-byte header + 32-byte key commitment) + 16 bytes per 64 KiB chunk,
  the short final chunk included (an input that fills its chunks exactly gets an empty final chunk).
- `kf-header` new files start with `4b 43 49 04` (`KCI`, format 4 = KCI-20 v0.6).
- `kf-dec` decrypts to a byte-identical file with mode 0600.
- `kf-no-clobber` refuses to write over an existing output without `-f`.

## How to get to it (user POV)

- `kci enc -k KEYFILE IN OUT`, then `kci dec -k KEYFILE OUT BACK`. `--key-file` is the long form of `-k`.

## Driving it with verify.sh

Preconditions: launch and doctor are green.

- **Encrypt.** Run `kci enc -k key plain.bin plain.kci` on 200,000 random bytes (more than three 64 KiB chunks).
  Exit 0; `plain.kci` is 200,136 bytes (3 full chunks + a 3,392-byte final chunk = 4 tags) and starts with `4b434904`.
- **Decrypt.** Run `kci dec -k key plain.kci plain.out`. Exit 0; `cmp plain.bin plain.out` is equal; mode 600.
- **No clobber.** Run the same `dec` again. Exit 1; nothing overwritten.
- **Automated.** `verify.sh run roundtrip-keyfile`: 6 checks, with SHA-256 of all three files in the transcript.

## Gotchas

- Two encryptions of the same file differ (random nonce), so compare decrypted output, never ciphertexts.
- Chunk and tag edge sizes (0, 16, 65535, 65536, 65537 bytes...) are covered by `tests/cli_test.sh`; run `make test`
  when a change touches chunking.
- The version in the header changes with the file format. If a change bumps the format, update `kf-header`, and say
  so in the change.
