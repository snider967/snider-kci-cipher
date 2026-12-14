- Workflows in `.github/workflows/` must pass `tools/check_ci_cost.py`, which fails them if a rule is broken.
- Regenerate `tests/kat_vectors.h` with `make vectors`.
- Regenerate the docs PDFs from docs/*.md with `python3 -I tools/docs/build_pdf.py`.
- Compare library changes before and after with `sh bench/perf/ab_poly1305.sh TAG BASE`.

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
