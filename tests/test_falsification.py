import copy
import unittest

from scripts.falsification import REQUIRED_EVIDENCE, evaluate_candidate


def complete_record():
    record = {
        key: {"passed": True, "evidence": f"artifact://{key}"}
        for key in REQUIRED_EVIDENCE
    }
    record["independent_expert_review"] = {
        "passed": True,
        "evidence": "reports/reviews/independent-review.pdf",
        "reviewer": "Dr. Independent Reviewer",
        "date": "2026-12-18",
    }
    return record


class FalsificationGateTests(unittest.TestCase):
    def test_complete_candidate_passes(self):
        result = evaluate_candidate(complete_record())
        self.assertIs(result["passed"], True)
        self.assertEqual(result["verdict"], "candidate")
        self.assertEqual(result["allowed_label"], "decipherment candidate")
        self.assertEqual(result["missing"], [])
        self.assertTrue(result["note"])
        for key in REQUIRED_EVIDENCE:
            self.assertIn(key, result["criteria"])
            self.assertIs(result["criteria"][key]["passed"], True)

    def test_missing_or_failed_criterion_rejects(self):
        missing = complete_record()
        del missing["out_of_sample_predictions"]
        result = evaluate_candidate(missing)
        self.assertIs(result["passed"], False)
        self.assertEqual(result["verdict"], "negative")
        self.assertEqual(result["allowed_label"], "not a decipherment")
        self.assertEqual(result["missing"], ["out_of_sample_predictions"])
        self.assertIn("negative", result["note"].lower())

        failed = complete_record()
        failed["majority_translation"] = {
            "passed": False,
            "evidence": "translated only two lines",
        }
        result = evaluate_candidate(failed)
        self.assertIs(result["passed"], False)
        self.assertEqual(result["verdict"], "negative")
        self.assertIn("majority_translation", result["missing"])
        self.assertNotIn("we deciphered", result["note"].lower())

        empty_evidence = complete_record()
        empty_evidence["majority_translation"] = {
            "passed": True,
            "evidence": "   ",
        }
        result = evaluate_candidate(empty_evidence)
        self.assertIs(result["passed"], False)
        self.assertIn("majority_translation", result["missing"])

    def test_expert_review_requires_reviewer_and_date(self):
        without_reviewer = complete_record()
        without_reviewer["independent_expert_review"] = {
            "passed": True,
            "evidence": "review attached",
            "date": "2026-12-18",
        }
        result = evaluate_candidate(without_reviewer)
        self.assertIs(result["passed"], False)
        self.assertEqual(result["verdict"], "negative")
        self.assertEqual(result["missing"], ["independent_expert_review"])

        without_date = complete_record()
        without_date["independent_expert_review"] = {
            "passed": True,
            "evidence": "review attached",
            "reviewer": "Dr. Independent Reviewer",
        }
        result = evaluate_candidate(without_date)
        self.assertIs(result["passed"], False)
        self.assertEqual(result["missing"], ["independent_expert_review"])

        with_fields = complete_record()
        result = evaluate_candidate(with_fields)
        self.assertIs(result["passed"], True)
        self.assertEqual(result["verdict"], "candidate")

    def test_malformed_record_does_not_crash(self):
        for malformed in (
            {},
            {"majority_translation": "yes"},
            {"majority_translation": None},
            {"majority_translation": {"passed": "true", "evidence": "x"}},
            {key: {} for key in REQUIRED_EVIDENCE},
            {key: None for key in REQUIRED_EVIDENCE},
            None,
            [],
            "not a mapping",
            17,
        ):
            result = evaluate_candidate(malformed)  # type: ignore[arg-type]
            self.assertIs(result["passed"], False)
            self.assertEqual(result["verdict"], "negative")
            self.assertEqual(result["allowed_label"], "not a decipherment")
            self.assertEqual(set(result["missing"]), set(REQUIRED_EVIDENCE))
            self.assertIn("not a decipherment", result["note"].lower())

        partial = complete_record()
        partial["reproducible_artifact"] = "path/not/a/mapping"
        result = evaluate_candidate(partial)
        self.assertEqual(result["missing"], ["reproducible_artifact"])
        self.assertIs(result["passed"], False)

        duplicate = copy.deepcopy(complete_record())
        self.assertIs(evaluate_candidate(duplicate)["passed"], True)


if __name__ == "__main__":
    unittest.main()
