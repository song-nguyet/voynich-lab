from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Mapping, Sequence

import numpy as np

from scripts.normalize import TokenRecord
from scripts.stats import (
    entropy_glyph_conditional,
    index_of_coincidence,
    js_divergence,
    kl_divergence,
    shannon_entropy,
    word_length_histogram,
    zipf_slope,
)

METRICS = (
    "n_types",
    "n_glyphs",
    "entropy_glyph",
    "entropy_glyph_conditional",
    "entropy_word",
    "index_of_coincidence",
    "zipf_slope",
    "mean_word_length",
)


def token_metrics(tokens: Sequence[str]) -> dict[str, float | int]:
    glyph_counts = Counter(char for token in tokens for char in token)
    word_counts = Counter(tokens)
    return {
        "n_tokens": len(tokens),
        "n_types": len(word_counts),
        "n_glyphs": len(glyph_counts),
        "entropy_glyph": shannon_entropy(glyph_counts),
        "entropy_glyph_conditional": entropy_glyph_conditional(tokens),
        "entropy_word": shannon_entropy(word_counts),
        "index_of_coincidence": index_of_coincidence("".join(tokens)),
        "zipf_slope": zipf_slope(word_counts),
        "mean_word_length": (
            sum(len(token) for token in tokens) / len(tokens) if tokens else 0.0
        ),
    }


def sample_tokens(tokens: Sequence[str], n: int, seed: int = 1) -> list[str]:
    """Deterministic subsample preserving original token order."""
    values = list(tokens)
    sample_size = max(0, int(n))
    if sample_size >= len(values):
        return values
    rng = np.random.default_rng(seed)
    indices = sorted(
        int(index) for index in rng.choice(len(values), size=sample_size, replace=False)
    )
    return [values[index] for index in indices]


def word_length_js(tokens_a: Sequence[str], tokens_b: Sequence[str]) -> float:
    return js_divergence(
        word_length_histogram(tokens_a), word_length_histogram(tokens_b)
    )


def distribution_divergences(
    tokens_a: Sequence[str], tokens_b: Sequence[str]
) -> dict[str, float]:
    glyph_a = Counter(char for token in tokens_a for char in token)
    glyph_b = Counter(char for token in tokens_b for char in token)
    length_a = word_length_histogram(tokens_a)
    length_b = word_length_histogram(tokens_b)
    return {
        "word_length_js": js_divergence(length_a, length_b),
        "word_length_kl": kl_divergence(length_a, length_b),
        "glyph_js": js_divergence(glyph_a, glyph_b),
        "glyph_kl": kl_divergence(glyph_a, glyph_b),
    }


def _distribution_summary(series: Sequence[float]) -> dict[str, object]:
    values = [float(value) for value in series]
    mean = sum(values) / len(values)
    sd = statistics.stdev(values) if len(values) >= 2 else 0.0
    return {
        "n": len(values),
        "mean": mean,
        "sd": sd,
        "min": min(values),
        "max": max(values),
    }


def summarize_null(
    values: Sequence[Mapping[str, float]],
    baseline: Mapping[str, float],
    js_values: Sequence[float] | None = None,
) -> dict[str, object]:
    metric_summaries: dict[str, dict[str, object]] = {}
    for metric in METRICS:
        if metric not in baseline:
            continue
        if not values or any(metric not in row for row in values):
            continue
        series = [float(row[metric]) for row in values]
        summary = _distribution_summary(series)
        observed = float(baseline[metric])
        mean = float(summary["mean"])
        sd = float(summary["sd"])
        delta = observed - mean
        tolerance = 1e-9 * max(1.0, abs(observed), abs(mean))
        z_score = (delta / sd) if sd > tolerance else None
        summary.update(
            {
                "baseline": observed,
                "delta": delta,
                "z_score": z_score,
                # Standardized mean difference against the empirical null.
                "cohens_d": z_score,
                "outside_range": (
                    observed < float(summary["min"]) - tolerance
                    or observed > float(summary["max"]) + tolerance
                ),
            }
        )
        metric_summaries[metric] = summary
    result: dict[str, object] = {"metrics": metric_summaries}
    if js_values is not None and js_values:
        js_summary = _distribution_summary(js_values)
        result["js_word_length"] = js_summary
    return result


