---
name: verify-kci
description: Prove a change to KCI-20 works by driving the real `kci` file-encryption CLI (keygen, enc, dec, tamper refusal, C/Python interop) and keeping a transcript as evidence. Use after changing anything under src/, include/, cli/ or tools/kci_file.py, before claiming the change works; unit tests (`make test`) are a separate, complementary check.
---

# verify-kci

KCI-20 is an experimental ARX stream cipher. Its user surface is the `kci` command-line tool (`cli/kci.c`): `keygen`,
`enc`, `dec`, `selftest`, `bench`. The C library (`include/kci/kci.h`, `src/`) sits behind it, and `tools/kci_file.py` is an
independent Python implementation of the same file format. Secondary surfaces, not driven here: the library API (covered
by `make test`), and the research tools under `tools/analysis/` (long-running; see the Gotchas in `features/README.md`).

Everything goes through one helper. Run it from the repository root with a POSIX shell. On Windows, run it inside WSL:
`wsl -e sh .claude/skills/verify-kci/verify.sh ...`.

## Launch

```sh
sh .claude/skills/verify-kci/verify.sh launch
```

Builds `build-verify/kci` with the repo's Makefile, in its own build folder, so a long research job using `build/` is
never disturbed. Then it runs the built-in known-answer tests. **Ready** is the line `ready: .../build-verify/kci (kci X.Y.Z ...)`.
There is no server: every drive starts the binary afresh in its own temp folder, so runs can go side by side.

## Doctor

```sh
sh .claude/skills/verify-kci/verify.sh doctor
```

Read-only. It checks three things: the binary exists, it is current with the sources (`make -q`), and `kci selftest`
passes. It also prints the version and commit (`unknown` where git cannot read the checkout, e.g. a Windows-made worktree
seen from WSL). Run it first whenever a result looks odd. `STALE binary` means: run launch.

## Drive

```sh
sh .claude/skills/verify-kci/verify.sh features          # keygen roundtrip-keyfile roundtrip-password tamper-refusal interop-python
sh .claude/skills/verify-kci/verify.sh run roundtrip-keyfile
```

Each feature runs the real CLI with the arguments a user would type, in a fresh `mktemp -d` folder. Each check logs the
command, its exit code, its output and a PASS/FAIL claim. The exit status is 0 only if every check passed. The last
lines name the evidence folder and the run folder. What each feature does and proves is in `features/` (start at
`features/README.md`). To prove a change, drive every feature the map lists for the code you touched, not one
convenient entry point.

To check something no feature covers yet, add a function `f_<name>` in `verify.sh` using `step` (run and log a command)
and `expect` (record a claim). Add it to `FEATURES` and give it a file in `features/`.

## Evidence

Per run: `.scratch/verify/<UTC time>-<feature>-<pid>/evidence/` (git-ignored; the repo is public).

- `transcript.log`: every command as typed, its stdout and stderr, its exit code, the PASS/FAIL claim after it, file
  listings after the journey, and SHA-256 hashes where files matter.
- `result.txt`: the claims and the summary line.

Proof standards:
- Drive the CLI, not internal functions.
- Check the end state on disk (output file equal to the original, no output file after a refusal, no `kci-tmp` files,
  0600 modes), not only exit codes.
- A refusal is proved by the exit code (2 = authentication failure, 1 = other error) and the absence of output.
- No mocks: everything here is local.

Quote `result.txt` and point to the transcript when reporting.

## Cleanup

```sh
sh .claude/skills/verify-kci/verify.sh cleanup <run folder printed by run>
```

Removes only that run's temp work folder (recorded in `<run folder>/workdir`; it refuses any path outside
`$TMPDIR/verify-kci.*`). The evidence stays. Kill nothing by name: the CLI exits by itself; `bench` is the only slow
command, and its process is the one you started. `build-verify/` may stay (git-ignored); `rm -rf build-verify` if asked.

## Helpers

- `verify.sh` (this folder): `launch | doctor | run FEATURE | cleanup RUNDIR | features`. Needs sh, make, a C compiler,
  python3 (interop-python and tamper-refusal), and sha256sum or shasum.
