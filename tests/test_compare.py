import math
import unittest
from pathlib import Path

from scripts.compare import (
    METRICS,
    bootstrap_records_ci,
    compare_with_controls,
    distribution_divergences,
    feature_stability,
    permutation_test_mean_difference,
    render_comparison_markdown,
    sample_tokens,
    summarize_null,
    token_metrics,
    word_length_js,
)
from scripts.controls import extract_conllu_tokens, read_control_tokens
from scripts.normalize import TokenRecord

FIX = Path(__file__).parent / "fixtures" / "controls"


def make_record(
    text,
    page="f1r",
    section="herbal",
    hand="1",
    currier="A",
    token_index=0,
):
    return TokenRecord(
        source="s",
        page=page,
        locus=f"{page}.1",
        line_no=1,
        token_index=token_index,
        raw=text,
        normalized=text,
        uncertain=False,
        illegible=False,
        section=section,
        hand=hand,
        alphabet="Eva-",
        currier=currier,
    )


class ControlTests(unittest.TestCase):
    def test_extract_conllu_tokens(self):
        text = (FIX / "sample.conllu").read_text(encoding="utf-8")
        self.assertEqual(
            extract_conllu_tokens(text), ["abc", "def", "déjà", "vu"]
        )

    def test_read_control_tokens(self):
        self.assertEqual(
            read_control_tokens(FIX / "sample.conllu"),
            ["abc", "def", "déjà", "vu"],
        )


