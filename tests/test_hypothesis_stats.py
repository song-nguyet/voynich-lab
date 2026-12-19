import math
import random
import statistics
import unittest

from scripts.hypothesis_stats import (
    adjacent_copy_rate,
    bootstrap_records_statistic,
    glyph_multinomial_null,
    page_word_pair_count,
    periodicity_score,
    permutation_summary,
    section_word_separation,
)
from scripts.normalize import TokenRecord


def rec(page, text, section="herbal", hand="1"):
    return TokenRecord(
        source="test",
        page=page,
        locus=f"{page}.1",
        line_no=1,
        token_index=0,
        raw=text,
        normalized=text,
        uncertain=False,
        illegible=False,
        section=section,
        hand=hand,
        alphabet="Eva-",
    )


class HypothesisStatsTests(unittest.TestCase):
    def test_permutation_summary_three_alternatives(self):
        null = [0.0, 1.0, 2.0, 3.0, 4.0]
        greater = permutation_summary(4.0, null, alternative="greater")
        self.assertEqual(greater["n_perm"], 5)
        self.assertEqual(greater["alternative"], "greater")
        self.assertAlmostEqual(greater["p_value"], 2.0 / 6.0)
        self.assertAlmostEqual(greater["null_mean"], 2.0)
        self.assertAlmostEqual(
            greater["null_sd"], statistics.stdev(null)
        )
        self.assertAlmostEqual(
            greater["standardized_effect"],
            (4.0 - 2.0) / statistics.stdev(null),
        )
        self.assertAlmostEqual(greater["min"], 0.0)
        self.assertAlmostEqual(greater["max"], 4.0)

        less = permutation_summary(4.0, null, alternative="less")
        self.assertAlmostEqual(less["p_value"], 6.0 / 6.0)

        two_sided = permutation_summary(4.0, null, alternative="two-sided")
        self.assertAlmostEqual(two_sided["p_value"], 3.0 / 6.0)

    def test_permutation_summary_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            permutation_summary(1.0, [1.0], alternative="sideways")
        with self.assertRaises(ValueError):
            permutation_summary(1.0, [])

    def test_page_word_pair_count(self):
        records = [
            rec("p1", "a"),
            rec("p1", "a"),
            rec("p1", "b"),
            rec("p2", "a"),
            rec("p2", "c"),
        ]
        self.assertEqual(page_word_pair_count(records), 1.0)
        self.assertEqual(page_word_pair_count([]), 0.0)

    def test_periodicity_score_detects_period_two(self):
        score, best_period = periodicity_score(list("ab" * 20))
        self.assertEqual(best_period, 2)
        self.assertAlmostEqual(score, 1.0, places=9)
        self.assertEqual(periodicity_score(["a"]), (0.0, 0))
        rng = random.Random(7)
        balanced = [rng.choice("abcd") for _ in range(240)]
        random_score, _ = periodicity_score(balanced)
        self.assertLess(random_score, 0.5)

    def test_adjacent_copy_rate_equal_and_hamming_one(self):
        rate = adjacent_copy_rate(["abc", "abc", "abd", "xyz"])
        self.assertAlmostEqual(rate, 2.0 / 3.0)
        self.assertEqual(adjacent_copy_rate(["abc"]), 0.0)
        self.assertEqual(adjacent_copy_rate([]), 0.0)

    def test_section_word_separation_structure(self):
        disjoint = [
            rec("p1", "alpha", section="herbal"),
            rec("p2", "beta", section="astronomical"),
        ]
        self.assertGreater(section_word_separation(disjoint), 0.0)
        same = [
            rec("p1", "alpha", section="herbal", hand="1"),
            rec("p2", "beta", section="herbal", hand="1"),
        ]
        self.assertAlmostEqual(section_word_separation(same), 0.0)
        by_hand = [
            rec("p1", "alpha", hand="1"),
            rec("p2", "beta", hand="2"),
        ]
        self.assertGreater(
            section_word_separation(by_hand, label_field="hand"), 0.0
        )
        self.assertEqual(section_word_separation([]), 0.0)

    def test_bootstrap_records_statistic_deterministic(self):
        records = [
            rec("p1", "a"),
            rec("p1", "bb"),
            rec("p2", "ccc"),
            rec("p2", "dddd"),
            rec("p3", "eeeee"),
            rec("p3", "ffffff"),
        ]
        statistic = lambda recs: (
            sum(len(r.normalized) for r in recs) / len(recs) if recs else 0.0
        )
        first = bootstrap_records_statistic(
            records, statistic, n_boot=20, seed=1
        )
        second = bootstrap_records_statistic(
            records, statistic, n_boot=20, seed=1
        )
        self.assertEqual(first, second)
        for key in (
            "estimate",
            "lo",
            "hi",
            "raw_lo",
            "raw_hi",
            "bias",
            "mean",
            "sd",
            "n_boot",
            "seed",
            "unit",
            "method",
        ):
            self.assertIn(key, first)
        self.assertAlmostEqual(first["estimate"], 3.5)
        self.assertAlmostEqual(first["mean"] - first["estimate"], first["bias"])
        self.assertLessEqual(first["raw_lo"], first["raw_hi"])
        self.assertEqual(first["unit"], "page")
        self.assertEqual(
            first["method"], "bias-shifted page-block percentile bootstrap"
        )
        self.assertIsInstance(first["estimate"], float)

    def test_glyph_multinomial_null_matches_metrics(self):
        null = glyph_multinomial_null({"x": {"b": 1, "a": 1}}, 100, n_resamples=500, seed=1)
        self.assertEqual(len(null["index_of_coincidence"]), 500)
        self.assertEqual(len(null["entropy_glyph"]), 500)
        self.assertEqual(null["languages"], ["x"])
        self.assertEqual(null["total"], 500)
        self.assertEqual(null["seed"], 1)
        ic_values = null["index_of_coincidence"]
        entropy_values = null["entropy_glyph"]
        self.assertTrue(all(0.0 <= value <= 1.0 for value in ic_values))
        mean_ic = sum(ic_values) / len(ic_values)
        mean_entropy = sum(entropy_values) / len(entropy_values)
        self.assertGreater(mean_ic, 0.45)
        self.assertLess(mean_ic, 0.55)
        self.assertGreater(mean_entropy, 0.85)
        self.assertLess(mean_entropy, 1.0)
        again = glyph_multinomial_null({"x": {"b": 1, "a": 1}}, 100, n_resamples=500, seed=1)
        self.assertEqual(null, again)

    def test_standardized_effect_none_when_constant_null(self):
        summary = permutation_summary(1.0, [1.0, 1.0, 1.0], alternative="greater")
        self.assertIsNone(summary["standardized_effect"])


if __name__ == "__main__":
    unittest.main()