def compare_with_controls(
    voynich: Mapping[str, Mapping[str, float]],
    controls: Mapping[str, Mapping[str, float]],
) -> dict[str, object]:
    metric_comparisons: dict[str, dict[str, object]] = {}
    for metric in METRICS:
        if not controls or not voynich:
            continue
        if any(metric not in row for row in controls.values()):
            continue
        if any(metric not in row for row in voynich.values()):
            continue
        control_values = {
            language: float(values[metric])
            for language, values in sorted(controls.items())
        }
        series = list(control_values.values())
        distribution = _distribution_summary(series)
        control_mean = float(distribution["mean"])
        control_sd = float(distribution["sd"])
        control_min = float(distribution["min"])
        control_max = float(distribution["max"])

        transcription_sides: dict[str, str] = {}
        transcription_values: dict[str, float] = {}
        z_scores: dict[str, float | None] = {}
        outside: dict[str, bool] = {}
        for name, values in voynich.items():
            observed = float(values[metric])
            transcription_values[name] = observed
            if observed > control_max:
                side = "above"
            elif observed < control_min:
                side = "below"
            else:
                side = "within"
            transcription_sides[name] = side
            outside[name] = side != "within"
            z_scores[name] = (
                (observed - control_mean) / control_sd
                if control_sd > 0.0
                else None
            )
        metric_comparisons[metric] = {
            "controls": control_values,
            "control_mean": control_mean,
            "control_sd": control_sd,
            "control_min": control_min,
            "control_max": control_max,
            "transcriptions": transcription_values,
            "transcription_sides": transcription_sides,
            "outside_control_range": outside,
            "z_scores": z_scores,
            # Effect size of the transcription relative to the control spread.
            "cohens_d": dict(z_scores),
            "stable_outside_relation": (
                len(set(transcription_sides.values())) == 1
                and "within" not in transcription_sides.values()
            ),
        }
    return {
        "metrics": metric_comparisons,
        "control_languages": sorted(controls),
        "transcriptions": list(voynich),
    }


def _row_entropy(counts: np.ndarray) -> np.ndarray:
    totals = counts.sum(axis=1, keepdims=True)
    safe_totals = np.where(totals > 0, totals, 1.0)
    probabilities = counts / safe_totals
    with np.errstate(divide="ignore", invalid="ignore"):
        terms = np.where(
            probabilities > 0, probabilities * np.log2(probabilities), 0.0
        )
    return -terms.sum(axis=1)


