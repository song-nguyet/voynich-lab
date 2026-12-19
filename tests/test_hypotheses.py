import copy
import json
import unittest
from dataclasses import replace

from scripts.hypothesis_stats import adjacent_copy_rate
from scripts.hypotheses import (
    DEFERRED_IDS,
    H06_COPY_RATE_THRESHOLD,
    HYPOTHESIS_IDS,
    decide_status,
    render_effect_svg,
    render_hypotheses_markdown,
    render_ledger_markdown,
    run_hypothesis_suite,
)
from scripts.normalize import TokenRecord
from scripts.splits import stratified_page_split
from scripts.stats import benjamini_hochberg


def _records_from(spec, source="test"):
    records = []
    for page, section, hand, tokens in spec:
        for token_index, token in enumerate(tokens):
            records.append(
                TokenRecord(
                    source=source,
                    page=page,
                    locus=f"{page}.1",
                    line_no=1,
                    token_index=token_index,
                    raw=token,
                    normalized=token,
                    uncertain=False,
                    illegible=False,
                    section=section,
                    hand=hand,
                    alphabet="Eva-",
                )
            )
    return records


def primary_records():
    return _records_from(
        [
            ("f1r", "herbal", "1", ["daiin", "chol", "daiin", "otol", "daiin"]),
            ("f1v", "herbal", "1", ["qokaiin", "shol", "qokaiin", "chol", "daiin"]),
            ("f2r", "astronomical", "2", ["ytoail", "daiin", "ytoail", "qokal", "otol"]),
        ]
    )


def replication_records(source):
    return _records_from(
        [
            ("f1r", "herbal", "1", ["daiin", "chol", "daiin", "otol", "daiin"]),
            ("f1v", "herbal", "1", ["qokaiin", "shol", "qokaiin", "chol", "daiin"]),
            ("f2r", "astronomical", "2", ["ytoail", "daiin", "ytoail", "qokal", "otol"]),
        ],
        source=source,
    )


def control_tokens():
    return {
        "lat": ["ab", "ac", "ad", "bc", "bd", "cd", "ae", "be", "ce", "de", "af", "bf"],
        "ita": ["ab", "ac", "bc", "bd", "cd", "ce", "de", "ef", "ae", "be", "cf", "df"],
        "deu": ["ab", "ad", "bc", "be", "cd", "cf", "de", "df", "ef", "af", "bd", "ce"],
    }


def nulls_report():
    return {
        "models": {
            "grille_generate": {
                "summary": {
                    "metrics": {"entropy_glyph_conditional": {"mean": 2.0}}
                }
            },
            "self_citation": {
                "summary": {
                    "metrics": {"entropy_glyph_conditional": {"mean": 2.4}}
                }
            },
        }
    }


def run_suite(**overrides):
    primary = overrides.pop("primary_records", None) or primary_records()
    replications = overrides.pop("replication_records", None)
    if replications is None:
        replications = {
            "IT2a-n": replication_records("IT2a-n"),
            "RF1b-er": replication_records("RF1b-er"),
        }
    page_split = overrides.pop("page_split", None)
    if page_split is None:
        page_split = stratified_page_split(primary, 0.2, seed=1)
    kwargs = {
        "primary_records": primary,
        "replication_records": replications,
        "page_split": page_split,
        "control_tokens": control_tokens(),
        "nulls_report": nulls_report(),
        "n_perm": 49,
        "n_boot": 10,
        "seed": 1,
        "include_sensitivity": True,
    }
    kwargs.update(overrides)
    return run_hypothesis_suite(**kwargs)


