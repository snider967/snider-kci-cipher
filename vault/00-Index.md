# Snider-KCI Cipher — Vault Index

> Knowledge base for the **Python → C refactor** of `snider-kci-cipher`.
> Obsidian-compatible (double-bracket wikilinks). Keep this index current whenever a note is added/renamed.

**Status:** Phase 2: spec **v0.5** on `main` (PR #8; D-036, D-037; v0.4 was PRs #4, #5, v0.3 PR #1); CI on 5 platforms (PR #2, $0 hard rule D-025). AVX2 keystream 3.1 GB/s, AEAD 1.27 GB/s; 1336 library + 72 CLI checks. Session 03 SAT trail bounds (PR #7) found 3-round trails lighter than ChaCha in v0.4; v0.5 (every loop (8, ρ2, 16, ρ4)) puts all 512 deck starts at ChaCha's 3-round trail weights. Performance study vs OpenSSL/libsodium: [[Performance-Study-2026-12-06]]. Next: faster 4-round trail model; performance follow-ups (owner).
**Branch:** work on topic branches, PRs into `main` (D-011). PRs #1–#5 are merged and their branches deleted.
**Last updated:** 2026-12-06 (Session 03)
**Upstream:** https://github.com/snider967/snider-kci-cipher (branch `main`, HEAD `235cf8d` at the end of Session 02; the 2023 Python HEAD was `2a837a4`)

## Start here
- [[Project-Overview]] — what the project is and why we are refactoring
- [[Goals-and-Scope]] — refactor goals, non-goals, success criteria
- [[Open-Questions]] — **unanswered questions for the owner**
- [[Decisions-Log]] — every decision, with rationale (ADR-lite)
- Latest handoff → [[2026-12-05-Session-03]]

## Codebase (current Python)
- [[Repository-Map]] — files, history, dependencies
- [[KCI-Loop-Model]] — the MtG combo model that drives key generation
- [[v1-GUI-Block-Cipher]] — `legacy/python/snider_kci_cipher.py` (Tkinter, SHA-256, XOR/ECB)
- [[v2-Lite-Stream-Cipher]] — `legacy/python/kci_cipher_v2_lite.py` (chained keystream)
- [[Known-Issues-and-Quirks]] — bugs and behaviour the port must decide on
- [[Cryptanalysis-Notes]] — security observations, **KCI-20 analysis results** (raw output in `vault/Security/results/`)

## Refactor (C), a redesign rather than a 1:1 port (D-007)
- [[KCI-Primitive-Design]] — **KCI-20 spec v0.5 (accepted)**
- [[C-Architecture-Plan]] — proposed layout, API, build
- [[Porting-Map]] — Python function → C function mapping & status
- [[Test-Vector-Strategy]] — how we prove the C port matches
- [[Performance-Notes]] — where time actually goes, optimisation plan
- [[Performance-Study-2026-12-06]] — **KCI-20 vs OpenSSL / libsodium, full runtime study** (design cost 0; AEAD ≈ ½ OpenSSL ChaCha20-Poly1305; no timing leaks)

## Process
- [[Workflow]] — **hard rules ($0 cost)**, handoff & audit rules for every session
- [[Handoff-Template]] · [[Audit-Template]]
- Sessions: [[2026-11-27-Session-01]] · [[2026-11-27-Session-02]] · [[2026-12-05-Session-03]] · Audits: [[2026-11-27-Session-01-Audit]] · [[2026-11-27-Session-02-Audit]]
