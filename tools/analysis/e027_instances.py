#!/usr/bin/env python3
"""E-027: the list of replays, drawn once with a fixed seed (pre-registration: docs/data/2026-12-18-x86_64/E-027-preregistration.md).

For each of the 7 weak decks, under its own table: 1 control (the deck's own six picks), 8 keep-backward replays (rounds 1-3
random, rounds 4-6 the deck's own) and 8 keep-forward replays (rounds 1-3 the deck's own, rounds 4-6 random). A random half
is one of the 511 triples other than the deck's own, uniform, with no triple twice in an arm; a replay whose six picks are
already in the list for the same table is redrawn, so every instance name in a table is unique.

The generator is its own splitmix64, not Python's random module, so the list does not depend on the Python version. The
list is committed as e027-instances.txt beside the pre-registration; a test checks that this script still reproduces it.

Each line: TABLE DECK ARM PICKS   (ARM is control, keep_backward or keep_forward; PICKS is six digits, rounds 1..6)

usage: python3 -I tools/analysis/e027_instances.py     (prints the list)
"""
SEED = 0xE027
REPLAYS = 8
WEAK = (   # table, key index, picks of rounds 1..6 (E-026, e026-picks.txt)
    ("v06c", 5060, "613246"),
    ("v06c", 5017, "675121"),
    ("v06c", 5014, "337064"),
    ("v06d", 7033, "033222"),
    ("v06d", 7054, "622115"),
    ("v06d", 7031, "030776"),
    ("v06d", 7002, "333770"),
)
ARMS = ("control", "keep_backward", "keep_forward")
MASK = (1 << 64) - 1


class SplitMix:
    def __init__(self, seed):
        self.s = seed & MASK

    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & MASK
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def triple(self):
        """Three picks 0..7, uniform: the top 9 bits of one output."""
        v = self.next() >> 55
        return f"{v >> 6}{(v >> 3) & 7}{v & 7}"


def instances():
    """[(table, deck, arm, picks)] in run order: per deck its control, its keep-backward replays, its keep-forward replays."""
    rng = SplitMix(SEED)
    used = {(t, p) for t, _, p in WEAK}      # the controls
    out = []
    for table, deck, picks in WEAK:
        fwd, back = picks[:3], picks[3:]
        out.append((table, deck, "control", picks))
        for arm in ARMS[1:]:
            own = fwd if arm == "keep_backward" else back
            drawn = set()
            while len(drawn) < REPLAYS:
                t = rng.triple()
                new = t + back if arm == "keep_backward" else fwd + t
                if t == own or t in drawn or (table, new) in used:
                    continue
                drawn.add(t)
                used.add((table, new))
                out.append((table, deck, arm, new))
    return out


def lines():
    return [f"{t} {d} {a} {p}" for t, d, a, p in instances()]


if __name__ == "__main__":
    print("\n".join(lines()))
