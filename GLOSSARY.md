# KCI-20 glossary

The words this project uses for KCI-20 and its evaluation. The normative definitions are in
[docs/KCI-20-Specification.md](docs/KCI-20-Specification.md); this file names the terms and says which synonyms to avoid.

## The cipher

**Loop**: one of the 8 round variants, numbered 0–7. A loop is a rotation set plus a round-constant base `packed[s]`.
Each loop is named after a Krark-Clan Ironworks combo from the 2023 Python cipher. _Avoid_: variant, mode, round type.

**Deck**: the key's secret schedule, one loop for each of the 20 rounds (60 bits). Dealt once per key, never per block.
_Avoid_: schedule (unqualified), permutation.

**Dealing**: key setup. One block-function call with the key-setup constants, whose words W0 and W1 give the deck (spec §4.2).
_Avoid_: shuffling (the "shuffle deck" constant is only a name).

**Deck start**: the first 3 picks of a deck. There are 8³ = 512; rotation tables are judged over all of them.

**Rotation set** (ρ1, ρ2, ρ3, ρ4): the four rotation amounts of one loop. ρ1 = 8 and ρ3 = 16 in every loop; ρ2 and ρ4 are key-chosen
through the deck.

**Rotation table**: the 8 rotation sets, one per loop (spec §4.3). It is normative; `kci_rotsearch` documents where it came from.

**Activation** `A_ρ(a, b, c, d)`: the quarter round under one loop's rotation set. _Avoid_: quarter round (ChaCha's term), QR.

**Round constant** `RC(r, s)`: `packed[s] + (r + 1) × 0x9E3779B9`, XORed into `S[r mod 4]` before each round.

**Round table**: the expanded per-key table (rotation set and round constant for each of the 20 rounds) kept in the key context after
dealing. The deck itself is wiped.

**Zones**: the four state rows: Stack (constants), Battlefield (key words 0–3), Hand (key words 4–7), Library (counter and nonce).

**Domain**: which stack constants a block-function call uses: AEAD, raw stream, or key setup. No two domains share a keystream block.

**Raw mode**: counter-mode encryption without a tag. _Avoid_: stream mode (both modes are stream modes).

**AEAD mode**: the default; the RFC 8439 Poly1305 composition with KCI-20 in place of ChaCha20.

**File format**: the `kci` tool's container (spec §10). Versions are numbered; the magic's last byte is the format number.

## Evaluation

**ChaCha20 bar**: a measure on which KCI-20 must be no weaker than ChaCha20 at the same round count, for every deck start.

**Trail weight**: the SAT-proven minimum weight of a differential or linear trail (`kci_trails.py`). The 3-round bars are 12 and 6.

**PNB**: probabilistic neutral bit, from the Aumasson et al. key-recovery attack measured by `kci_compare pnb*`.
_Avoid_: neutral key bit.

**Deck known / deck unknown**: whether an attack is measured with the deck given to the attacker or freshly random per sample.

**Pre-registered / post hoc**: whether an experiment's predictions were written down before it ran. Results tables keep the label.
