import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.normalize import TokenRecord
from scripts.stats import (
    baseline_report,
    benjamini_hochberg,
    entropy_glyph_conditional,
    glyph_position_counts,
    index_of_coincidence,
    js_divergence,
    kl_divergence,
    shannon_entropy,
    subset_summaries,
    word_length_histogram,
    write_baseline_json,
    zipf_slope,
)


def rec(text, section="herbal", hand="1", currier="A", token_index=0, currier_hand="1"):
    return TokenRecord(
        source="s", page="f1r", locus="f1r.1", line_no=1, token_index=token_index,
        raw=text, normalized=text, uncertain=False, illegible=False,
        section=section, hand=hand, alphabet="Eva-", currier=currier,
        currier_hand=currier_hand,
    )


class StatsTests(unittest.TestCase):
    def test_entropy(self):
        self.assertAlmostEqual(shannon_entropy({"a": 1, "b": 1, "c": 1, "d": 1}), 2.0)
        self.assertEqual(shannon_entropy({"a": 4}), 0.0)

    def test_index_of_coincidence(self):
        self.assertAlmostEqual(index_of_coincidence("ABAB"), 1.0 / 3.0)

    def test_zipf_slope(self):
        self.assertLess(zipf_slope({"a": 4, "b": 2, "c": 1}), 0.0)

    def test_word_length_histogram(self):
        self.assertEqual(word_length_histogram(["a", "bb", "cc"]), {1: 1, 2: 2})

    def test_glyph_positions(self):
        pos = glyph_position_counts(["abc"])
        self.assertEqual(pos["a"]["first"], 1)
        self.assertEqual(pos["b"]["middle"], 1)
        self.assertEqual(pos["c"]["last"], 1)

    def test_conditional_entropy(self):
        self.assertAlmostEqual(entropy_glyph_conditional(["ab", "ac"]), 1.0)
        self.assertEqual(entropy_glyph_conditional(["a", "b"]), 0.0)

    def test_js_divergence(self):
        self.assertAlmostEqual(js_divergence({"a": 1}, {"a": 1}), 0.0)
        self.assertAlmostEqual(js_divergence({"a": 1}, {"b": 1}), 1.0)
        value = js_divergence({"a": 3, "b": 1}, {"a": 1, "b": 3})
        self.assertGreater(value, 0.0)
        self.assertLessEqual(value, 1.0)

    def test_kl_divergence_and_bh(self):
        self.assertAlmostEqual(kl_divergence({"a": 1}, {"a": 1}), 0.0)
        self.assertGreater(
            kl_divergence({"a": 3, "b": 1}, {"a": 1, "b": 3}), 0.0
        )
        disjoint = kl_divergence({"a": 1}, {"b": 1})
        self.assertGreater(disjoint, 0.0)
        self.assertTrue(math.isfinite(disjoint))
        self.assertEqual(benjamini_hochberg([]), [])
        adjusted = benjamini_hochberg([0.01, 0.04, 0.03, 0.002])
        self.assertEqual(len(adjusted), 4)
        for actual, expected in zip(
            adjusted, [0.02, 0.04, 0.04, 0.008], strict=True
        ):
            self.assertAlmostEqual(actual, expected, places=6)

    def test_divergences_deterministic_across_hash_seeds(self):
        code = (
            "from scripts.stats import js_divergence, kl_divergence; "
            "a = {f'k{i}': i + 1 for i in range(60)}; "
            "b = {f'k{i}': (i * 7) % 13 + 1 for i in range(60)}; "
            "print(repr(js_divergence(a, b)), repr(kl_divergence(a, b)))"
        )
        outputs = set()
        for seed in (1, 2, 3, 4):
            env = dict(os.environ, PYTHONHASHSEED=str(seed))
            outputs.add(
                subprocess.check_output(
                    [sys.executable, "-c", code], env=env, text=True
                ).strip()
            )
        self.assertEqual(len(outputs), 1)

    def test_subset_summaries(self):
        records = [
            rec("abc", section="herbal", hand="1", currier="A", token_index=0, currier_hand="1"),
            rec("abd", section="astronomical", hand="2", currier="B", token_index=1, currier_hand="X"),
        ]
        summaries = subset_summaries(records)
        self.assertIn("herbal", summaries["section"])
        self.assertEqual(summaries["section"]["herbal"]["n_tokens"], 1)
        self.assertEqual(summaries["currier"]["B"]["n_tokens"], 1)
        self.assertEqual(summaries["hand"]["2"]["n_tokens"], 1)
        self.assertEqual(summaries["currier_hand"]["X"]["n_tokens"], 1)

    def test_baseline_report_and_json(self):
        records = [
            rec("abc", token_index=0),
            rec("abd", section="astronomical", hand="2", currier="B", token_index=1),
        ]
        report = baseline_report(records)
        self.assertIn("glyph_counts", report)
        self.assertIn("word_counts", report)
        self.assertIn("section_counts", report)
        self.assertIn("entropy_glyph_conditional", report)
        self.assertIn("glyph_position_counts", report)
        self.assertIn("subset_summaries", report)
        self.assertEqual(report["line_initial_tokens"], 1)
        self.assertEqual(report["line_medial_tokens"], 1)
        self.assertIn("currier_counts", report)
        self.assertIn("currier_hand_counts", report)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "baseline.json"
            write_baseline_json(report, path)
            self.assertTrue(path.exists())
