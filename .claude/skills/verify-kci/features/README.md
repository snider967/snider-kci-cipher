# KCI-20 CLI verification map

This folder is the maintained source for verifying what a user of the `kci` tool sees. Read this index, then use the
feature file as the recipe. `verify.sh run <feature>` automates each file's journey; the file says what it proves.

## Baseline preconditions

- `sh .claude/skills/verify-kci/verify.sh launch` printed `ready:` and `doctor` reports a current binary and `selftest ok`.
- Each run works in its own fresh `$TMPDIR/verify-kci.*` folder with throwaway keys and passwords. Never point a journey
  at a real key file or real data; the tool's own banner says it is experimental and unreviewed.

## Driving conventions

- Pass keys and passwords as files (`-k FILE`, `--password-file FILE`). Without either, `kci` prompts on the terminal,
  which a script cannot answer.
- Exit codes: 0 success, 1 error (usage, existing output, bad file), 2 authentication failure.
- Treat every command as literal.

## Proof and skip reporting

- CLI proof is the command, stdout, stderr and exit code (all in `transcript.log`), plus the file state afterwards.
- A refusal is proved by a nonzero exit *and* no output file *and* no `kci-tmp` file left.
- Report a journey that could not run with the command and the unmet precondition. Never report one feature as
  verified through another's journey.

## Features

- [Key generation](./keygen.md): `kci keygen`, size, private mode, overwrite protection.
- [Key-file round trip](./roundtrip-keyfile.md): `kci enc -k` / `kci dec -k`, sizes, format header, output protection.
- [Password round trip](./roundtrip-password.md): `--password-file`, PBKDF2 iteration floor, wrong password.
- [Tamper and wrong-key refusal](./tamper-refusal.md): flipped bits, wrong key, truncation.
- [C / Python interoperability](./interop-python.md): files cross between `kci` and `tools/kci_file.py`.

Not mapped: `kci bench` (timing only; slow, and it competes with any long research run for the CPU), `--raw` mode
(experiments only; covered by `tests/cli_test.sh`), and the interactive password prompt (needs a real terminal).
