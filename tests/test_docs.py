import hashlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HYPOTHESES = ROOT / "HYPOTHESES.md"
FALSIFICATION = ROOT / "FALSIFICATION.md"
FROZEN_PREREG_SHA256 = (
    "541fb269d4d193d5c7d9c6fc12420d6bd7b255fd37ddebc2055c69f08be9120e"
)


class DocsTests(unittest.TestCase):
    def test_hypotheses_hash_matches_frozen_preregistration(self):
        digest = hashlib.sha256(HYPOTHESES.read_bytes()).hexdigest()
        self.assertEqual(digest, FROZEN_PREREG_SHA256)
    def test_hypotheses_has_all_ids_and_fields(self):
        text = HYPOTHESES.read_text(encoding="utf-8")
        for number in range(1, 9):
            self.assertIn(f"H0{number}", text)
        required_fields = (
            "ID",
            "Hypothesis",
            "Prediction",
            "Test",
            "Metric",
            "Threshold",
            "Split",
            "Decision rule",
            "Date",
            "Registration commit",
        )
        for hypothesis_id in ("H01", "H02", "H03", "H05", "H06", "H07"):
            section_start = text.index(f"### {hypothesis_id}")
            next_heading = text.find("\n### ", section_start + 1)
            section = (
                text[section_start:next_heading]
                if next_heading != -1
                else text[section_start:]
            )
            for field in required_fields:
                self.assertIn(field, section, f"{field} missing in {hypothesis_id}")
        self.assertIn("2026-12-18", text)
        for deferred_id in ("H04", "H08"):
            start = text.index(f"### {deferred_id}")
            next_heading = text.find("\n### ", start + 1)
            section = text[start:next_heading] if next_heading != -1 else text[start:]
            self.assertIn("deferred", section.lower())
        for token in ("10,000", "1,000", "Benjamini", "separate from Neuralese"):
            self.assertIn(token, text)

    def test_falsification_has_seven_criteria_and_no_candidate(self):
        text = FALSIFICATION.read_text(encoding="utf-8")
        lowered = text.lower()
        for keyword in (
            "majority",
            "currier a/b",
            "out-of-sample",
            "two",
            "reproducible",
            "independent expert",
            "negative",
        ):
            self.assertIn(keyword, lowered)
        self.assertIn("no candidate", lowered)
        self.assertIn("| # | criterion | required evidence |", lowered)
        for number in range(1, 8):
            self.assertIn(f"| {number} |", text)

    def test_docs_do_not_claim_decipherment(self):
        forbidden = (
            "we deciphered",
            "has been deciphered",
            "solved the voynich",
        )
        for path in (HYPOTHESES, FALSIFICATION):
            lowered = path.read_text(encoding="utf-8").lower()
            for phrase in forbidden:
                self.assertNotIn(phrase, lowered)


if __name__ == "__main__":
    unittest.main()
