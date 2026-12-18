import tempfile
import unittest
from pathlib import Path

from scripts.normalize import TokenRecord
from scripts.reconcile import (
    compare_token_lists,
    levenshtein,
    reconcile_records,
    render_reconciliation_markdown,
    write_reconciliation_json,
    write_unstable_loci_csv,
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

    def test_missing_extra_and_boundary_metrics(self):
        p = [
            rec("f1r", "f1r.1", 0, "a"),
            rec("f1r", "f1r.1", 1, "b"),
            rec("f1r", "f1r.2", 0, "ab"),
            rec("f1r", "f1r.3", 0, "x"),
        ]
        q = [
            rec("f1r", "f1r.1", 0, "a"),
            rec("f1r", "f1r.1", 1, "b"),
            rec("f1r", "f1r.2", 0, "a"),
            rec("f1r", "f1r.2", 1, "b"),
            rec("f1r", "f1r.4", 0, "y"),
        ]
        report = reconcile_records(p, q)
        self.assertEqual(report["n_loci"], 4)
        self.assertEqual(report["stable_loci"], 1)
        self.assertEqual(report["unstable_loci"], 3)
        self.assertEqual(report["missing_loci"], 1)
        self.assertEqual(report["extra_loci"], 1)
        self.assertEqual(report["boundary_disagreement_loci"], 1)
        self.assertEqual(report["token_count_mismatch_loci"], 1)
        by_locus = {row["locus"]: row for row in report["per_locus"]}
        self.assertTrue(by_locus["f1r.2"]["boundary_only_disagreement"])
        self.assertTrue(by_locus["f1r.3"]["missing_in_replication"])
        self.assertTrue(by_locus["f1r.4"]["extra_in_replication"])
        self.assertFalse(by_locus["f1r.1"]["boundary_only_disagreement"])

    def test_render_reconciliation_markdown_and_unstable_csv(self):
        p = [rec("f1r", "f1r.1", 0, "a"), rec("f1r", "f1r.2", 0, "b")]
        q = [rec("f1r", "f1r.1", 0, "a"), rec("f1r", "f1r.2", 0, "c")]
        report = reconcile_records(p, q)
        report["replication_source"] = "rep.txt"
        markdown = render_reconciliation_markdown({"rep": report})
        self.assertIn("# Transcription reconciliation", markdown)
        self.assertIn("rep", markdown)
        self.assertIn("Unstable loci", markdown)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "unstable_loci.csv"
            write_unstable_loci_csv({"rep": report}, path)
            text = path.read_text(encoding="utf-8")
            self.assertIn("replication,page,locus", text)
            self.assertIn("rep,f1r,f1r.2", text)
            self.assertNotIn("f1r.1", text)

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
