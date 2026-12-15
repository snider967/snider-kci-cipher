# Key generation

`kci keygen` writes a fresh random 32-byte key file that only its owner can read, and refuses to replace an existing
key unless told to.

## Sub-features

- `keygen-create` writes a 32-byte key with mode 0600.
- `keygen-protect` refuses to overwrite an existing key file.
- `keygen-force` replaces it with `-f`.

## How to get to it (user POV)

- Run `kci keygen KEYFILE` in a terminal; `kci keygen -f KEYFILE` to replace.

## Driving it with verify.sh

Preconditions: launch and doctor are green.

- **Create.** Run `kci keygen key`. Exit 0; `key` is 32 bytes with mode 600.
- **Protect.** Run `kci keygen key` again. Exit 1; `key` is byte-identical to before.
- **Force.** Run `kci keygen -f key`. Exit 0; `key` now differs.
- **Automated.** `sh .claude/skills/verify-kci/verify.sh run keygen` does all three: 5 checks.

## Gotchas

- On a Windows drive under WSL (`/mnt/c/...`) every file shows mode 777, so the 0600 check fails there. `verify.sh`
  works in `$TMPDIR` for this reason; don't move the work folder onto `/mnt/c`.
