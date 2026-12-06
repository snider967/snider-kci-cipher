# Open Questions

Back to [[00-Index]] · Answers go to [[Decisions-Log]] once settled.

Status key: 🔴 open · 🟡 provisional default in use · 🟢 answered

## Answered
| # | Question | Answer | Decision |
|---|---|---|---|
| Q1 | Which version(s) to port? | Both, on a shared core | D-006 |
| Q2 | Bit-exact vs redesign? | **Free to redesign**: Python is inspiration, not oracle | D-007 |
| Q3 | Interface? | Library + CLI + GUI | D-008 |
| Q4 | Vault location? | In the repo, committed | D-002 |
| Q5 | Targets? | x86-64 Linux, ARM64, Windows/macOS, **32-bit/microcontrollers** | D-010 |
| Q9 | Git workflow? | Branch + PRs into `main` | D-011 |
| Q13 | Role of KCI in the redesign? | **New original KCI primitive** (KCI loops are the core keystream/round function) | D-009 |
| Q15 | GUI toolkit? | Decide later; library + CLI first | D-008 |
| Q10 | License for the C code? | Apache-2.0 | D-015 |
| Q16 | Key/nonce sizes? | 256-bit key, 96-bit nonce | D-012 |
| Q17 | Authentication? | Optional: AEAD by default, raw stream mode for experiments | D-013 |
| Q18 | v1/v2 as modes or merged? | Merged: v1 → password/KDF front end, v2 → stream core | D-014 |
| Q19 | Domain-separate raw and AEAD modes? | Yes: raw mode gets its own constants (spec v0.3) | D-024 |
| Q20 | Retune the loop rotation sets (spec v0.4)? | Yes, the drafted table and format 2 | D-027, D-028 |
| Q21 | Install a SAT/MILP solver for trail bounds? | Yes, after the v0.4 draft; free PyPI package (D-025) | D-026 |
| Q22 | Loop 4 (KCI, Trawler ×2, Myr, Mox) has a 3-round trail of weight 10: keep, retune, or change the combo? | Measure more, then retune with a "16 rule" | D-033, D-034 |
| Q23 | The ρ1 switch (ρ1 = 8 round then loop 0's ρ1 = 16): keep, retune loop 0, or change the combo? | Retune with ρ1 = 8 for every loop | D-035 |
| Q24 | Adopt the D-035 table as spec v0.5? | Yes | D-036 |
| Q25 | File format for v0.5? | Format 3, v0.4 files refused (like D-028) | D-037 |

## Still open
| # | Question | Status | Notes / default |
|---|---|---|---|
| Q6 | SHA-256 / hash: in-house or a library? | 🟡 | Default **applied** (Session 02): in-house `kci_sha256.c`. Owner did not object. |
| Q7 | Build system? | 🟡 | Default **applied** (Session 02): Makefile + CMakeLists.txt, both tested in CI. Owner did not object. |
| Q8 | Keep the Python files in the repo? | 🟡 | Default **applied** (Session 02): moved to `legacy/python/`. Owner did not object. |
| Q11 | Decrypt from the key (not the keystream)? | 🟡 | With the redesign: yes, key + nonce. |
| Q12 | Arbitrary bytes/files instead of ASCII? | 🟡 | With the redesign: yes. |
| Q14 | A "legacy" mode that reads old v1/v2 ciphertexts? | 🟡 | Default: no (no known stored ciphertexts). |
