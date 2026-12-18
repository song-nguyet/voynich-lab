import tempfile
import unittest
from pathlib import Path

from scripts.report import (
    render_baseline_markdown,
    render_zipf_svg,
    write_baseline_report,
)


class ReportTests(unittest.TestCase):
    def test_markdown_contains_key_values(self):
        report = {
            "n_tokens": 3,
            "n_types": 2,
            "entropy_glyph": 1.5,
            "entropy_word": 0.9,
            "index_of_coincidence": 0.07,
            "zipf_slope": -1.2,
            "top_words": [["daiin", 2]],
            "section_counts": {"herbal": 3},
            "hand_counts": {"1": 3},
        }
        text = render_baseline_markdown(report)
        self.assertIn("# Voynich baseline", text)
        self.assertIn("3", text)
        self.assertIn("daiin", text)

    def test_markdown_contains_positions_and_currier_hands(self):
        report = {
            "n_tokens": 4,
            "n_types": 2,
            "glyph_position_counts": {
                "a": {"first": 1, "middle": 0, "last": 2},
                "b": {"first": 0, "middle": 1, "last": 0},
            },
            "currier_counts": {"A": 4},
            "currier_hand_counts": {"1": 4},
            "subset_summaries": {
                "currier_hand": {
                    "1": {"n_tokens": 4, "n_types": 2, "entropy_word": 1.0, "zipf_slope": -0.5}
                }
            },
        }
        text = render_baseline_markdown(report)
        self.assertIn("Glyph positions", text)
        self.assertIn("Currier hands", text)
        self.assertIn("| currier_hand | 1 |", text)

    def test_svg_contains_polyline(self):
        svg = render_zipf_svg({"a": 4, "b": 2, "c": 1})
        self.assertIn("<svg", svg)
        self.assertIn("<polyline", svg)

    def test_write_files(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            report = {"n_tokens": 1, "n_types": 1, "entropy_glyph": 0.0,
                      "entropy_word": 0.0, "index_of_coincidence": 0.0,
                      "zipf_slope": 0.0, "top_words": [], "section_counts": {},
                      "hand_counts": {}}
            write_baseline_report(report, td / "baseline.md", td / "zipf.svg")
            self.assertTrue((td / "baseline.md").exists())
            self.assertTrue((td / "zipf.svg").exists())