class CompareTests(unittest.TestCase):
    def test_token_metrics_has_expected_keys(self):
        metrics = token_metrics(["abc", "abd", "abc"])
        self.assertEqual(metrics["n_tokens"], 3)
        self.assertEqual(metrics["n_types"], 2)
        for key in METRICS:
            self.assertIn(key, metrics)

    def test_summarize_null_effect_size_and_range(self):
        values = [
            {"entropy_word": 9.0},
            {"entropy_word": 11.0},
        ]
        baseline = {"entropy_word": 13.0}
        summary = summarize_null(values, baseline)
        # metrics missing from the synthetic dicts are skipped rather than crashing
        entry = summary["metrics"]["entropy_word"]
        self.assertAlmostEqual(entry["mean"], 10.0)
        self.assertGreater(entry["sd"], 0.0)
        self.assertAlmostEqual(entry["delta"], 3.0)
        self.assertEqual(entry["z_score"], entry["cohens_d"])
        self.assertGreater(entry["z_score"], 0.0)
        self.assertTrue(entry["outside_range"])

    def test_summarize_null_constant_series_has_no_z(self):
        values = [{"entropy_word": 5.0}, {"entropy_word": 5.0}]
        summary = summarize_null(values, {"entropy_word": 5.0})
        entry = summary["metrics"]["entropy_word"]
        self.assertEqual(entry["sd"], 0.0)
        self.assertIsNone(entry["z_score"])
        self.assertFalse(entry["outside_range"])

    def test_summarize_null_tolerates_float_noise_in_constant_series(self):
        values = [
            {"entropy_word": 5.0 - 1e-14},
            {"entropy_word": 5.0 + 1e-14},
        ]
        summary = summarize_null(values, {"entropy_word": 5.0})
        entry = summary["metrics"]["entropy_word"]
        self.assertFalse(entry["outside_range"])
        self.assertIsNone(entry["z_score"])

    def test_compare_with_controls(self):
        controls = {
            "lat": {"entropy_word": 9.0},
            "ita": {"entropy_word": 9.5},
            "deu": {"entropy_word": 9.2},
        }
        voynich = {
            "ZL3b": {"entropy_word": 12.0},
            "IT2a": {"entropy_word": 11.8},
            "RF1b": {"entropy_word": 12.1},
        }
        comparison = compare_with_controls(voynich, controls)
        entry = comparison["metrics"]["entropy_word"]
        self.assertEqual(entry["transcription_sides"]["ZL3b"], "above")
        self.assertEqual(entry["cohens_d"]["ZL3b"], entry["z_scores"]["ZL3b"])
        self.assertTrue(entry["stable_outside_relation"])
        self.assertTrue(entry["outside_control_range"]["ZL3b"])
        self.assertAlmostEqual(entry["control_max"], 9.5)

    def test_compare_with_controls_unstable_side(self):
        controls = {"a": {"entropy_word": 10.0}}
        voynich = {
            "p": {"entropy_word": 12.0},
            "r": {"entropy_word": 8.0},
        }
        comparison = compare_with_controls(voynich, controls)
        entry = comparison["metrics"]["entropy_word"]
        self.assertFalse(entry["stable_outside_relation"])
        self.assertEqual(entry["transcription_sides"]["p"], "above")
        self.assertEqual(entry["transcription_sides"]["r"], "below")

    def test_compare_with_controls_all_within_is_not_stable_outside(self):
        controls = {"a": {"entropy_word": 10.0}, "b": {"entropy_word": 12.0}}
        voynich = {"p": {"entropy_word": 11.0}}
        comparison = compare_with_controls(voynich, controls)
        entry = comparison["metrics"]["entropy_word"]
        self.assertFalse(entry["stable_outside_relation"])
        self.assertEqual(entry["transcription_sides"]["p"], "within")
        self.assertFalse(entry["outside_control_range"]["p"])

    def test_render_comparison_markdown(self):
        metrics = token_metrics(["abc", "abd", "abc"])
        controls = {"lat": token_metrics(["abc", "abd"])}
        transcriptions = {"ZL3b": metrics}
        comparison = {
            "balanced_sample_tokens": 2,
            "transcriptions_balanced": transcriptions,
            "controls_balanced": controls,
            "control_comparison": compare_with_controls(
                transcriptions, controls
            )["metrics"],
            "null_summary": {
                "seeds": [1, 2],
                "baseline": metrics,
                "models": {
                    "shuffle_words": summarize_null(
                        [metrics, metrics], metrics
                    )
                },
            },
        }
        markdown = render_comparison_markdown(comparison)
        self.assertIn("# Voynich Phase 1 comparison", markdown)
        self.assertIn("Known-language controls", markdown)
        self.assertIn("Null models", markdown)
        self.assertIn("shuffle_words", markdown)
        self.assertIn("lat", markdown)

    def test_sample_tokens_is_deterministic_and_bounded(self):
        tokens = [f"w{i}" for i in range(10)]
        first = sample_tokens(tokens, 4, seed=1)
        second = sample_tokens(tokens, 4, seed=1)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 4)
        self.assertTrue(set(first).issubset(set(tokens)))
        self.assertEqual(sample_tokens(tokens, 20, seed=1), tokens)

    def test_word_length_js(self):
        self.assertAlmostEqual(word_length_js(["ab", "cd"], ["ab", "cd"]), 0.0)
        diff = word_length_js(["a", "bb"], ["a", "bb", "bb"])
        self.assertGreater(diff, 0.0)
        self.assertLessEqual(diff, 1.0)

    def test_distribution_divergences(self):
        same = distribution_divergences(["abc", "def"], ["abc", "def"])
        self.assertAlmostEqual(same["word_length_js"], 0.0)
        self.assertAlmostEqual(same["glyph_js"], 0.0)
        self.assertAlmostEqual(same["word_length_kl"], 0.0)
        self.assertAlmostEqual(same["glyph_kl"], 0.0)
        diff = distribution_divergences(
            ["abc", "def", "abc"], ["xy", "xy", "x"]
        )
        for key in ("word_length_js", "glyph_js", "word_length_kl", "glyph_kl"):
            self.assertGreater(diff[key], 0.0)
            self.assertTrue(math.isfinite(diff[key]))

    def test_bootstrap_records_ci(self):
        records = [
            make_record("abc", page="f1r", token_index=0),
            make_record("abd", page="f1r", token_index=1),
            make_record("abe", page="f1v", token_index=0),
            make_record("bbc", page="f1v", token_index=1),
            make_record("abc", page="f2r", token_index=0),
            make_record("bcd", page="f2r", token_index=1),
        ]
        first = bootstrap_records_ci(records, n_boot=40, seed=1)
        second = bootstrap_records_ci(records, n_boot=40, seed=1)
        self.assertEqual(first, second)
        self.assertEqual(first["n_boot"], 40)
        self.assertEqual(first["unit"], "page")
        self.assertEqual(set(first["metrics"]), set(METRICS))
        estimate = token_metrics([r.normalized for r in records])
        entry = first["metrics"]["entropy_word"]
        self.assertAlmostEqual(entry["estimate"], estimate["entropy_word"])
        self.assertLessEqual(entry["lo"], entry["hi"])
        self.assertAlmostEqual(entry["bias"], entry["mean"] - entry["estimate"])
        self.assertAlmostEqual(entry["raw_lo"] - entry["bias"], entry["lo"])
        self.assertAlmostEqual(entry["raw_hi"] - entry["bias"], entry["hi"])
        self.assertIn("mean_word_length", first["metrics"])

    def test_permutation_test_mean_difference(self):
        a = [1.0, 2.0, 3.0, 4.0, 5.0]
        b = [6.0, 7.0, 8.0, 9.0, 10.0]
        result = permutation_test_mean_difference(a, b, seed=1)
        self.assertGreaterEqual(result["n_perm"], 10000)
        self.assertAlmostEqual(result["observed_difference"], -5.0)
        self.assertLess(result["cohens_d"], 0.0)
        self.assertLess(result["p_value"], 0.05)
        self.assertEqual(result["p_value"], permutation_test_mean_difference(a, b, seed=1)["p_value"])

    def test_feature_stability_rule(self):
        control_comparison = {
            "entropy_word": {
                "transcription_sides": {"p": "above", "q": "above"},
                "stable_outside_relation": True,
            },
            "mean_word_length": {
                "transcription_sides": {"p": "within", "q": "within"},
                "stable_outside_relation": False,
            },
        }
        null_summary = {
            "models": {
                "m1": {
                    "summary": {
                        "metrics": {
                            "entropy_word": {"outside_range": True, "z_score": 5.0},
                            "mean_word_length": {"outside_range": False, "z_score": 0.1},
                        }
                    }
                },
                "m2": {
                    "summary": {
                        "metrics": {
                            "entropy_word": {"outside_range": True, "z_score": 4.0},
                            "mean_word_length": {"outside_range": False, "z_score": 0.2},
                        }
                    }
                },
            }
        }
        stability = feature_stability(control_comparison, null_summary)
        distinct = stability["metrics"]["entropy_word"]
        self.assertEqual(distinct["control_status"], "stable_above")
        self.assertEqual(distinct["null_outside_count"], 2)
        self.assertEqual(distinct["null_outside_models"], ["m1", "m2"])
        self.assertEqual(distinct["verdict"], "distinct")
        flat = stability["metrics"]["mean_word_length"]
        self.assertEqual(flat["control_status"], "within_controls")
        self.assertEqual(flat["null_outside_count"], 0)
        self.assertEqual(flat["verdict"], "not_distinct")

    def test_feature_stability_per_transcription_nulls(self):
        def entry(baseline):
            lo, hi, mean = 8.0, 9.0, 8.5
            return {
                "baseline": baseline,
                "min": lo,
                "max": hi,
                "mean": mean,
                "sd": 0.5,
                "delta": baseline - mean,
                "outside_range": baseline < lo or baseline > hi,
            }

        def model(value):
            return {"summary": {"metrics": {"entropy_word": entry(value)}}}

        null_summary = {
            "models": {"m1": model(10.5), "m2": model(10.5), "m3": model(8.5)},
            "transcriptions": {
                "p": {"models": {"m1": model(10.5), "m2": model(10.5), "m3": model(8.5)}},
                "q": {"models": {"m1": model(10.5), "m2": model(8.5), "m3": model(8.5)}},
            },
        }
        control_comparison = {
            "entropy_word": {
                "transcription_sides": {"p": "above", "q": "above"},
                "stable_outside_relation": True,
            }
        }
        stability = feature_stability(control_comparison, null_summary)
        metric = stability["metrics"]["entropy_word"]
        self.assertEqual(metric["null_outside_models"], ["m1"])
        self.assertEqual(metric["null_unstable_models"], ["m2"])
        self.assertEqual(
            metric["null_transcription_sides"]["m1"],
            {"p": "above", "q": "above"},
        )
        self.assertEqual(metric["null_outside_count"], 1)
        self.assertEqual(metric["null_model_count"], 3)
        self.assertEqual(metric["verdict"], "distinct_vs_controls_only")