def bootstrap_records_ci(
    records: Sequence[TokenRecord],
    n_boot: int = 1000,
    seed: int = 1,
) -> dict[str, object]:
    """Page-block bootstrap 95% CIs for the descriptive token metrics."""
    entries = list(records)
    if not entries or n_boot <= 0:
        return {
            "n_boot": 0,
            "seed": seed,
            "unit": "page",
            "resampled_units": 0,
            "metrics": {},
        }

    pages = sorted({record.page for record in entries})
    page_index = {page: index for index, page in enumerate(pages)}
    vocabulary = sorted({record.normalized for record in entries})
    word_index = {word: index for index, word in enumerate(vocabulary)}
    glyphs = sorted({char for record in entries for char in record.normalized})
    glyph_index = {glyph: index for index, glyph in enumerate(glyphs)}

    n_pages = len(pages)
    n_vocab = len(vocabulary)
    n_glyph = len(glyphs)
    n_bigram = n_glyph * n_glyph

    word_matrix = np.zeros((n_pages, n_vocab), dtype=np.float64)
    glyph_matrix = np.zeros((n_pages, n_glyph), dtype=np.float64)
    bigram_matrix = np.zeros((n_pages, n_bigram), dtype=np.float64)
    tokens_per_page = np.zeros(n_pages, dtype=np.float64)
    chars_per_page = np.zeros(n_pages, dtype=np.float64)

    for record in entries:
        page_position = page_index[record.page]
        token = record.normalized
        word_matrix[page_position, word_index[token]] += 1.0
        tokens_per_page[page_position] += 1.0
        chars_per_page[page_position] += len(token)
        for char in token:
            glyph_matrix[page_position, glyph_index[char]] += 1.0
        for left, right in zip(token, token[1:]):
            bigram_matrix[
                page_position,
                glyph_index[left] * n_glyph + glyph_index[right],
            ] += 1.0

    log_ranks = np.log10(np.arange(1, n_vocab + 1, dtype=np.float64))
    rng = np.random.default_rng(seed)
    collected: dict[str, list[np.ndarray]] = {metric: [] for metric in METRICS}
    chunk_size = 100

    for start in range(0, int(n_boot), chunk_size):
        chunk = min(chunk_size, int(n_boot) - start)
        sampled = rng.integers(0, n_pages, size=(chunk, n_pages))
        weights = np.zeros((chunk, n_pages), dtype=np.float64)
        for row in range(chunk):
            weights[row] = np.bincount(sampled[row], minlength=n_pages)

        boot_words = weights @ word_matrix
        boot_glyphs = weights @ glyph_matrix
        boot_bigrams = weights @ bigram_matrix
        boot_tokens = weights @ tokens_per_page
        boot_chars = weights @ chars_per_page

        word_entropy = _row_entropy(boot_words)
        glyph_entropy = _row_entropy(boot_glyphs)

        glyph_total = boot_glyphs.sum(axis=1)
        numerator = (boot_glyphs * (boot_glyphs - 1.0)).sum(axis=1)
        denominator = glyph_total * (glyph_total - 1.0)
        coincidence = np.divide(
            numerator,
            denominator,
            out=np.zeros(chunk, dtype=np.float64),
            where=denominator > 0,
        )

        if n_glyph > 0:
            bigrams_3d = boot_bigrams.reshape(chunk, n_glyph, n_glyph)
            previous = bigrams_3d.sum(axis=2)
            pair_total = bigrams_3d.sum(axis=(1, 2))
            safe_pairs = np.where(pair_total > 0, pair_total, 1.0)
            conditional = np.divide(
                bigrams_3d,
                previous[:, :, None],
                out=np.zeros_like(bigrams_3d),
                where=previous[:, :, None] > 0,
            )
            with np.errstate(divide="ignore", invalid="ignore"):
                terms = np.where(
                    bigrams_3d > 0,
                    (bigrams_3d / safe_pairs[:, None, None])
                    * np.log2(
                        np.where(bigrams_3d > 0, conditional, 1.0)
                    ),
                    0.0,
                )
            conditional_entropy = -terms.sum(axis=(1, 2))
        else:
            conditional_entropy = np.zeros(chunk, dtype=np.float64)

        sorted_counts = np.sort(boot_words, axis=1)[:, ::-1]
        zipf_values = np.zeros(chunk, dtype=np.float64)
        for row in range(chunk):
            frequencies = sorted_counts[row][sorted_counts[row] > 0]
            count = frequencies.size
            if count < 2:
                continue
            xs = log_ranks[:count]
            ys = np.log10(frequencies)
            x_mean = float(xs.mean())
            y_mean = float(ys.mean())
            variance = float(((xs - x_mean) ** 2).sum())
            if variance > 0.0:
                covariance = float(((xs - x_mean) * (ys - y_mean)).sum())
                zipf_values[row] = covariance / variance

        mean_lengths = np.divide(
            boot_chars,
            boot_tokens,
            out=np.zeros(chunk, dtype=np.float64),
            where=boot_tokens > 0,
        )

        collected["n_types"].append((boot_words > 0).sum(axis=1).astype(np.float64))
        collected["n_glyphs"].append((boot_glyphs > 0).sum(axis=1).astype(np.float64))
        collected["entropy_glyph"].append(glyph_entropy)
        collected["entropy_glyph_conditional"].append(conditional_entropy)
        collected["entropy_word"].append(word_entropy)
        collected["index_of_coincidence"].append(coincidence)
        collected["zipf_slope"].append(zipf_values)
        collected["mean_word_length"].append(mean_lengths)

    estimate_metrics = token_metrics([record.normalized for record in entries])
    metrics: dict[str, dict[str, object]] = {}
    for metric in METRICS:
        series = np.concatenate(collected[metric])
        raw_lo, raw_hi = np.percentile(series, [2.5, 97.5])
        estimate = float(estimate_metrics[metric])
        mean = float(series.mean())
        bias = mean - estimate
        metrics[metric] = {
            "estimate": estimate,
            "mean": mean,
            "sd": float(series.std(ddof=1)) if series.size >= 2 else 0.0,
            "bias": bias,
            # Percentile interval shifted by the bootstrap bias estimate.
            # Page resampling omits a fraction of pages and biases
            # vocabulary-richness statistics downward.
            "lo": float(raw_lo) - bias,
            "hi": float(raw_hi) - bias,
            "raw_lo": float(raw_lo),
            "raw_hi": float(raw_hi),
            "n_boot": int(series.size),
        }

    return {
        "n_boot": int(n_boot),
        "seed": int(seed),
        "unit": "page",
        "resampled_units": n_pages,
        "method": "bias-shifted page-block percentile bootstrap",
        "metrics": metrics,
    }


