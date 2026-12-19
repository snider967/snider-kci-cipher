"""Tests for tools/analysis/pnb_ci.py (E-022). Expected values come from kci_compare's own printed output in the committed
data files, or from published worked examples; none is recomputed the way the code computes it.

run: python3 -I -m unittest discover -s tests/analysis
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "analysis"))

import pnb_ci  # noqa: E402

E013 = os.path.join(ROOT, "docs", "data", "2026-12-08-x86_64", "pnbtail-r6-f3.txt")
REPEAT = os.path.join(ROOT, "docs", "data", "2026-12-10-x86_64", "pnbrepeat-r6.txt")


class CostMatchesKciCompare(unittest.TestCase):
    """log2_time(m, eps) must print what pn_log2_time in kci_compare.c printed."""

    def test_chacha20_six_rounds(self):
        # pnbrepeat-r6.txt: "sweep chacha_s1 best pnbs 140 ... confirm_eps -0.002864 confirm_log2_time 141.5"
        self.assertEqual(round(pnb_ci.log2_time(256 - 140, -0.002864), 1), 141.5)

    def test_cheapest_deck(self):
        # pnbrepeat-r6.txt: "sweep kci_deck230 best pnbs 136 ... confirm_eps -0.105522 confirm_log2_time 136.4"
        self.assertEqual(round(pnb_ci.log2_time(256 - 136, -0.105522), 1), 136.4)

    def test_small_pnb_set(self):
        # pnbrepeat-r6.txt: "sweep kci_deck167 best pnbs 80 ... confirm_eps 0.009822 confirm_log2_time 196.7"
        self.assertEqual(round(pnb_ci.log2_time(256 - 80, 0.009822), 1), 196.7)


class MultipleComparisons(unittest.TestCase):
    # Benjamini and Hochberg (1995), section 4.1: 15 p-values; at 0.05 their procedure rejects 4, Bonferroni-type (Holm) 3.
    BH1995 = [0.0001, 0.0004, 0.0019, 0.0095, 0.0201, 0.0278, 0.0298, 0.0344, 0.0459, 0.3240, 0.4262, 0.5719, 0.6528,
              0.7590, 1.000]

    def test_holm_adjusted_values(self):
        # R: p.adjust(c(0.01, 0.02, 0.03, 0.04, 0.05), "holm")
        got = pnb_ci.holm([0.01, 0.02, 0.03, 0.04, 0.05])
        for g, e in zip(got, [0.05, 0.08, 0.09, 0.09, 0.09]):
            self.assertAlmostEqual(g, e)

    def test_bh_adjusted_values(self):
        # R: p.adjust(c(0.01, 0.02, 0.03, 0.04, 0.05), "BH")
        for g in pnb_ci.bh([0.01, 0.02, 0.03, 0.04, 0.05]):
            self.assertAlmostEqual(g, 0.05)

    def test_bh1995_rejection_counts(self):
        self.assertEqual(sum(q <= 0.05 for q in pnb_ci.bh(self.BH1995)), 4)
        self.assertEqual(sum(q <= 0.05 for q in pnb_ci.holm(self.BH1995)), 3)

    def test_order_is_kept(self):
        got = pnb_ci.holm([0.04, 0.01])
        self.assertAlmostEqual(got[0], 0.04)
        self.assertAlmostEqual(got[1], 0.02)


class CliOnCommittedData(unittest.TestCase):
    """The counts the paper states (section 'The weak-deck tail') must come out of the raw files."""

    @classmethod
    def setUpClass(cls):
        out = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "analysis", "pnb_ci.py"), E013, REPEAT],
                             capture_output=True, text=True, check=True).stdout
        cls.v = {f[0]: f[1:] for f in (line.split() for line in out.splitlines()) if f}

    def test_stage1_counts(self):
        self.assertEqual(self.v["stage1.decks"], ["256"])
        self.assertEqual(self.v["stage1.unmeasurable"], ["21"])
        self.assertEqual(self.v["stage1.below_chacha"], ["41"])
        self.assertEqual(self.v["stage1.cheapest"], ["136.4"])

    def test_stage2_counts(self):
        self.assertEqual(self.v["stage2.chacha"][0], "141.5")
        self.assertEqual(self.v["stage2.selected_remeasured"], ["41"])
        # Counted by hand from pnbrepeat-r6.txt: 35 selected decks print confirm_log2_time < 141.5. (The draft paper's "30"
        # is not reproduced by any criterion tried on the raw file; see E-022 in the lab notebook.)
        self.assertEqual(self.v["stage2.below_chacha"], ["35"])
        self.assertEqual(self.v["stage2.within_0.6"], ["35"])

    def test_corrected_counts_are_ordered(self):
        holm_n, bh_n, raw = (int(self.v[k][0]) for k in ("stage2.holm_0.05", "stage2.bh_0.05", "stage2.below_chacha"))
        self.assertLessEqual(holm_n, bh_n)
        self.assertLessEqual(bh_n, raw)

    def test_e022_published_figures(self):
        # Regression pin, not an independent check: the figures E-022 reports in docs/KCI-20-Evaluation.md and the paper,
        # from the pre-registered method (costs recomputed from confirm_eps, delta-method SEs). A change here changes the docs.
        self.assertEqual(self.v["stage2.chacha"], ["141.5", "ci95", "141.21", "141.84"])
        self.assertEqual(self.v["stage2.holm_0.05"], ["30"])
        self.assertEqual(self.v["stage2.bh_0.05"], ["30"])
        self.assertEqual(self.v["stage2.shift_mean"], ["+2.94", "median", "-0.01"])
        self.assertEqual(self.v["stage1.max_ci_halfwidth_within_10_bits"][0], "0.92")
        self.assertEqual(self.v["stage2.max_ci_halfwidth_within_10_bits"][0], "0.64")


class FrozenTable:
    """A frozen candidate table (D-062 for v06c, D-070 for v06d): every copy must equal the frozen record."""
    NAME = None

    @classmethod
    def setUpClass(cls):
        rec = dict(line.split(None, 1) for line in open(os.path.join(ROOT, "docs", "data", f"{cls.NAME}-frozen.txt"), encoding="utf-8")
                   if line.strip() and not line.startswith("#"))
        cls.table, cls.sha = rec["table"].strip(), rec["sha256"].strip()

    def test_record_digest(self):
        import hashlib
        self.assertEqual(hashlib.sha256(self.table.encode()).hexdigest(), self.sha)

    def test_c_copy(self):
        import re
        src = open(os.path.join(ROOT, "tools", "analysis", "analysis_common.h"), encoding="utf-8").read()
        body = re.search(rf"kci_table_{self.NAME}\[KCI_LOOPS\]\[4\] = \{{(.*?)\}};", src, re.S).group(1)
        sets = re.findall(r"\{\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\s*\}", body)
        self.assertEqual(";".join(",".join(s) for s in sets), self.table)

    def test_python_copy(self):
        import re
        src = open(os.path.join(ROOT, "tools", "analysis", "kci_trails.py"), encoding="utf-8").read()
        body = re.search(rf"'{self.NAME}': \[(.*?)\],\n", src).group(1)
        sets = re.findall(r"\((\d+), (\d+), (\d+), (\d+)\)", body)
        self.assertEqual(";".join(",".join(s) for s in sets), self.table)


class V06cIsFrozen(FrozenTable, unittest.TestCase):
    NAME = "v06c"


class V06dIsFrozen(FrozenTable, unittest.TestCase):
    NAME = "v06d"

    def test_pinned_digest(self):   # the record itself must not change after D-070
        self.assertEqual(self.sha, "e6e06e4039dc0255d8d494fef262895ac23755c6b9182673d6eb43ca38f7ea8e")


if __name__ == "__main__":
    unittest.main()
