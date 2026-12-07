# E-005: NEON keystream on ARM64

`summary.md` is the output of `ab_analyze.py` for GitHub Actions run 47836093412 (workflow `bench`, branch `bench/neon-pilot`,
runner `ubuntu-24.04-arm`, 2026-12-07), copied unchanged from the job log. Settings: `bench/perf/bench-ci.env` at `db5e3f2`.

The raw CSVs of this run are **not available**: the workflow printed them as one base64 line, and that line was dropped
from the job log (it worked for the smaller pilot). The workflow now wraps the base64 at 76 columns. The run took 16 minutes
of the job's 20-minute limit, so larger settings need a second job or fewer rounds.