def permutation_test_mean_difference(
    values_a: Sequence[float],
    values_b: Sequence[float],
    n_perm: int = 10000,
    seed: int = 1,
) -> dict[str, object]:
    """Two-sided label-permutation test for a difference in means."""
    a = np.asarray(list(values_a), dtype=np.float64)
    b = np.asarray(list(values_b), dtype=np.float64)
    n_a = int(a.size)
    n_b = int(b.size)
    observed = float(a.mean() - b.mean()) if n_a and n_b else 0.0

    variance_a = float(a.var(ddof=1)) if n_a > 1 else 0.0
    variance_b = float(b.var(ddof=1)) if n_b > 1 else 0.0
    if n_a + n_b > 2:
        pooled_var = (
            (n_a - 1) * variance_a + (n_b - 1) * variance_b
        ) / (n_a + n_b - 2)
    else:
        pooled_var = 0.0
    pooled_sd = math.sqrt(max(0.0, pooled_var))
    cohens_d = observed / pooled_sd if pooled_sd > 0.0 else None

    if n_a == 0 or n_b == 0 or n_perm <= 0:
        return {
            "n_a": n_a,
            "n_b": n_b,
            "mean_a": float(a.mean()) if n_a else None,
            "mean_b": float(b.mean()) if n_b else None,
            "observed_difference": observed,
            "cohens_d": cohens_d,
            "n_perm": int(max(0, n_perm)),
            "seed": int(seed),
            "p_value": 1.0,
            "alternative": "two-sided",
        }

    pooled = np.concatenate([a, b])
    expected_sum = n_a * float(pooled.mean())
    observed_deviation = abs(float(a.sum()) - expected_sum)
    total = n_a + n_b
    rng = np.random.default_rng(seed)
    # Vectorized exact-size label permutations: draw random keys and take the
    # n_a smallest to form each permuted group A.
    chunk = max(1, min(500, 2_000_000 // max(1, total)))
    extreme = 0
    remaining = int(n_perm)
    while remaining > 0:
        size = min(chunk, remaining)
        keys = rng.random((size, total))
        selected = np.argpartition(keys, n_a - 1, axis=1)[:, :n_a]
        permuted_sums = pooled[selected].sum(axis=1)
        deviations = np.abs(permuted_sums - expected_sum)
        extreme += int(
            np.count_nonzero(deviations >= observed_deviation - 1e-9)
        )
        remaining -= size
    p_value = (extreme + 1.0) / (n_perm + 1.0)

    return {
        "n_a": n_a,
        "n_b": n_b,
        "mean_a": float(a.mean()),
        "mean_b": float(b.mean()),
        "observed_difference": observed,
        "cohens_d": cohens_d,
        "n_perm": int(n_perm),
        "seed": int(seed),
        "p_value": float(p_value),
        "alternative": "two-sided",
    }


def _null_payload_summary(payload: object) -> Mapping[str, object]:
    if not isinstance(payload, Mapping):
        return {}
    summary = payload.get("summary")
    if isinstance(summary, Mapping):
        return summary
    if "metrics" in payload or "js_word_length" in payload:
        return payload
    return {}


def feature_stability(
    control_comparison: Mapping[str, Mapping[str, object]],
    null_summary: Mapping[str, object],
) -> dict[str, object]:
    """Summarize whether each metric is stably outside controls/nulls."""
    models = null_summary.get("models", {})
    if not isinstance(models, Mapping):
        models = {}
    transcription_nulls = null_summary.get("transcriptions", {})
    if not isinstance(transcription_nulls, Mapping):
        transcription_nulls = {}
    metrics_out: dict[str, dict[str, object]] = {}
    for metric in METRICS:
        control_entry = control_comparison.get(metric)
        control_status = "no_controls"
        sides: dict[str, object] = {}
        if isinstance(control_entry, Mapping) and control_entry.get(
            "transcription_sides"
        ):
            sides = dict(control_entry.get("transcription_sides", {}))
            side_values = list(sides.values())
            if control_entry.get("stable_outside_relation") and side_values:
                if all(side == "above" for side in side_values):
                    control_status = "stable_above"
                elif all(side == "below" for side in side_values):
                    control_status = "stable_below"
                else:
                    control_status = "stable_outside_other"
            elif side_values and all(side == "within" for side in side_values):
                control_status = "within_controls"
            else:
                control_status = "unstable"

        outside_models: list[str] = []
        outside_flags: dict[str, bool] = {}
        unstable_models: list[str] = []
        transcription_sides: dict[str, dict[str, str]] = {}
        z_scores: dict[str, object] = {}
        for name, payload in sorted(models.items()):
            summary = _null_payload_summary(payload)
            if not summary:
                continue
            metric_map = summary.get("metrics", {})
            if not isinstance(metric_map, Mapping):
                continue
            entry = metric_map.get(metric)
            if not isinstance(entry, Mapping):
                continue
            primary_outside = bool(entry.get("outside_range"))
            is_outside = primary_outside
            if transcription_nulls:
                sides_for_model: dict[str, str] = {}
                all_outside = True
                side_signs: set[int] = set()
                for trans_name in sorted(transcription_nulls):
                    trans_payload = transcription_nulls.get(trans_name)
                    if not isinstance(trans_payload, Mapping):
                        continue
                    trans_models = trans_payload.get("models", {})
                    if not isinstance(trans_models, Mapping):
                        continue
                    trans_model = trans_models.get(name)
                    if not isinstance(trans_model, Mapping):
                        continue
                    trans_summary = _null_payload_summary(trans_model)
                    trans_metric_map = trans_summary.get("metrics", {})
                    if not isinstance(trans_metric_map, Mapping):
                        continue
                    trans_entry = trans_metric_map.get(metric)
                    if not isinstance(trans_entry, Mapping):
                        continue
                    delta = trans_entry.get("delta")
                    sign = 1 if isinstance(delta, (int, float)) and delta > 0 else (
                        -1 if isinstance(delta, (int, float)) and delta < 0 else 0
                    )
                    if trans_entry.get("outside_range"):
                        side = "above" if sign > 0 else ("below" if sign < 0 else "outside")
                        side_signs.add(sign)
                    else:
                        side = "within"
                        all_outside = False
                    sides_for_model[str(trans_name)] = side
                if sides_for_model:
                    transcription_sides[name] = sides_for_model
                    stable_outside = all_outside and len(side_signs) == 1
                    is_outside = stable_outside
                    if primary_outside and not stable_outside:
                        unstable_models.append(name)
            outside_flags[name] = is_outside
            z_scores[name] = entry.get("z_score")
            if is_outside:
                outside_models.append(name)
        total_models = len(outside_flags)
        outside_count = len(outside_models)

        if (
            control_status.startswith("stable_")
            and total_models > 0
            and outside_count * 2 >= total_models
        ):
            verdict = "distinct"
        elif control_status.startswith("stable_") and total_models > 0:
            verdict = "distinct_vs_controls_only"
        elif control_status == "within_controls" and outside_count == 0:
            verdict = "not_distinct"
        elif control_status == "no_controls" and total_models > 0 and outside_count == 0:
            verdict = "null_consistent_only"
        elif total_models == 0 and control_status == "no_controls":
            verdict = "no_data"
        else:
            verdict = "mixed"

        metrics_out[metric] = {
            "control_status": control_status,
            "transcription_sides": sides,
            "null_outside_models": outside_models,
            "null_outside_flags": outside_flags,
            "null_unstable_models": unstable_models,
            "null_transcription_sides": transcription_sides,
            "null_z_scores": z_scores,
            "null_outside_count": outside_count,
            "null_model_count": total_models,
            "verdict": verdict,
        }
    return {
        "rule": (
            "distinct = all transcriptions outside the control range on the "
            "same side AND the baseline outside the null range for at least "
            "half of the null models; with per-transcription nulls, all "
            "transcriptions must be outside their own null range on the same "
            "side; descriptive only"
        ),
        "metrics": metrics_out,
    }


def _format_value(value: object, digits: int = 4) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value):
            return "nan"
        if math.isinf(value):
            return "inf" if value > 0 else "-inf"
        if value != 0.0 and abs(value) < 10 ** (-digits):
            return f"{value:.3e}"
        return f"{value:.{digits}f}"
    return str(value)


def _md(value: object) -> str:
    return str(value).replace("|", "\\|")


def render_comparison_markdown(comparison: Mapping[str, object]) -> str:
    lines = [
        "# Voynich Phase 1 comparison",
        "",
        "Descriptive comparison against known-language controls, null models, "
        "page-block bootstrap and permutation tests. No decipherment claim is made.",
        "",
    ]

    controls_balanced = comparison.get("controls_balanced", {})
    if not isinstance(controls_balanced, Mapping):
        controls_balanced = {}
    transcriptions_balanced = comparison.get("transcriptions_balanced", {})
    if not isinstance(transcriptions_balanced, Mapping):
        transcriptions_balanced = {}
    control_comparison = comparison.get("control_comparison", {})
    if not isinstance(control_comparison, Mapping):
        control_comparison = {}
    balanced_n = comparison.get("balanced_sample_tokens", 0)
    balanced_seed = comparison.get("balanced_sample_seed", "—")

    lines.extend(["## Known-language controls", ""])
    if not controls_balanced:
        lines.append(
            "_No known-language controls configured; only transcription "
            "baselines are shown._"
        )
        lines.append("")
    else:
        control_names = sorted(str(name) for name in controls_balanced)
        transcription_names = sorted(
            str(name) for name in transcriptions_balanced
        )
        lines.append(
            f"Balanced sample: {balanced_n} tokens per text "
            f"(seed {balanced_seed})."
        )
        lines.append("")
        header = (
            ["Metric"]
            + control_names
            + transcription_names
            + ["Control range", "Transcription sides", "Stable outside"]
        )
        lines.append("| " + " | ".join(_md(cell) for cell in header) + " |")
        lines.append("| " + " | ".join("---" for _ in header) + " |")
        for metric in METRICS:
            control_values = [
                controls_balanced[name].get(metric)
                for name in control_names
                if isinstance(controls_balanced.get(name), Mapping)
            ]
            entry = control_comparison.get(metric)
            if not isinstance(entry, Mapping):
                entry = {}
            sides = entry.get("transcription_sides", {})
            if not isinstance(sides, Mapping):
                sides = {}
            sides_text = ", ".join(
                f"{name}={sides[name]}" for name in sorted(sides)
            )
            numeric_controls = [
                float(value)
                for value in control_values
                if isinstance(value, (int, float)) and not isinstance(value, bool)
            ]
            if numeric_controls:
                control_range = (
                    f"{_format_value(min(numeric_controls))}–"
                    f"{_format_value(max(numeric_controls))}"
                )
            else:
                control_range = "—"
            stable = entry.get("stable_outside_relation")
            if stable is None and numeric_controls and transcriptions_balanced:
                side_set = set()
                for name in transcription_names:
                    row = transcriptions_balanced.get(name, {})
                    if not isinstance(row, Mapping):
                        continue
                    observed = row.get(metric)
                    if not isinstance(observed, (int, float)) or isinstance(
                        observed, bool
                    ):
                        continue
                    if observed > max(numeric_controls):
                        side_set.add("above")
                    elif observed < min(numeric_controls):
                        side_set.add("below")
                    else:
                        side_set.add("within")
                stable = len(side_set) == 1
            cells = [metric]
            for name in control_names:
                row = controls_balanced.get(name, {})
                cells.append(
                    _format_value(row.get(metric) if isinstance(row, Mapping) else None)
                )
            for name in transcription_names:
                row = transcriptions_balanced.get(name, {})
                cells.append(
                    _format_value(row.get(metric) if isinstance(row, Mapping) else None)
                )
            cells.extend([control_range, sides_text or "—", _format_value(bool(stable))])
            lines.append("| " + " | ".join(_md(cell) for cell in cells) + " |")

        lines.extend(["", "### Effect size vs controls", ""])
        lines.extend(
            [
                "| Metric | Transcription | Value | Side | Cohen's d |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for metric in METRICS:
            entry = control_comparison.get(metric)
            if not isinstance(entry, Mapping):
                continue
            values = entry.get("transcriptions", {})
            if not isinstance(values, Mapping):
                values = {}
            sides = entry.get("transcription_sides", {})
            if not isinstance(sides, Mapping):
                sides = {}
            effect_sizes = entry.get("cohens_d", entry.get("z_scores", {}))
            if not isinstance(effect_sizes, Mapping):
                effect_sizes = {}
            for name in sorted(values):
                lines.append(
                    f"| {_md(metric)} | {_md(name)} | "
                    f"{_format_value(values.get(name))} | "
                    f"{_md(sides.get(name, '—'))} | "
                    f"{_format_value(effect_sizes.get(name))} |"
                )

        distribution = comparison.get("distribution_comparison", {})
        if isinstance(distribution, Mapping):
            vs_controls = distribution.get("vs_controls", {})
            if isinstance(vs_controls, Mapping) and vs_controls:
                lines.extend(["", "### Distribution divergence vs controls", ""])
                lines.extend(
                    [
                        "| Control | Word-length JS | Word-length KL | Glyph JS | Glyph KL |",
                        "| --- | --- | --- | --- | --- |",
                    ]
                )
                for name in sorted(vs_controls):
                    entry = vs_controls[name]
                    if not isinstance(entry, Mapping):
                        continue
                    lines.append(
                        f"| {_md(name)} | {_format_value(entry.get('word_length_js'))} | "
                        f"{_format_value(entry.get('word_length_kl'))} | "
                        f"{_format_value(entry.get('glyph_js'))} | "
                        f"{_format_value(entry.get('glyph_kl'))} |"
                    )
                lines.extend(
                    [
                        "",
                        "Glyph divergence is confounded by different script "
                        "inventories and is reported descriptively only.",
                    ]
                )
        lines.append("")

    lines.extend(["## Null models", ""])
    null_summary = comparison.get("null_summary", {})
    if not isinstance(null_summary, Mapping):
        null_summary = {}
    seeds = null_summary.get("seeds", [])
    if not isinstance(seeds, (list, tuple)):
        seeds = []
    models = null_summary.get("models", {})
    if not isinstance(models, Mapping):
        models = {}
    if not models:
        lines.append("_No null models configured._")
        lines.append("")
    else:
        if seeds:
            lines.append(
                f"Seeds: {seeds[0]}–{seeds[-1]} ({len(seeds)} seeds)."
            )
            lines.append("")
        lines.extend(
            [
                "| Model | Metric | Baseline | Null mean | Null sd | z / Cohen's d | Outside range |",
                "| --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        js_rows: list[tuple[str, Mapping[str, object]]] = []
        for model_name in sorted(models):
            summary = _null_payload_summary(models.get(model_name))
            metric_map = summary.get("metrics", {})
            if not isinstance(metric_map, Mapping):
                metric_map = {}
            for metric in METRICS:
                entry = metric_map.get(metric)
                if not isinstance(entry, Mapping):
                    continue
                lines.append(
                    f"| {_md(model_name)} | {_md(metric)} | "
                    f"{_format_value(entry.get('baseline'))} | "
                    f"{_format_value(entry.get('mean'))} | "
                    f"{_format_value(entry.get('sd'))} | "
                    f"{_format_value(entry.get('z_score'))} | "
                    f"{_format_value(bool(entry.get('outside_range')))} |"
                )
            js_summary = summary.get("js_word_length")
            if isinstance(js_summary, Mapping):
                js_rows.append((str(model_name), js_summary))
        if js_rows:
            lines.extend(["", "### Word-length JS divergence from baseline", ""])
            lines.extend(
                [
                    "| Model | Mean | SD | Min | Max |",
                    "| --- | --- | --- | --- | --- |",
                ]
            )
            for model_name, js_summary in js_rows:
                lines.append(
                    f"| {_md(model_name)} | {_format_value(js_summary.get('mean'))} | "
                    f"{_format_value(js_summary.get('sd'))} | "
                    f"{_format_value(js_summary.get('min'))} | "
                    f"{_format_value(js_summary.get('max'))} |"
                )
        lines.append("")

    bootstrap = comparison.get("bootstrap_ci", {})
    if isinstance(bootstrap, Mapping) and bootstrap.get("metrics"):
        metrics_ci = bootstrap.get("metrics", {})
        lines.extend(["## Bootstrap 95% confidence intervals", ""])
        lines.append(
            f"Page-block bootstrap: {bootstrap.get('n_boot', 0)} replicates, "
            f"seed {bootstrap.get('seed', '—')}, "
            f"{bootstrap.get('resampled_units', 0)} pages. "
            f"Method: {bootstrap.get('method', 'page-block percentile bootstrap')}. "
            "Vocabulary-richness metrics are biased downward when page "
            "resampling omits rare types, so intervals are shifted by the "
            "bootstrap bias; raw percentile bounds are included."
        )
        lines.extend(
            [
                "",
                "| Metric | Estimate | 95% CI | Raw percentile | "
                "Bootstrap mean | Bias | Bootstrap sd |",
                "| --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        if isinstance(metrics_ci, Mapping):
            for metric in METRICS:
                entry = metrics_ci.get(metric)
                if not isinstance(entry, Mapping):
                    continue
                lo = entry.get("lo")
                hi = entry.get("hi")
                raw_lo = entry.get("raw_lo")
                raw_hi = entry.get("raw_hi")
                lines.append(
                    f"| {_md(metric)} | {_format_value(entry.get('estimate'))} | "
                    f"{_format_value(lo)}–{_format_value(hi)} | "
                    f"{_format_value(raw_lo)}–{_format_value(raw_hi)} | "
                    f"{_format_value(entry.get('mean'))} | "
                    f"{_format_value(entry.get('bias'))} | "
                    f"{_format_value(entry.get('sd'))} |"
                )
        lines.append("")

    permutation = comparison.get("permutation_tests", {})
    if isinstance(permutation, Mapping):
        tests = permutation.get("tests", permutation)
        if isinstance(tests, Mapping):
            rows = [
                (name, entry)
                for name, entry in sorted(tests.items())
                if isinstance(entry, Mapping) and "p_value" in entry
            ]
        else:
            rows = []
        if rows:
            lines.extend(["## Permutation tests", ""])
            lines.extend(
                [
                    "| Test | n_a | n_b | Observed diff | Cohen's d | p | q (BH) | n_perm |",
                    "| --- | --- | --- | --- | --- | --- | --- | --- |",
                ]
            )
            for name, entry in rows:
                lines.append(
                    f"| {_md(name)} | {entry.get('n_a', 0)} | "
                    f"{entry.get('n_b', 0)} | "
                    f"{_format_value(entry.get('observed_difference'))} | "
                    f"{_format_value(entry.get('cohens_d'))} | "
                    f"{_format_value(entry.get('p_value'))} | "
                    f"{_format_value(entry.get('q_value'))} | "
                    f"{entry.get('n_perm', 0)} |"
                )
            lines.append("")

    stability = comparison.get("feature_stability", {})
    if isinstance(stability, Mapping) and stability.get("metrics"):
        metrics_stability = stability.get("metrics", {})
        lines.extend(["## Feature stability summary", ""])
        lines.append(
            "Rule: distinct = all transcriptions outside the control range on "
            "the same side AND the baseline outside the null range for at "
            "least half of the null models (descriptive only)."
        )
        lines.extend(
            [
                "",
                "| Metric | Controls | Null outside | Outside models | "
                "Unstable models | Verdict |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        if isinstance(metrics_stability, Mapping):
            for metric in METRICS:
                entry = metrics_stability.get(metric)
                if not isinstance(entry, Mapping):
                    continue
                outside_models = entry.get("null_outside_models", [])
                if isinstance(outside_models, (list, tuple)):
                    outside_text = ", ".join(str(name) for name in outside_models)
                else:
                    outside_text = ""
                unstable_models = entry.get("null_unstable_models", [])
                if isinstance(unstable_models, (list, tuple)):
                    unstable_text = ", ".join(
                        str(name) for name in unstable_models
                    )
                else:
                    unstable_text = ""
                lines.append(
                    f"| {_md(metric)} | "
                    f"{_md(entry.get('control_status', '—'))} | "
                    f"{entry.get('null_outside_count', 0)}/"
                    f"{entry.get('null_model_count', 0)} | "
                    f"{_md(outside_text or '—')} | "
                    f"{_md(unstable_text or '—')} | "
                    f"{_md(entry.get('verdict', '—'))} |"
                )
        lines.append("")

    lines.extend(
        [
            "Caveats: null generators are approximations; control corpora use "
            "different scripts and licenses; transcriptions disagree on unstable "
            "loci; statistical separation is not meaning or decipherment.",
        ]
    )
    return "\n".join(lines) + "\n"
