- Workflows in `.github/workflows/` must pass `tools/check_ci_cost.py`, which fails them if a rule is broken.
- Regenerate `tests/kat_vectors.h` with `make vectors`.
- Regenerate the docs PDFs from docs/*.md with `python3 -I tools/docs/build_pdf.py`.
- Compare library changes before and after with `sh bench/perf/ab_poly1305.sh TAG BASE`.
- After changing `src/`, `include/`, `cli/` or `tools/kci_file.py`, run the `verify-kci` skill (`.claude/skills/verify-kci/`) before saying the change works. Before landing a change to `src/core/kci_stream.c`, the SIMD sizes or `kci_simd_*` helpers in `src/core/kci_internal.h`, or the `kci_avx2_xor` / `kci_neon_xor` contract, also run `verify-kci-stream` (`sh tests/formal/run.sh`). Each skill's SKILL.md has the steps; on a branch cut before they existed, read them from main.

## Agent skills

### Issue tracker

Local markdown under `.scratch/` (git-ignored; the repo is public). See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the root; the spec is normative. See `docs/agents/domain.md`.

## GBrain Configuration (configured by /setup-gbrain)
- Mode: local-stdio
- Engine: pglite
- Config file: ~/.gbrain/config.json (mode 0600)
- Setup date: 2026-12-14
- MCP registered: Claude Code
- Artifacts sync: full
- Current repo policy: read-write

## GBrain Search Guidance (configured by /sync-gbrain)
<!-- gstack-gbrain-search-guidance:start -->

This worktree's pinned code source answered a source-scoped page read. This
does not verify semantic search or write availability. Prefer gbrain over Grep
when the question is semantic or when you don't know the exact identifier yet;
if a query fails, report that failure rather than assuming the index is healthy.

**This worktree is pinned to a worktree-scoped code source** via the
`.gbrain-source` file in the repo root (kubectl-style context).
`gbrain code-def`, `code-refs`, `code-callers`, `code-callees`, `search`, and
`query` from anywhere under this worktree route to that source by default —
no `--source` flag needed (gbrain >= 0.41.38.0; on older gbrain the call-graph
commands need `--source "$(cat .gbrain-source)"`). Conductor sibling worktrees
of the same repo each have their own pin and their own indexed pages, so
semantic results match the code on disk here.

Call-graph queries (`code-callers`/`code-callees`) also need the graph to be
built first. A `count: 0` has several causes, and only one is fixed by
`/sync-gbrain --dream` (or `--full`): the graph was never built. Check the others
first: the source may hold no code at all (`gbrain code-def <any-symbol>
--source <id>` answers `status: out_of_scope`), the symbol may be dotted (these
verbs take a bare name), or `--all-sources` was used. `--dream` also needs a
schema pack that extracts code symbols; on another pack it completes, the graph
stays empty and it reports a WARN. `code-def`/`code-refs` need the same
extraction.

Two indexed corpora available via the `gbrain` CLI:
- This worktree's code (auto-pinned via `.gbrain-source`).
- `~/.gstack/` curated memory: the `gstack-artifacts-<user>` source, named after
  the repo `gstack-artifacts-init` creates (lowercased and cut to 32 characters;
  `gbrain sources list` shows the exact id).

Prefer gbrain when:
- "Where is X handled?" / semantic intent, no exact string yet:
    `gbrain search "<terms>"` or `gbrain query "<question>"`
- "Where is symbol Y defined?" / symbol-based code questions:
    `gbrain code-def <symbol>` or `gbrain code-refs <symbol>`
- "What calls Y?" / "What does Y depend on?":
    `gbrain code-callers <symbol>` / `gbrain code-callees <symbol>`
- "What did we decide last time?" / past plans, retros, learnings:
    `gbrain search "<terms>" --source gstack-artifacts-<user>`

Grep is still right for known exact strings, regex, multiline patterns, and
file globs. Run `/sync-gbrain` after meaningful code changes. For ongoing
auto-sync across all worktrees, gbrain can add a background job once per
machine. Before you add it, tell the user this one line: "Adding a background
job called com.gbrain.autopilot that keeps gbrain's index of your repos fresh
on a schedule. You'll see it under System Settings → General → Login Items on
a Mac, or as gbrain-autopilot.service in `systemctl --user` on Linux. Remove it
with: gbrain autopilot --uninstall". Then run `gbrain autopilot --install`.

Safety: don't run `/sync-gbrain` while `gbrain autopilot` is active — the
orchestrator refuses destructive source ops when it detects a running autopilot
to avoid racing it. Prefer registering user repos with `gbrain sources
add --path <dir>` (no `--url`): URL-managed sources can auto-reclone, and the
sync code walk for them requires an explicit `--allow-reclone` opt-in.

<!-- gstack-gbrain-search-guidance:end -->
