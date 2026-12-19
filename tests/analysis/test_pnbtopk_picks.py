"""Tests for kci_compare pnbtopk's explicit-picks instances, pPPPPPP[@D] (E-027). They run the built binary at small settings.

run: python3 -I -m unittest discover -s tests/analysis
"""
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BINARY = os.path.join(ROOT, "build", "kci_compare")
ARGS = ["--table", "v06c", "--seedx", "1", "pnbtopk", "6", "3", "16", "8", "2"]
PICKS_5017 = "675121"   # the picks key index 5017 is dealt under v06c (its `deck` line, printed by the run below too)


def run(*instances, args=ARGS):
    return subprocess.run([BINARY, *args, *instances], capture_output=True, text=True)


@unittest.skipUnless(os.path.exists(BINARY), "build/kci_compare not built (make analysis)")
class ExplicitPicks(unittest.TestCase):
    def test_picks_with_the_decks_seeds_repeat_the_dealt_deck(self):
        dealt = run("5017")
        self.assertEqual(dealt.returncode, 0, dealt.stderr)
        self.assertIn("deck kci_deck5017 picks 6 7 5 1 2 1\n", dealt.stdout)
        given = run(f"p{PICKS_5017}@5017")
        self.assertEqual(given.returncode, 0, given.stderr)
        self.assertEqual(given.stdout.replace(f"kci_picks{PICKS_5017}", "kci_deck5017"), dealt.stdout)
        self.assertRegex(given.stdout, rf"topk kci_picks{PICKS_5017} min ")

    def test_other_seeds_without_a_key_index(self):
        a, b = run(f"p{PICKS_5017}@5017").stdout, run(f"p{PICKS_5017}").stdout
        self.assertIn(f"deck kci_picks{PICKS_5017} picks 6 7 5 1 2 1\n", b)
        self.assertNotEqual(a, b)                                   # a fresh search of the same deck
        self.assertEqual(b, run(f"p{PICKS_5017}").stdout)           # and a deterministic one

    def test_a_changed_pick_changes_the_run(self):
        self.assertNotEqual(run("p675121@5017").stdout.replace("675121", ""), run("p675120@5017").stdout.replace("675120", ""))

    def test_picks_and_key_indices_mix_in_one_list(self):
        out = run("chacha", "5017", "p000000").stdout
        self.assertEqual([l.split()[1] for l in out.splitlines() if l.startswith("topk ")], ["chacha", "kci_deck5017", "kci_picks000000"])

    def test_bad_picks_refused(self):
        for bad in ("p", "p67512", "p6751210", "p675128", "p67512x", "p675121@", "p675121@x", "p675121@70000", "p675121@-1", "q675121"):
            r = run(bad)
            self.assertEqual(r.returncode, 2, bad)


if __name__ == "__main__":
    unittest.main()
