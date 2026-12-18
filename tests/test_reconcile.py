import tempfile
import unittest
from pathlib import Path

from scripts.normalize import TokenRecord
from scripts.reconcile import (
    compare_token_lists,
    levenshtein,
    reconcile_records,
    write_reconciliation_json,
)


def rec(page, locus, idx, text, alphabet="Eva-"):
    return TokenRecord(
        source="s", page=page, locus=locus, line_no=1, token_index=idx,
        raw=text, normalized=text, uncertain=False, illegible=False,
        section="", hand="1", alphabet=alphabet,
    )


class ReconcileTests(unittest.TestCase):
    def test_levenshtein(self):
        self.assertEqual(levenshtein(["a", "b"], ["a", "b"]), 0)
        self.assertEqual(levenshtein(["a", "b"], ["a", "c"]), 1)
        self.assertEqual(levenshtein(["a", "b"], ["a", "b", "c"]), 1)

    def test_compare_token_lists(self):
        r = compare_token_lists(["a", "b"], ["a", "c"])
        self.assertEqual(r["edit_distance"], 1)
        self.assertAlmostEqual(r["exact_match_rate"], 0.5)
        self.assertAlmostEqual(r["normalized_edit_distance"], 0.5)

    def test_cross_alphabet_guard(self):
        p = [rec("f1r", "f1r.1", 0, "a", "Eva-")]
        q = [rec("f1r", "f1r.1", 0, "A", "Curr")]
        with self.assertRaises(ValueError):
            reconcile_records(p, q)
        report = reconcile_records(p, q, allow_cross_alphabet=True)
        self.assertEqual(report["n_loci"], 1)

    def test_eva_variants_are_compatible(self):
        p = [rec("f1r", "f1r.1", 0, "a", "Eva-")]
        q = [rec("f1r", "f1r.1", 0, "a", "EvaT")]
        report = reconcile_records(p, q)
        self.assertEqual(report["n_loci"], 1)
        self.assertEqual(report["unstable_loci"], 0)

    def test_grouping_and_json(self):
        p = [rec("f1r", "f1r.1", 0, "a"), rec("f1r", "f1r.1", 1, "b")]
        q = [rec("f1r", "f1r.1", 0, "a"), rec("f1r", "f1r.1", 1, "c")]
        report = reconcile_records(p, q)
        self.assertEqual(report["n_loci"], 1)
        self.assertEqual(report["n_tokens_primary"], 2)
        self.assertEqual(report["unstable_loci"], 1)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "rec.json"
            write_reconciliation_json(report, path)
            self.assertTrue(path.exists())