class HypothesesTests(unittest.TestCase):
    def test_suite_has_all_eight_ids_and_deferred(self):
        result = run_suite()
        hypotheses = result["hypotheses"]
        self.assertEqual(sorted(hypotheses), [f"H0{i}" for i in range(1, 9)])
        self.assertEqual(result["schema_version"], "voynich-hypotheses/1.0")
        self.assertEqual(result["n_perm"], 49)
        self.assertEqual(result["n_boot"], 10)
        for hypothesis_id in DEFERRED_IDS:
            row = hypotheses[hypothesis_id]
            self.assertIs(row["tested"], False)
            self.assertEqual(row["status"], "inconclusive")
            self.assertIn("deferred", row["reason"])
            self.assertIn("artifact", row)
            self.assertNotIn("p_value", row)
        for hypothesis_id in HYPOTHESIS_IDS:
            row = hypotheses[hypothesis_id]
            self.assertIs(row["tested"], True)
            for key in (
                "status",
                "reason",
                "primary",
                "split_checks",
                "replications",
                "artifact",
                "sensitivity_exclude_uncertain",
            ):
                self.assertIn(key, row)
            self.assertIn("bootstrap_ci", row["primary"])
            self.assertGreater(len(row["replications"]), 0)
        self.assertEqual(
            hypotheses["H02"]["primary"]["secondary"]["observed"],
            hypotheses["H02"]["primary"]["secondary"]["observed"],
        )
        self.assertIn("secondary", hypotheses["H07"]["primary"])

    def test_bh_family_exactly_six_in_fixed_order(self):
        result = run_suite()
        expected_ids = ["H01", "H02", "H03", "H05", "H06", "H07"]
        self.assertEqual(result["bh"]["ids"], expected_ids)
        p_values = [result["hypotheses"][hid]["primary"]["p_value"] for hid in expected_ids]
        expected_q = benjamini_hochberg(p_values)
        self.assertEqual(sorted(result["bh"]["p_values"]), sorted(expected_ids))
        self.assertEqual(sorted(result["bh"]["q_values"]), sorted(expected_ids))
        for hid, q_value in zip(expected_ids, expected_q):
            self.assertAlmostEqual(result["bh"]["q_values"][hid], q_value)
            self.assertAlmostEqual(
                result["hypotheses"][hid]["primary"]["q_value"], q_value
            )
        self.assertNotIn("secondary", result["bh"])
        self.assertNotIn("H07_hand", result["bh"]["q_values"])
        hand_p = result["hypotheses"]["H07"]["primary"]["secondary"]["p_value"]
        self.assertIsInstance(hand_p, float)

    def test_deterministic_same_seed_and_strict_json(self):
        first = run_suite()
        second = run_suite()
        dumped_first = json.dumps(first, sort_keys=True, allow_nan=False)
        dumped_second = json.dumps(second, sort_keys=True, allow_nan=False)
        self.assertEqual(dumped_first, dumped_second)
        self.assertNotIn("NaN", dumped_first)
        self.assertNotIn("Infinity", dumped_first)
        reloaded = json.loads(dumped_first)
        self.assertEqual(reloaded, first)

    def test_decide_status_supported_rejected_inconclusive_unstable(self):
        supported = {
            "primary": {
                "observed": 10.0,
                "null_mean": 5.0,
                "p_value": 0.001,
                "q_value": 0.01,
                "bootstrap_ci": {"lo": 1.0, "hi": 8.0},
            },
            "split_checks": {"heldout_dev_direction_consistent": True},
            "replications": {"IT2a-n": {"unstable": False, "criterion_met": True}},
        }
        status, reason = decide_status("H01", supported)
        self.assertEqual(status, "supported")
        self.assertTrue(reason)

        split_conflict = copy.deepcopy(supported)
        split_conflict["split_checks"]["heldout_dev_direction_consistent"] = False
        self.assertEqual(decide_status("H01", split_conflict)[0], "unstable")

        replication_conflict = copy.deepcopy(supported)
        replication_conflict["replications"]["IT2a-n"]["unstable"] = True
        self.assertEqual(decide_status("H01", replication_conflict)[0], "unstable")

        h03_inconclusive = {
            "primary": {
                "observed": 0.2,
                "null_mean": 0.1,
                "p_value": 0.2,
                "q_value": 0.4,
                "effect_size": 0.5,
                "best_period": 3,
                "bootstrap_ci": {"lo": 0.1, "hi": 0.3},
            },
            "split_checks": {"heldout_dev_direction_consistent": True},
            "replications": {
                "IT2a-n": {
                    "unstable": False,
                    "criterion_met": False,
                    "p_value": 0.2,
                    "direction": "above",
                }
            },
        }
        self.assertEqual(decide_status("H03", h03_inconclusive)[0], "inconclusive")

        h06_rejected = {
            "primary": {
                "observed": 0.05,
                "p_value": 0.9,
                "q_value": 0.9,
                "effect_size": None,
                "bootstrap_ci": {"lo": 0.01, "hi": 0.12},
            },
            "split_checks": {"heldout_dev_direction_consistent": True},
            "replications": {
                "IT2a-n": {
                    "unstable": False,
                    "criterion_met": False,
                    "rejection_criterion_met": True,
                }
            },
        }
        self.assertEqual(decide_status("H06", h06_rejected)[0], "rejected")

    def test_h06_threshold_rejection_rule(self):
        copies = ["abc", "abd", "abe", "abf", "abg", "abh"]
        self.assertAlmostEqual(adjacent_copy_rate(copies), 1.0)
        self.assertGreaterEqual(adjacent_copy_rate(copies), H06_COPY_RATE_THRESHOLD)
        distant = ["abc", "xyz", "lmn"]
        self.assertEqual(adjacent_copy_rate(distant), 0.0)
        payload = {
            "primary": {
                "observed": 0.04,
                "bootstrap_ci": {"lo": 0.0, "hi": 0.12},
                "q_value": 0.7,
            },
            "split_checks": {"heldout_dev_direction_consistent": True},
            "replications": {
                "IT2a-n": {
                    "criterion_met": False,
                    "rejection_criterion_met": True,
                    "unstable": False,
                }
            },
        }
        self.assertEqual(decide_status("H06", payload)[0], "rejected")
        payload["replications"]["IT2a-n"]["rejection_criterion_met"] = False
        self.assertEqual(decide_status("H06", payload)[0], "inconclusive")
        high = {
            "primary": {
                "observed": 0.5,
                "bootstrap_ci": {"lo": 0.4, "hi": 0.6},
                "q_value": 0.01,
            },
            "split_checks": {"heldout_dev_direction_consistent": True},
            "replications": {
                "IT2a-n": {
                    "criterion_met": True,
                    "rejection_criterion_met": False,
                    "unstable": False,
                }
            },
        }
        self.assertEqual(decide_status("H06", high)[0], "supported")
        high["replications"]["IT2a-n"]["criterion_met"] = False
        self.assertEqual(decide_status("H06", high)[0], "inconclusive")

    def test_sensitivity_filters_uncertain(self):
        primary = primary_records()
        page_split = stratified_page_split(primary, 0.2, seed=1)
        heldout_pages = {
            page for page, split in page_split.items() if split == "heldout"
        }
        target = None
        for page in sorted(heldout_pages):
            page_tokens = [r for r in primary if r.page == page]
            counts = {}
            for record in page_tokens:
                counts[record.normalized] = counts.get(record.normalized, 0) + 1
            for record in page_tokens:
                if counts[record.normalized] >= 2:
                    target = record
                    break
            if target is not None:
                break
        self.assertIsNotNone(target)
        modified = [
            replace(record, uncertain=True) if record is target else record
            for record in primary
        ]
        base = run_suite(primary_records=primary)
        changed = run_suite(primary_records=modified)
        for hid in HYPOTHESIS_IDS:
            base_row = base["hypotheses"][hid]
            changed_row = changed["hypotheses"][hid]
            self.assertEqual(base_row["status"], changed_row["status"])
            self.assertEqual(base_row["primary"], changed_row["primary"])
            self.assertIn("sensitivity_exclude_uncertain", changed_row)
            self.assertEqual(
                changed_row["sensitivity_exclude_uncertain"]["note"],
                "descriptive only; uncertain=1 tokens excluded; status unchanged",
            )
        base_h01 = base["hypotheses"]["H01"]["sensitivity_exclude_uncertain"]
        changed_h01 = changed["hypotheses"]["H01"]["sensitivity_exclude_uncertain"]
        self.assertLess(changed_h01["observed"], base_h01["observed"])
        self.assertIsInstance(changed_h01["p_value"], float)
        no_sens = run_suite(include_sensitivity=False)
        for hid in HYPOTHESIS_IDS:
            self.assertNotIn("sensitivity_exclude_uncertain", no_sens["hypotheses"][hid])

    def test_ledger_contains_separation_and_deferred(self):
        result = run_suite()
        markdown = render_ledger_markdown(result)
        self.assertTrue(markdown.startswith("# Voynich hypothesis ledger"))
        self.assertIn(
            "This ledger records Voynich Lab Phase 2 results and is separate from "
            "the Neuralese CLAIMS.md ledger; entries are not cross-validated "
            "between projects.",
            markdown,
        )
        self.assertIn(
            "| ID | Status | Primary split | Primary test | p | q | Effect | "
            "95% CI | Replication | Artifact | Caveat |",
            markdown,
        )
        self.assertIn("H04", markdown)
        self.assertIn("H08", markdown)
        self.assertIn("deferred", markdown)
        self.assertIn("tested: false", markdown)
        for status in ("supported", "rejected", "inconclusive", "unstable"):
            self.assertIn(status, markdown)
        self.assertIn("Failure to reject", markdown)
        self.assertIn("no claim of decipherment", markdown.lower())
        self.assertNotIn("we deciphered", markdown.lower())
        summary = render_hypotheses_markdown(result)
        self.assertIn("H01", summary)
        self.assertIn("No claim of decipherment", summary)

    def test_effect_svg_writes_markup(self):
        result = run_suite()
        svg = render_effect_svg(result)
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn("H01", svg)
        self.assertTrue("<rect" in svg or "<polyline" in svg)
        self.assertEqual(svg, render_effect_svg(result))
        mutated = json.loads(json.dumps(result))
        for hid in HYPOTHESIS_IDS:
            mutated["hypotheses"][hid]["primary"]["effect_size"] = None
        svg_missing = render_effect_svg(mutated)
        self.assertIn("n/a", svg_missing)

    def test_replication_unmapped_counted(self):
        primary = primary_records()
        replication = replication_records("IT2a-n")
        extra = _records_from(
            [("f9r", "herbal", "1", ["daiin", "daiin", "chol"])],
            source="IT2a-n",
        )
        page_split = stratified_page_split(primary, 0.2, seed=1)
        result = run_suite(
            primary_records=primary,
            replication_records={
                "IT2a-n": replication + extra,
                "RF1b-er": replication_records("RF1b-er"),
            },
            page_split=page_split,
        )
        self.assertGreater(
            result["split"]["replications"]["IT2a-n"]["unmapped_tokens"], 0
        )
        self.assertEqual(
            result["split"]["replications"]["RF1b-er"]["unmapped_tokens"], 0
        )
        for hid in HYPOTHESIS_IDS:
            self.assertGreater(
                result["hypotheses"][hid]["replications"]["IT2a-n"]["unmapped_tokens"],
                0,
            )

    def test_within_token_shuffle_matches_reference_for_small_fixture(self):
        import numpy as np

        from scripts.hypotheses import (
            _build_length_groups,
            _conditional_entropy_null_draws,
            _shuffle_codes_once,
        )
        from scripts.stats import entropy_glyph_conditional

        tokens = ["daiin", "chol", "qokaiin", "otol", "a", "bb", "abcdef"]
        draws = _conditional_entropy_null_draws(tokens, 1, seed=7)
        glyph_map = {}
        for token in tokens:
            for char in token:
                if char not in glyph_map:
                    glyph_map[char] = len(glyph_map)
        inverse = {value: key for key, value in glyph_map.items()}
        groups, _n_glyphs, _pairs, _chars = _build_length_groups(tokens)
        reference_rng = np.random.default_rng(7)
        shuffled_groups = _shuffle_codes_once(groups, reference_rng)
        shuffled_tokens = []
        for length, matrix in zip(sorted(groups), shuffled_groups):
            for row in matrix:
                shuffled_tokens.append(
                    "".join(inverse[int(code)] for code in row)
                )
        self.assertEqual(len(shuffled_tokens), 6)
        self.assertAlmostEqual(
            float(draws[0]),
            entropy_glyph_conditional(shuffled_tokens),
            places=12,
        )


if __name__ == "__main__":
    unittest.main()
