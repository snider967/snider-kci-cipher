# Password round trip

A user encrypts with a password (stretched with PBKDF2) and decrypts with the same password. A wrong password is refused
as an authentication failure, and the tool will not accept fewer iterations than its floor.

## Sub-features

- `pw-roundtrip` encrypts and decrypts with `--password-file`.
- `pw-wrong` wrong password: exit 2, no output.
- `pw-floor` fewer than 100,000 iterations refused, no output.

## How to get to it (user POV)

- `kci enc --password-file PWFILE [-i ITER] IN OUT`, `kci dec --password-file PWFILE IN OUT`.
- With no key option, `kci` prompts for the password on the terminal (not driven here).

## Driving it with verify.sh

Preconditions: launch and doctor are green.

- **Round trip.** `kci enc --password-file pw -i 100000 note.txt note.kci`, then `kci dec --password-file pw note.kci note.out`.
  Both exit 0; `note.out` equals `note.txt`.
- **Wrong password.** `kci dec --password-file pw.bad note.kci wrong.out`. Exit 2; no `wrong.out`.
- **Floor.** `kci enc --password-file pw -i 99999 note.txt low.kci`. Nonzero exit; no `low.kci`.
- **Automated.** `verify.sh run roundtrip-password`: 4 checks.

## Gotchas

- Only the first line of the password file is the password.
- The journey uses the 100,000-iteration minimum for speed. The default (600,000) takes noticeably longer; the default
  path is covered by `tests/cli_test.sh`.
