"""Pre-registered hypothesis evaluators for Voynich Lab Phase 2.

The module is pure and offline: every input is passed in, randomness comes
from local NumPy RNGs seeded by ``seed``, and all outputs are JSON-native.
Exactly six primary hypotheses (``H01, H02, H03, H05, H06, H07``) enter one
Benjamini-Hochberg family in fixed order; ``H04`` and ``H08`` are deferred and
never acquire p-values.  Primary p-values are computed on the deterministic
20% held-out folio split; development records and replication held-out pages
are stability checks only and never enter the BH family.
"""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from scripts.compare import sample_tokens, token_metrics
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
from scripts.splits import partition_records, split_summary
from scripts.stats import benjamini_hochberg, entropy_glyph_conditional

HYPOTHESIS_IDS = ("H01", "H02", "H03", "H05", "H06", "H07")
DEFERRED_IDS = ("H04", "H08")
ALPHA = 0.05
N_PERM = 10000
N_BOOT = 1000
SEED = 1
H06_COPY_RATE_THRESHOLD = 0.30
H07_HAND_ALPHA = 0.05
ARTIFACT_PATH = "data/processed/phase2/hypotheses.json"

DEFERRED_REASONS = {
    "H04": "deferred: requires abbreviation/crib data not in frozen corpus",
    "H08": "deferred: requires image-region labels not in frozen text corpus",
}

STATUS_VALUES = ("supported", "rejected", "inconclusive", "unstable")


@dataclass(frozen=True)
class _Context:
    n_perm: int
    n_boot: int
    seed: int
    control_tokens: Mapping[str, Sequence[str]]
    control_counts: Mapping[str, Counter[str]]
    generator_means: Mapping[str, float]


# ---------------------------------------------------------------------------
# Shared helpers


def _normalized_tokens(records: Sequence[TokenRecord]) -> list[str]:
    return [record.normalized for record in records]


def _direction(value: object, reference: object) -> str:
    if value is None or reference is None:
        return "unknown"
    value_f = float(value)
    reference_f = float(reference)
    if value_f > reference_f:
        return "above"
    if value_f < reference_f:
        return "below"
    return "equal"


def _interval_side(value: object, interval: object) -> str:
    if value is None or not isinstance(interval, Mapping):
        return "unknown"
    low = interval.get("lo")
    high = interval.get("hi")
    if low is None or high is None:
        return "unknown"
    value_f = float(value)
    if value_f < float(low):
        return "below"
    if value_f > float(high):
        return "above"
    return "inside"


def _central_interval(draws: Sequence[float]) -> dict[str, float | None]:
    if not draws:
        return {"lo": None, "hi": None}
    array = np.asarray(list(draws), dtype=np.float64)
    low, high = np.percentile(array, [2.5, 97.5])
    return {"lo": float(low), "hi": float(high)}


def _ci_within(bootstrap: object, interval: object) -> bool:
    if not isinstance(bootstrap, Mapping) or not isinstance(interval, Mapping):
        return False
    low = bootstrap.get("lo")
    high = bootstrap.get("hi")
    int_low = interval.get("lo")
    int_high = interval.get("hi")
    if None in (low, high, int_low, int_high):
        return False
    return float(low) >= float(int_low) and float(high) <= float(int_high)


def _threshold_side(ci: object, threshold: float = H06_COPY_RATE_THRESHOLD) -> str:
    if not isinstance(ci, Mapping):
        return "straddles"
    low = ci.get("lo")
    high = ci.get("hi")
    if low is not None and float(low) > threshold:
        return "above"
    if high is not None and float(high) < threshold:
        return "below"
    return "straddles"


def _control_glyph_counts(
    control_tokens: Mapping[str, Sequence[str]],
) -> dict[str, Counter[str]]:
    counts: dict[str, Counter[str]] = {}
    for language in sorted(control_tokens):
        counter: Counter[str] = Counter()
        for token in control_tokens[language]:
            counter.update(token)
        counts[language] = counter
    return counts


def _generator_means(nulls_report: Mapping[str, object]) -> dict[str, float]:
    models = nulls_report.get("models", {}) if isinstance(nulls_report, Mapping) else {}
    means: dict[str, float] = {}
    for name in ("grille_generate", "self_citation"):
        try:
            value = models[name]["summary"]["metrics"]["entropy_glyph_conditional"]["mean"]  # type: ignore[index]
        except (KeyError, TypeError) as exc:
            raise ValueError(
                f"nulls report missing entropy_glyph_conditional mean for {name}"
            ) from exc
        if value is None:
            raise ValueError(
                f"nulls report missing entropy_glyph_conditional mean for {name}"
            )
        means[name] = float(value)
    return means


# ---------------------------------------------------------------------------
# H01: within-page identical token pairs


def _h01_null_draws(
    records: Sequence[TokenRecord], n_perm: int, seed: int
) -> np.ndarray:
    n_perm = int(n_perm)
    if n_perm <= 0:
        return np.empty(0, dtype=np.float64)
    count = len(records)
    if count == 0:
        return np.zeros(n_perm, dtype=np.float64)
    pages = sorted({record.page for record in records})
    page_index = {page: position for position, page in enumerate(pages)}
    words = sorted({record.normalized for record in records})
    word_index = {word: position for position, word in enumerate(words)}
    page_codes = np.fromiter(
        (page_index[record.page] for record in records),
        dtype=np.int64,
        count=count,
    )
    word_codes = np.fromiter(
        (word_index[record.normalized] for record in records),
        dtype=np.int64,
        count=count,
    )
    n_words = len(words)
    base = page_codes * n_words
    rng = np.random.default_rng(seed)
    draws = np.empty(n_perm, dtype=np.float64)
    for index in range(n_perm):
        combined = base + rng.permutation(word_codes)
        combined.sort()
        boundaries = np.flatnonzero(combined[1:] != combined[:-1]) + 1
        if boundaries.size == 0:
            length = count
            pairs = length * (length - 1) // 2
        else:
            starts = np.empty(boundaries.size + 1, dtype=np.int64)
            starts[0] = 0
            starts[1:] = boundaries
            lengths = np.diff(np.append(starts, count))
            pairs = int(np.sum(lengths * (lengths - 1) // 2))
        draws[index] = float(pairs)
    return draws


def _primary_h01(
    records: Sequence[TokenRecord], n_perm: int, n_boot: int, seed: int
) -> dict[str, object]:
    observed = page_word_pair_count(records)
    draws = _h01_null_draws(records, n_perm, seed)
    summary = permutation_summary(observed, list(draws), alternative="two-sided")
    bootstrap = bootstrap_records_statistic(
        records,
        lambda resampled: page_word_pair_count(resampled),
        n_boot=n_boot,
        seed=seed,
    )
    return {
        "metric": "page_word_pair_count",
        "alternative": "two-sided",
        "n_perm": int(n_perm),
        "observed": float(observed),
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "bootstrap_ci": bootstrap,
    }


def _h01_stability(
    records: Sequence[TokenRecord], n_perm: int, seed: int
) -> dict[str, object]:
    observed = page_word_pair_count(records)
    draws = _h01_null_draws(records, n_perm, seed)
    summary = permutation_summary(observed, list(draws), alternative="greater")
    direction = _direction(observed, summary["null_mean"])
    return {
        "observed": float(observed),
        "null_mean": float(summary["null_mean"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "direction": direction,
    }


def _evaluate_h01(
    ctx: _Context,
    heldout: Sequence[TokenRecord],
    dev: Sequence[TokenRecord],
    replications: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    primary = _primary_h01(heldout, ctx.n_perm, ctx.n_boot, ctx.seed)
    dev_result = _h01_stability(dev, ctx.n_perm, ctx.seed)
    primary_direction = _direction(primary["observed"], primary["null_mean"])
    consistent = not (
        primary_direction in ("above", "below")
        and dev_result["direction"] in ("above", "below")
        and primary_direction != dev_result["direction"]
    )
    rep_rows: dict[str, object] = {}
    for name in sorted(replications):
        data = replications[name]
        rep_records = data["heldout"]  # type: ignore[index]
        stats = _h01_stability(rep_records, ctx.n_perm, ctx.seed)
        criterion = bool(
            stats["observed"] > stats["null_mean"] and stats["p_value"] < ALPHA
        )
        rep_rows[name] = {
            "observed": stats["observed"],
            "p_value": stats["p_value"],
            "null_mean": stats["null_mean"],
            "null_sd": None,
            "direction": stats["direction"],
            "criterion_met": criterion,
            "unmapped_tokens": int(data["unmapped_tokens"]),  # type: ignore[arg-type]
            "criterion_note": "held-out observed > permutation null mean and one-sided greater p < 0.05",
        }
    return {
        "primary": primary,
        "split_checks": {
            "dev": {
                "observed": dev_result["observed"],
                "p_value": dev_result["p_value"],
                "direction": dev_result["direction"],
            },
            "heldout_dev_direction_consistent": bool(consistent),
        },
        "replications": rep_rows,
    }


# ---------------------------------------------------------------------------
# H02: multinomial glyph-profile compatibility


def _h02_control_profiles(
    control_tokens: Mapping[str, Sequence[str]], n_tokens: int, seed: int
) -> dict[str, dict[str, float]]:
    profiles: dict[str, dict[str, float]] = {}
    for language in sorted(control_tokens):
        sample = sample_tokens(control_tokens[language], n_tokens, seed=seed)
        metrics = token_metrics(sample)
        profiles[language] = {
            "index_of_coincidence": float(metrics["index_of_coincidence"]),
            "entropy_glyph": float(metrics["entropy_glyph"]),
        }
    return profiles


def _cohens_d(value: float, population: Sequence[float]) -> float | None:
    if len(population) < 2:
        return None
    sd = statistics.stdev(float(item) for item in population)
    if sd <= 0.0:
        return None
    mean = sum(float(item) for item in population) / len(population)
    return float((value - mean) / sd)


def _primary_h02(
    records: Sequence[TokenRecord],
    ctx: _Context,
    control_profiles: Mapping[str, Mapping[str, float]],
    control_counts: Mapping[str, Counter[str]],
) -> dict[str, object]:
    tokens = _normalized_tokens(records)
    metrics = token_metrics(tokens)
    observed_ic = float(metrics["index_of_coincidence"])
    observed_entropy = float(metrics["entropy_glyph"])
    total_glyphs = sum(len(token) for token in tokens)
    null = glyph_multinomial_null(
        control_counts,
        total_glyphs,
        n_resamples=ctx.n_perm,
        seed=ctx.seed,
    )
    ic_draws = list(null["index_of_coincidence"])
    entropy_draws = list(null["entropy_glyph"])
    ic_interval = _central_interval(ic_draws)
    entropy_interval = _central_interval(entropy_draws)
    if ic_draws:
        ic_summary = permutation_summary(
            observed_ic, ic_draws, alternative="two-sided"
        )
    else:
        ic_summary = {
            "p_value": 1.0,
            "null_mean": 0.0,
            "null_sd": 0.0,
            "standardized_effect": None,
        }
    if entropy_draws:
        entropy_summary = permutation_summary(
            observed_entropy, entropy_draws, alternative="two-sided"
        )
    else:
        entropy_summary = {
            "p_value": 1.0,
            "null_mean": 0.0,
            "null_sd": 0.0,
            "standardized_effect": None,
        }
    ic_bootstrap = bootstrap_records_statistic(
        records,
        lambda resampled: float(
            token_metrics(_normalized_tokens(resampled))["index_of_coincidence"]
        ),
        n_boot=ctx.n_boot,
        seed=ctx.seed,
    )
    entropy_bootstrap = bootstrap_records_statistic(
        records,
        lambda resampled: float(
            token_metrics(_normalized_tokens(resampled))["entropy_glyph"]
        ),
        n_boot=ctx.n_boot,
        seed=ctx.seed,
    )
    ic_values = {
        language: float(profile["index_of_coincidence"])
        for language, profile in sorted(control_profiles.items())
    }
    entropy_values = {
        language: float(profile["entropy_glyph"])
        for language, profile in sorted(control_profiles.items())
    }
    primary: dict[str, object] = {
        "metric": "index_of_coincidence",
        "alternative": "two-sided",
        "n_perm": int(ctx.n_perm),
        "observed": observed_ic,
        "null_mean": float(ic_summary["null_mean"]),
        "null_sd": float(ic_summary["null_sd"]),
        "p_value": float(ic_summary["p_value"]),
        "effect_size": ic_summary["standardized_effect"],
        "bootstrap_ci": ic_bootstrap,
        "control_interval": ic_interval,
        "side": _interval_side(observed_ic, ic_interval),
        "control_values": ic_values,
        "cohens_d": _cohens_d(observed_ic, list(ic_values.values())),
    }
    secondary: dict[str, object] = {
        "metric": "entropy_glyph",
        "alternative": "two-sided",
        "n_perm": int(ctx.n_perm),
        "observed": observed_entropy,
        "null_mean": float(entropy_summary["null_mean"]),
        "null_sd": float(entropy_summary["null_sd"]),
        "p_value": float(entropy_summary["p_value"]),
        "effect_size": entropy_summary["standardized_effect"],
        "bootstrap_ci": entropy_bootstrap,
        "control_interval": entropy_interval,
        "side": _interval_side(observed_entropy, entropy_interval),
        "control_values": entropy_values,
        "cohens_d": _cohens_d(observed_entropy, list(entropy_values.values())),
    }
    primary["secondary"] = secondary
    return primary


def _h02_metrics_and_interval(
    records: Sequence[TokenRecord],
    ctx: _Context,
) -> dict[str, object]:
    tokens = _normalized_tokens(records)
    metrics = token_metrics(tokens)
    observed_ic = float(metrics["index_of_coincidence"])
    observed_entropy = float(metrics["entropy_glyph"])
    total_glyphs = sum(len(token) for token in tokens)
    null = glyph_multinomial_null(
        ctx.control_counts,
        total_glyphs,
        n_resamples=ctx.n_perm,
        seed=ctx.seed,
    )
    ic_draws = list(null["index_of_coincidence"])
    entropy_draws = list(null["entropy_glyph"])
    ic_interval = _central_interval(ic_draws)
    entropy_interval = _central_interval(entropy_draws)
    ic_side = _interval_side(observed_ic, ic_interval)
    entropy_side = _interval_side(observed_entropy, entropy_interval)
    if ic_side == "inside" and entropy_side == "inside":
        combined = "inside"
    elif ic_side == entropy_side and ic_side in ("above", "below"):
        combined = ic_side
    else:
        combined = "mixed"
    if ic_draws:
        ic_summary = permutation_summary(
            observed_ic, ic_draws, alternative="two-sided"
        )
    else:
        ic_summary = {"p_value": 1.0, "null_mean": 0.0, "null_sd": 0.0}
    return {
        "observed_ic": observed_ic,
        "observed_entropy": observed_entropy,
        "ic_interval": ic_interval,
        "entropy_interval": entropy_interval,
        "ic_side": ic_side,
        "entropy_side": entropy_side,
        "combined_direction": combined,
        "p_value": float(ic_summary["p_value"]),
        "null_mean": float(ic_summary["null_mean"]),
        "null_sd": float(ic_summary["null_sd"]),
    }


def _evaluate_h02(
    ctx: _Context,
    heldout: Sequence[TokenRecord],
    dev: Sequence[TokenRecord],
    replications: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    profiles = _h02_control_profiles(
        ctx.control_tokens, len(heldout), seed=1
    )
    primary = _primary_h02(heldout, ctx, profiles, ctx.control_counts)
    primary_direction = primary["side"]
    secondary = primary["secondary"]
    assert isinstance(secondary, Mapping)
    if primary_direction == secondary.get("side"):
        primary_combined = str(primary_direction)
    elif {primary_direction, secondary.get("side")} == {"inside"}:
        primary_combined = "inside"
    else:
        primary_combined = "mixed"
    if primary_direction in ("inside", "above", "below") and secondary.get("side") not in (
        "inside", "above", "below"
    ):
        primary_combined = str(primary_direction)
    elif (
        primary_direction
        and secondary.get("side")
        and primary_direction == "inside"
        and secondary.get("side") == "inside"
    ):
        primary_combined = "inside"

    dev_stats = _h02_metrics_and_interval(dev, ctx)
    dev_direction = dev_stats["combined_direction"]
    consistent = not (
        primary_combined in ("above", "below")
        and dev_direction in ("above", "below")
        and primary_combined != dev_direction
    )
    rep_rows: dict[str, object] = {}
    for name in sorted(replications):
        data = replications[name]
        rep_stats = _h02_metrics_and_interval(data["heldout"], ctx)  # type: ignore[arg-type]
        direction = rep_stats["combined_direction"]
        inside = direction == "inside"
        outside = direction in ("above", "below")
        rejection_met = bool(outside and rep_stats["p_value"] < ALPHA)
        rep_rows[name] = {
            "observed": rep_stats["observed_ic"],
            "p_value": rep_stats["p_value"],
            "null_mean": rep_stats["null_mean"],
            "null_sd": rep_stats["null_sd"],
            "direction": direction,
            "criterion_met": bool(inside),
            "rejection_criterion_met": rejection_met,
            "ic_side": rep_stats["ic_side"],
            "entropy_side": rep_stats["entropy_side"],
            "unmapped_tokens": int(data["unmapped_tokens"]),  # type: ignore[arg-type]
            "criterion_note": "observed IC and glyph entropy both inside (support) or outside the same side (rejection) of the pooled control interval",
        }
    return {
        "primary": primary,
        "split_checks": {
            "dev": {
                "observed": dev_stats["observed_ic"],
                "p_value": dev_stats["p_value"],
                "direction": dev_direction,
            },
            "heldout_dev_direction_consistent": bool(consistent),
        },
        "replications": rep_rows,
    }


# ---------------------------------------------------------------------------
# H03: periodicity in word-initial glyphs


def _first_char_codes(records: Sequence[TokenRecord]) -> tuple[np.ndarray, int, list[str]]:
    letters = [record.normalized[0] for record in records if record.normalized]
    mapping: dict[str, int] = {}
    for letter in letters:
        if letter not in mapping:
            mapping[letter] = len(mapping)
    codes = np.fromiter(
        (mapping[letter] for letter in letters), dtype=np.int64, count=len(letters)
    )
    return codes, len(mapping), letters


def _periodicity_null_scores(
    codes: np.ndarray,
    n_glyphs: int,
    n_perm: int,
    seed: int,
    max_period: int = 20,
) -> np.ndarray:
    """Fast exact permutation null for periodicity_score.

    For a glyph code sequence of length N, mutual information with position
    modulo p is ``H(X) - H(X, R_p) + H(R_p)``.  The glyph multiset and hence
    ``H(X)`` and all marginal counts are invariant under permutation, so each
    period requires only a bincount of joint (residue, glyph) cells.
    """
    n_perm = int(n_perm)
    if n_perm <= 0:
        return np.empty(0, dtype=np.float64)
    length = int(codes.size)
    if length < 2 or max_period < 2 or n_glyphs <= 0:
        return np.zeros(n_perm, dtype=np.float64)
    upper = min(int(max_period), length)
    glyph_counts = np.bincount(codes, minlength=n_glyphs).astype(np.float64)
    entropy_x = 0.0
    for count in glyph_counts:
        if count > 0:
            probability = count / length
            entropy_x -= probability * math.log2(probability)
    log_length = math.log2(length)
    positions = np.arange(length, dtype=np.int64)
    specs: list[tuple[int, np.ndarray, float]] = []
    for period in range(2, upper + 1):
        base = (positions % period) * n_glyphs
        quotient, remainder = divmod(length, period)
        entropy_r = 0.0
        for residue in range(period):
            row_count = quotient + (1 if residue < remainder else 0)
            if row_count > 0:
                probability = row_count / length
                entropy_r -= probability * math.log2(probability)
        constant = entropy_x - log_length + entropy_r
        specs.append((period, base, constant))
    rng = np.random.default_rng(seed)
    draws = np.empty(n_perm, dtype=np.float64)
    for index in range(n_perm):
        shuffled = rng.permutation(codes)
        best_score = -math.inf
        best_period = 0
        for period, base, constant in specs:
            counts = np.bincount(base + shuffled, minlength=period * n_glyphs)
            positive = counts[counts > 0].astype(np.float64)
            score = constant + float(np.sum(positive * np.log2(positive))) / length
            score = max(0.0, score)
            if score > best_score + 1e-12:
                best_score = score
                best_period = period
        draws[index] = max(0.0, best_score) if best_period else 0.0
    return draws


def _primary_h03(
    records: Sequence[TokenRecord], n_perm: int, n_boot: int, seed: int
) -> dict[str, object]:
    codes, n_glyphs, letters = _first_char_codes(records)
    observed, best_period = periodicity_score(letters)
    draws = _periodicity_null_scores(codes, n_glyphs, n_perm, seed)
    summary = permutation_summary(observed, list(draws), alternative="greater")
    bootstrap = bootstrap_records_statistic(
        records,
        lambda resampled: float(
            periodicity_score(
                [record.normalized[0] for record in resampled if record.normalized]
            )[0]
        ),
        n_boot=n_boot,
        seed=seed,
    )
    return {
        "metric": "periodicity_score",
        "alternative": "greater",
        "n_perm": int(n_perm),
        "observed": float(observed),
        "best_period": int(best_period),
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "bootstrap_ci": bootstrap,
    }


def _h03_stability(
    records: Sequence[TokenRecord], n_perm: int, seed: int
) -> dict[str, object]:
    codes, n_glyphs, letters = _first_char_codes(records)
    observed, best_period = periodicity_score(letters)
    draws = _periodicity_null_scores(codes, n_glyphs, n_perm, seed)
    summary = permutation_summary(observed, list(draws), alternative="greater")
    return {
        "observed": float(observed),
        "best_period": int(best_period),
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "direction": _direction(observed, summary["null_mean"]),
    }


def _evaluate_h03(
    ctx: _Context,
    heldout: Sequence[TokenRecord],
    dev: Sequence[TokenRecord],
    replications: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    primary = _primary_h03(heldout, ctx.n_perm, ctx.n_boot, ctx.seed)
    dev_stats = _h03_stability(dev, ctx.n_perm, ctx.seed)
    primary_direction = _direction(primary["observed"], primary["null_mean"])
    consistent = not (
        primary_direction in ("above", "below")
        and dev_stats["direction"] in ("above", "below")
        and primary_direction != dev_stats["direction"]
    )
    if (
        consistent
        and primary["p_value"] < ALPHA
        and dev_stats["p_value"] < ALPHA
        and dev_stats["best_period"] != primary["best_period"]
    ):
        consistent = False
    rep_rows: dict[str, object] = {}
    for name in sorted(replications):
        data = replications[name]
        stats = _h03_stability(data["heldout"], ctx.n_perm, ctx.seed)  # type: ignore[arg-type]
        criterion = bool(
            stats["p_value"] < ALPHA
            and int(stats["best_period"]) == int(primary["best_period"])
        )
        rep_rows[name] = {
            "observed": stats["observed"],
            "p_value": stats["p_value"],
            "null_mean": stats["null_mean"],
            "null_sd": stats["null_sd"],
            "best_period": stats["best_period"],
            "direction": stats["direction"],
            "criterion_met": criterion,
            "unmapped_tokens": int(data["unmapped_tokens"]),  # type: ignore[arg-type]
            "criterion_note": "same best_period as primary and nominal one-sided greater p < 0.05",
        }
    return {
        "primary": primary,
        "split_checks": {
            "dev": {
                "observed": dev_stats["observed"],
                "p_value": dev_stats["p_value"],
                "direction": dev_stats["direction"],
            },
            "heldout_dev_direction_consistent": bool(consistent),
        },
        "replications": rep_rows,
    }


# ---------------------------------------------------------------------------
# H05: within-word conditional glyph entropy


def _build_length_groups(
    tokens: Sequence[str],
) -> tuple[dict[int, np.ndarray], int, int, int]:
    glyph_map: dict[str, int] = {}
    codes_per_length: dict[int, list[list[int]]] = {}
    total_pairs = 0
    for token in tokens:
        length = len(token)
        if length >= 2:
            total_pairs += length - 1
        if length == 0:
            continue
        row: list[int] = []
        for char in token:
            code = glyph_map.get(char)
            if code is None:
                code = len(glyph_map)
                glyph_map[char] = code
            row.append(code)
        if length >= 2:
            codes_per_length.setdefault(length, []).append(row)
    groups: dict[int, np.ndarray] = {}
    for length in sorted(codes_per_length):
        groups[length] = np.asarray(codes_per_length[length], dtype=np.int64)
    return groups, len(glyph_map), total_pairs, sum(
        len(token) for token in tokens
    )


def _conditional_entropy_from_pair_counts(
    counts: np.ndarray, total_pairs: int, n_glyphs: int
) -> float:
    if total_pairs <= 0 or n_glyphs <= 0:
        return 0.0
    joint = counts.reshape(n_glyphs, n_glyphs).astype(np.float64)
    row_totals = joint.sum(axis=1, keepdims=True)
    mask = joint > 0
    if not np.any(mask):
        return 0.0
    row_broadcast = np.broadcast_to(row_totals, joint.shape)
    values = joint[mask]
    previous = row_broadcast[mask]
    entropy = -np.sum((values / total_pairs) * np.log2(values / previous))
    return float(max(0.0, entropy))


def _shuffle_codes_once(
    groups: Mapping[int, np.ndarray], rng: np.random.Generator
) -> list[np.ndarray]:
    """Return one independent within-token shuffle per length group."""
    shuffled_groups: list[np.ndarray] = []
    for length in sorted(groups):
        codes = groups[length]
        keys = rng.random(codes.shape)
        order = np.argsort(keys, axis=1, kind="stable")
        shuffled_groups.append(np.take_along_axis(codes, order, axis=1))
    return shuffled_groups


def _conditional_entropy_null_draws(
    tokens: Sequence[str], n_perm: int, seed: int
) -> np.ndarray:
    n_perm = int(n_perm)
    if n_perm <= 0:
        return np.empty(0, dtype=np.float64)
    groups, n_glyphs, total_pairs, _ = _build_length_groups(tokens)
    if not groups or total_pairs <= 0 or n_glyphs <= 0:
        return np.zeros(n_perm, dtype=np.float64)
    rng = np.random.default_rng(seed)
    draws = np.empty(n_perm, dtype=np.float64)
    lengths = sorted(groups)
    for index in range(n_perm):
        shuffled_groups = _shuffle_codes_once(groups, rng)
        pair_parts: list[np.ndarray] = []
        for length, shuffled in zip(lengths, shuffled_groups):
            previous = shuffled[:, :-1].ravel()
            following = shuffled[:, 1:].ravel()
            pair_parts.append(previous * n_glyphs + following)
        pairs = np.concatenate(pair_parts) if pair_parts else np.empty(0, dtype=np.int64)
        counts = np.bincount(pairs, minlength=n_glyphs * n_glyphs)
        draws[index] = _conditional_entropy_from_pair_counts(
            counts, total_pairs, n_glyphs
        )
    return draws


def _h05_control_values(
    control_tokens: Mapping[str, Sequence[str]],
    n_tokens: int,
    seed: int = 1,
) -> dict[str, float]:
    values: dict[str, float] = {}
    for language in sorted(control_tokens):
        sample = sample_tokens(control_tokens[language], n_tokens, seed=seed)
        metrics = token_metrics(sample)
        values[language] = float(metrics["entropy_glyph_conditional"])
    return values


def _h05_control_summary(control_values: Mapping[str, float]) -> dict[str, object]:
    values = [float(value) for value in control_values.values()]
    if not values:
        return {"mean": None, "min": None, "sd": None, "values": dict(control_values)}
    mean = sum(values) / len(values)
    sd = statistics.stdev(values) if len(values) >= 2 else 0.0
    return {
        "mean": float(mean),
        "min": float(min(values)),
        "sd": float(sd),
        "values": {key: float(value) for key, value in sorted(control_values.items())},
    }


def _primary_h05(
    records: Sequence[TokenRecord],
    ctx: _Context,
    control_values: Mapping[str, float],
) -> dict[str, object]:
    tokens = _normalized_tokens(records)
    observed = float(entropy_glyph_conditional(tokens))
    draws = _conditional_entropy_null_draws(tokens, ctx.n_perm, ctx.seed)
    summary = permutation_summary(observed, list(draws), alternative="less")
    bootstrap = bootstrap_records_statistic(
        records,
        lambda resampled: float(
            entropy_glyph_conditional(_normalized_tokens(resampled))
        ),
        n_boot=ctx.n_boot,
        seed=ctx.seed,
    )
    control_summary = _h05_control_summary(control_values)
    control_mean = control_summary["mean"]
    control_min = control_summary["min"]
    control_sd = control_summary["sd"]
    cohens_d = None
    if control_mean is not None and control_sd is not None and float(control_sd) > 0:
        cohens_d = float((observed - float(control_mean)) / float(control_sd))
    nearest_generator = min(
        ctx.generator_means.values(),
        key=lambda value: abs(observed - float(value)),
    )
    return {
        "metric": "entropy_glyph_conditional",
        "alternative": "less",
        "n_perm": int(ctx.n_perm),
        "observed": float(observed),
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "bootstrap_ci": bootstrap,
        "control_values": control_summary["values"],
        "control_mean": None if control_mean is None else float(control_mean),
        "control_min": None if control_min is None else float(control_min),
        "control_sd": None if control_sd is None else float(control_sd),
        "cohens_d": cohens_d,
        "generator_means": {
            key: float(value) for key, value in sorted(ctx.generator_means.items())
        },
        "nearest_generator_mean": float(nearest_generator),
    }


def _h05_stability(
    records: Sequence[TokenRecord],
    n_perm: int,
    seed: int,
    control_mean: float | None,
) -> dict[str, object]:
    tokens = _normalized_tokens(records)
    observed = float(entropy_glyph_conditional(tokens))
    draws = _conditional_entropy_null_draws(tokens, n_perm, seed)
    summary = permutation_summary(observed, list(draws), alternative="less")
    direction = _direction(observed, control_mean)
    return {
        "observed": observed,
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "direction": direction,
    }


def _evaluate_h05(
    ctx: _Context,
    heldout: Sequence[TokenRecord],
    dev: Sequence[TokenRecord],
    replications: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    control_values = _h05_control_values(
        ctx.control_tokens, len(heldout), seed=1
    )
    primary = _primary_h05(heldout, ctx, control_values)
    control_mean = primary["control_mean"]
    dev_stats = _h05_stability(dev, ctx.n_perm, ctx.seed, control_mean)
    primary_direction = primary["control_mean"] is not None and _direction(
        primary["observed"], control_mean
    )
    consistent = not (
        primary_direction in ("above", "below")
        and dev_stats["direction"] in ("above", "below")
        and primary_direction != dev_stats["direction"]
    )
    rep_rows: dict[str, object] = {}
    for name in sorted(replications):
        data = replications[name]
        stats = _h05_stability(
            data["heldout"], ctx.n_perm, ctx.seed, control_mean  # type: ignore[arg-type]
        )
        criterion = bool(
            stats["p_value"] < ALPHA
            and control_mean is not None
            and stats["observed"] < float(control_mean)
        )
        rep_rows[name] = {
            "observed": stats["observed"],
            "p_value": stats["p_value"],
            "null_mean": stats["null_mean"],
            "null_sd": stats["null_sd"],
            "direction": stats["direction"],
            "criterion_met": criterion,
            "unmapped_tokens": int(data["unmapped_tokens"]),  # type: ignore[arg-type]
            "criterion_note": "nominal one-sided less p < 0.05 and observed entropy below control mean",
        }
    return {
        "primary": primary,
        "split_checks": {
            "dev": {
                "observed": dev_stats["observed"],
                "p_value": dev_stats["p_value"],
                "direction": dev_stats["direction"],
            },
            "heldout_dev_direction_consistent": bool(consistent),
        },
        "replications": rep_rows,
    }


# ---------------------------------------------------------------------------
# H06: adjacent near-copy token rate


def _token_type_compatibility(tokens: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    types = sorted(set(tokens))
    type_index = {token: index for index, token in enumerate(types)}
    count = len(types)
    compat = np.zeros((count, count), dtype=bool)
    glyph_map: dict[str, int] = {}
    by_length: dict[int, list[int]] = {}
    for index, token in enumerate(types):
        by_length.setdefault(len(token), []).append(index)
    for length in sorted(by_length):
        indices = by_length[length]
        if length == 0:
            compat[np.ix_(indices, indices)] = True
            continue
        codes = np.empty((len(indices), length), dtype=np.int64)
        for row, index in enumerate(indices):
            for position, char in enumerate(types[index]):
                code = glyph_map.get(char)
                if code is None:
                    code = len(glyph_map)
                    glyph_map[char] = code
                codes[row, position] = code
        equal_positions = np.zeros((len(indices), len(indices)), dtype=np.int32)
        for position in range(length):
            column = codes[:, position]
            equal_positions += (column[:, None] == column[None, :]).astype(np.int32)
        block = (length - equal_positions) <= 1
        compat[np.ix_(indices, indices)] = block
    type_ids = np.fromiter(
        (type_index[token] for token in tokens), dtype=np.int64, count=len(tokens)
    )
    return compat, type_ids


def _adjacent_copy_null_draws(
    tokens: Sequence[str], n_perm: int, seed: int
) -> np.ndarray:
    n_perm = int(n_perm)
    if n_perm <= 0:
        return np.empty(0, dtype=np.float64)
    count = len(tokens)
    if count < 2:
        return np.zeros(n_perm, dtype=np.float64)
    compat, type_ids = _token_type_compatibility(tokens)
    rng = np.random.default_rng(seed)
    draws = np.empty(n_perm, dtype=np.float64)
    denominator = float(count - 1)
    for index in range(n_perm):
        order = rng.permutation(count)
        matches = compat[type_ids[order[:-1]], type_ids[order[1:]]]
        draws[index] = float(np.count_nonzero(matches) / denominator)
    return draws


def _adjacent_copy_statistic(records: Sequence[TokenRecord]) -> float:
    return adjacent_copy_rate(_normalized_tokens(records))


def _primary_h06(
    records: Sequence[TokenRecord], n_perm: int, n_boot: int, seed: int
) -> dict[str, object]:
    tokens = _normalized_tokens(records)
    observed = adjacent_copy_rate(tokens)
    draws = _adjacent_copy_null_draws(tokens, n_perm, seed)
    summary = permutation_summary(observed, list(draws), alternative="greater")
    bootstrap = bootstrap_records_statistic(
        records,
        _adjacent_copy_statistic,
        n_boot=n_boot,
        seed=seed,
    )
    return {
        "metric": "adjacent_copy_rate",
        "alternative": "greater",
        "n_perm": int(n_perm),
        "observed": float(observed),
        "threshold": float(H06_COPY_RATE_THRESHOLD),
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "bootstrap_ci": bootstrap,
        "side": _threshold_side(bootstrap),
    }


def _h06_stability(
    records: Sequence[TokenRecord], n_perm: int, n_boot: int, seed: int
) -> dict[str, object]:
    tokens = _normalized_tokens(records)
    observed = adjacent_copy_rate(tokens)
    draws = _adjacent_copy_null_draws(tokens, n_perm, seed)
    summary = permutation_summary(observed, list(draws), alternative="greater")
    bootstrap = bootstrap_records_statistic(
        records, _adjacent_copy_statistic, n_boot=n_boot, seed=seed
    )
    return {
        "observed": float(observed),
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "bootstrap_ci": bootstrap,
        "side": _threshold_side(bootstrap),
        "direction": _threshold_side(bootstrap),
    }


def _evaluate_h06(
    ctx: _Context,
    heldout: Sequence[TokenRecord],
    dev: Sequence[TokenRecord],
    replications: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    primary = _primary_h06(heldout, ctx.n_perm, ctx.n_boot, ctx.seed)
    dev_stats = _h06_stability(dev, ctx.n_perm, ctx.n_boot, ctx.seed)
    primary_side = primary["side"]
    consistent = not (
        primary_side == "above"
        and dev_stats["side"] == "below"
        or primary_side == "below"
        and dev_stats["side"] == "above"
    )
    rep_rows: dict[str, object] = {}
    for name in sorted(replications):
        data = replications[name]
        stats = _h06_stability(
            data["heldout"], ctx.n_perm, ctx.n_boot, ctx.seed  # type: ignore[arg-type]
        )
        ci = stats["bootstrap_ci"]
        assert isinstance(ci, Mapping)
        support_met = bool(
            stats["observed"] >= H06_COPY_RATE_THRESHOLD
            and ci.get("lo") is not None
            and float(ci["lo"]) > H06_COPY_RATE_THRESHOLD
        )
        rejection_met = bool(
            ci.get("hi") is not None
            and float(ci["hi"]) < H06_COPY_RATE_THRESHOLD
        )
        rep_rows[name] = {
            "observed": stats["observed"],
            "p_value": stats["p_value"],
            "null_mean": stats["null_mean"],
            "null_sd": stats["null_sd"],
            "direction": stats["side"],
            "side": stats["side"],
            "bootstrap_ci": stats["bootstrap_ci"],
            "criterion_met": support_met,
            "rejection_criterion_met": rejection_met,
            "unmapped_tokens": int(data["unmapped_tokens"]),  # type: ignore[arg-type]
            "criterion_note": "support when rate >= 0.30 and bootstrap CI lower bound > 0.30; rejection when bootstrap CI upper bound < 0.30",
        }
    return {
        "primary": primary,
        "split_checks": {
            "dev": {
                "observed": dev_stats["observed"],
                "p_value": dev_stats["p_value"],
                "direction": dev_stats["direction"],
            },
            "heldout_dev_direction_consistent": bool(consistent),
        },
        "replications": rep_rows,
    }


# ---------------------------------------------------------------------------
# H07: section / hand word-distribution separation


def _page_word_matrix(
    records: Sequence[TokenRecord],
) -> tuple[np.ndarray, list[str], dict[str, list[str]]]:
    pages = sorted({record.page for record in records})
    vocabulary = sorted({record.normalized for record in records})
    page_index = {page: index for index, page in enumerate(pages)}
    word_index = {word: index for index, word in enumerate(vocabulary)}
    matrix = np.zeros((len(pages), len(vocabulary)), dtype=np.float64)
    for record in records:
        matrix[page_index[record.page], word_index[record.normalized]] += 1.0
    labels: dict[str, list[str]] = {}
    for field in ("section", "hand"):
        by_page: dict[str, Counter[str]] = {}
        for record in records:
            value = getattr(record, field) or "unknown"
            by_page.setdefault(record.page, Counter())[value] += 1
        field_labels: list[str] = []
        for page in pages:
            counter = by_page.get(page, Counter())
            if counter:
                field_labels.append(
                    min(counter.items(), key=lambda item: (-item[1], item[0]))[0]
                )
            else:
                field_labels.append("unknown")
        labels[field] = field_labels
    return matrix, pages, labels


def _page_word_separation_from_matrix(
    matrix: np.ndarray, labels: Sequence[str], global_counts: np.ndarray, global_total: float
) -> float:
    if matrix.size == 0 or global_total <= 0.0:
        return 0.0
    global_distribution = global_counts / global_total
    separation = 0.0
    label_array = np.asarray(labels, dtype=object)
    for label in sorted(set(labels)):
        indices = np.flatnonzero(label_array == label)
        if indices.size == 0:
            continue
        counts = matrix[indices].sum(axis=0)
        total = float(counts.sum())
        if total <= 0.0:
            continue
        distribution = counts / total
        mean = (distribution + global_distribution) / 2.0
        positive_p = distribution > 0
        positive_q = global_distribution > 0
        divergence = 0.0
        if np.any(positive_p):
            divergence += 0.5 * float(
                np.sum(
                    distribution[positive_p]
                    * np.log2(distribution[positive_p] / mean[positive_p])
                )
            )
        if np.any(positive_q):
            divergence += 0.5 * float(
                np.sum(
                    global_distribution[positive_q]
                    * np.log2(global_distribution[positive_q] / mean[positive_q])
                )
            )
        separation += (total / global_total) * divergence
    return float(separation)


def _h07_null_draws(
    matrix: np.ndarray,
    label_sets: Sequence[Sequence[str]],
    n_perm: int,
    seed: int,
) -> list[np.ndarray]:
    n_perm = int(n_perm)
    n_pages = matrix.shape[0]
    arrays = [np.empty(max(0, n_perm), dtype=np.float64) for _ in label_sets]
    if n_perm <= 0:
        return arrays
    if n_pages < 2 or matrix.size == 0:
        for array in arrays:
            array.fill(0.0)
        return arrays
    global_counts = matrix.sum(axis=0)
    global_total = float(global_counts.sum())
    if global_total <= 0.0:
        for array in arrays:
            array.fill(0.0)
        return arrays
    rng = np.random.default_rng(seed)
    label_arrays = [np.asarray(labels, dtype=object) for labels in label_sets]
    for index in range(n_perm):
        order = rng.permutation(n_pages)
        for array, label_array in zip(arrays, label_arrays):
            shuffled = label_array[order]
            array[index] = _page_word_separation_from_matrix(
                matrix, shuffled, global_counts, global_total
            )
    return arrays


def _primary_h07(
    records: Sequence[TokenRecord], n_perm: int, n_boot: int, seed: int
) -> dict[str, object]:
    matrix, _pages, labels = _page_word_matrix(records)
    observed_section = section_word_separation(records, "section")
    observed_hand = section_word_separation(records, "hand")
    if matrix.size and len({label for label in labels["section"]}) > 0:
        draws_section, draws_hand = _h07_null_draws(
            matrix,
            [labels["section"], labels["hand"]],
            n_perm,
            seed,
        )
    else:
        draws_section = np.zeros(max(0, int(n_perm)), dtype=np.float64)
        draws_hand = np.zeros(max(0, int(n_perm)), dtype=np.float64)
    summary = permutation_summary(
        observed_section, list(draws_section), alternative="greater"
    )
    hand_summary = permutation_summary(
        observed_hand, list(draws_hand), alternative="greater"
    )
    bootstrap = bootstrap_records_statistic(
        records,
        lambda resampled: section_word_separation(resampled, "section"),
        n_boot=n_boot,
        seed=seed,
    )
    hand_bootstrap = bootstrap_records_statistic(
        records,
        lambda resampled: section_word_separation(resampled, "hand"),
        n_boot=n_boot,
        seed=seed,
    )
    secondary = {
        "metric": "hand_word_separation",
        "alternative": "greater",
        "n_perm": int(n_perm),
        "observed": float(observed_hand),
        "null_mean": float(hand_summary["null_mean"]),
        "null_sd": float(hand_summary["null_sd"]),
        "p_value": float(hand_summary["p_value"]),
        "effect_size": hand_summary["standardized_effect"],
        "bootstrap_ci": hand_bootstrap,
    }
    return {
        "metric": "section_word_separation",
        "alternative": "greater",
        "n_perm": int(n_perm),
        "observed": float(observed_section),
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "bootstrap_ci": bootstrap,
        "secondary": secondary,
    }


def _h07_stability(
    records: Sequence[TokenRecord], n_perm: int, seed: int
) -> dict[str, object]:
    observed = section_word_separation(records, "section")
    matrix, _pages, labels = _page_word_matrix(records)
    if matrix.size:
        draws = _h07_null_draws(
            matrix, [labels["section"]], n_perm, seed
        )[0]
    else:
        draws = np.zeros(max(0, int(n_perm)), dtype=np.float64)
    summary = permutation_summary(observed, list(draws), alternative="greater")
    return {
        "observed": float(observed),
        "null_mean": float(summary["null_mean"]),
        "null_sd": float(summary["null_sd"]),
        "p_value": float(summary["p_value"]),
        "effect_size": summary["standardized_effect"],
        "direction": _direction(observed, summary["null_mean"]),
    }


def _evaluate_h07(
    ctx: _Context,
    heldout: Sequence[TokenRecord],
    dev: Sequence[TokenRecord],
    replications: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    primary = _primary_h07(heldout, ctx.n_perm, ctx.n_boot, ctx.seed)
    dev_stats = _h07_stability(dev, ctx.n_perm, ctx.seed)
    primary_direction = _direction(primary["observed"], primary["null_mean"])
    consistent = not (
        primary_direction in ("above", "below")
        and dev_stats["direction"] in ("above", "below")
        and primary_direction != dev_stats["direction"]
    )
    rep_rows: dict[str, object] = {}
    for name in sorted(replications):
        data = replications[name]
        stats = _h07_stability(data["heldout"], ctx.n_perm, ctx.seed)  # type: ignore[arg-type]
        criterion = bool(
            stats["p_value"] < ALPHA and stats["observed"] > stats["null_mean"]
        )
        rep_rows[name] = {
            "observed": stats["observed"],
            "p_value": stats["p_value"],
            "null_mean": stats["null_mean"],
            "null_sd": stats["null_sd"],
            "direction": stats["direction"],
            "criterion_met": criterion,
            "unmapped_tokens": int(data["unmapped_tokens"]),  # type: ignore[arg-type]
            "criterion_note": "section separation one-sided nominal p < 0.05 with positive observed-minus-null sign",
        }
    return {
        "primary": primary,
        "split_checks": {
            "dev": {
                "observed": dev_stats["observed"],
                "p_value": dev_stats["p_value"],
                "direction": dev_stats["direction"],
            },
            "heldout_dev_direction_consistent": bool(consistent),
        },
        "replications": rep_rows,
    }


# ---------------------------------------------------------------------------
# Decision rules


def decide_status(
    hypothesis_id: str, payload: Mapping[str, object]
) -> tuple[str, str]:
    """Map a hypothesis result payload to ``(status, reason)``."""
    if hypothesis_id not in HYPOTHESIS_IDS:
        raise ValueError(f"unknown primary hypothesis: {hypothesis_id!r}")
    primary = payload.get("primary")
    if not isinstance(primary, Mapping):
        primary = {}
    split_checks = payload.get("split_checks")
    if not isinstance(split_checks, Mapping):
        split_checks = {}
    replications = payload.get("replications")
    if not isinstance(replications, Mapping):
        replications = {}
    rep_items = list(replications.items())
    reps = [rep for _name, rep in rep_items if isinstance(rep, Mapping)]

    if split_checks.get("heldout_dev_direction_consistent") is False:
        return (
            "unstable",
            "unstable: development and held-out split directions conflict",
        )
    for name, rep in rep_items:
        if isinstance(rep, Mapping) and rep.get("unstable") is True:
            return ("unstable", f"unstable: replication {name} conflicts with primary")

    observed = primary.get("observed")
    null_mean = primary.get("null_mean")
    q_value = primary.get("q_value", 1.0)
    if q_value is None:
        q_value = 1.0
    q_f = float(q_value)
    bootstrap = primary.get("bootstrap_ci")
    if not isinstance(bootstrap, Mapping):
        bootstrap = {}
    ci_low = bootstrap.get("lo")
    ci_high = bootstrap.get("hi")

    if hypothesis_id == "H01":
        primary_direction = _direction(observed, null_mean)
        for name, rep in rep_items:
            if not isinstance(rep, Mapping):
                continue
            rep_direction = rep.get("direction")
            if (
                primary_direction in ("above", "below")
                and rep_direction in ("above", "below")
                and rep_direction != primary_direction
            ):
                return (
                    "unstable",
                    f"unstable: replication {name} direction {rep_direction} conflicts with primary {primary_direction}",
                )
        any_replication = any(rep.get("criterion_met") is True for rep in reps)
        if (
            observed is not None
            and null_mean is not None
            and float(observed) > float(null_mean)
            and q_f < ALPHA
            and ci_low is not None
            and float(ci_low) > 0.0
            and (not reps or any_replication)
        ):
            return (
                "supported",
                "supported: within-page token pair excess is positive, BH q < 0.05, bootstrap CI excludes zero, and a replication meets its criterion",
            )
        if (
            observed is not None
            and null_mean is not None
            and float(observed) < float(null_mean)
            and q_f < ALPHA
            and ci_high is not None
            and float(ci_high) < 0.0
        ):
            return (
                "rejected",
                "rejected: within-page token pair excess is negative, BH q < 0.05, and bootstrap CI excludes zero",
            )
        return (
            "inconclusive",
            "inconclusive: primary and replication pre-registered criteria were not jointly met",
        )

    if hypothesis_id == "H02":
        secondary = primary.get("secondary")
        if not isinstance(secondary, Mapping):
            secondary = {}
        ic_side = primary.get("side") or _interval_side(
            observed, primary.get("control_interval")
        )
        entropy_side = secondary.get("side") or _interval_side(
            secondary.get("observed"), secondary.get("control_interval")
        )
        for name, rep in rep_items:
            if not isinstance(rep, Mapping):
                continue
            rep_direction = rep.get("direction")
            if (
                ic_side in ("above", "below")
                and rep_direction in ("above", "below")
                and rep_direction != ic_side
            ):
                return (
                    "unstable",
                    f"unstable: replication {name} falls on the opposite side of the control interval from primary",
                )
        both_inside = (
            ic_side == "inside"
            and entropy_side == "inside"
            and _ci_within(bootstrap, primary.get("control_interval"))
            and _ci_within(secondary.get("bootstrap_ci"), secondary.get("control_interval"))
        )
        rep_inside = any(rep.get("criterion_met") is True for rep in reps)
        if both_inside and (not reps or rep_inside):
            return (
                "supported",
                "supported: observed IC and glyph entropy and their bootstrap CIs lie inside the central 95% pooled control intervals, with replication agreement",
            )
        both_outside_same_side = (
            ic_side == entropy_side and ic_side in ("above", "below")
        )
        rep_outside = any(
            rep.get("rejection_criterion_met") is True
            or (
                rep.get("direction") == ic_side
                and rep.get("p_value") is not None
                and float(rep.get("p_value")) < ALPHA
            )
            for rep in reps
        )
        if q_f < ALPHA and both_outside_same_side and rep_outside:
            return (
                "rejected",
                "rejected: IC and glyph entropy are outside the same side of the control interval, BH q < 0.05, and a replication is outside on the same side",
            )
        return (
            "inconclusive",
            "inconclusive: compatibility or rejection criteria are not jointly met across both metrics and replication",
        )

    if hypothesis_id == "H03":
        primary_direction = _direction(observed, null_mean)
        for name, rep in rep_items:
            if not isinstance(rep, Mapping):
                continue
            rep_direction = rep.get("direction")
            rep_p = rep.get("p_value")
            if (
                primary_direction in ("above", "below")
                and rep_direction in ("above", "below")
                and rep_direction != primary_direction
                and rep_p is not None
                and float(rep_p) < ALPHA
                and q_f < ALPHA
            ):
                return (
                    "unstable",
                    f"unstable: replication {name} direction conflicts with primary",
                )
            rep_period = rep.get("best_period")
            primary_period = primary.get("best_period")
            if (
                rep_period is not None
                and primary_period is not None
                and float(rep_period) != float(primary_period)
                and rep_p is not None
                and float(rep_p) < ALPHA
                and q_f < ALPHA
            ):
                return (
                    "unstable",
                    f"unstable: replication {name} significant peak period {rep_period} differs from primary period {primary_period}",
                )
        if q_f < ALPHA and any(
            rep.get("criterion_met") is True for rep in reps
        ):
            return (
                "supported",
                "supported: periodicity score significant at BH q < 0.05 and a replication recovers the same best period with nominal p < 0.05",
            )
        return (
            "inconclusive",
            "inconclusive: periodicity hypothesis is never rejected by pre-registration and support criteria were not met",
        )

    if hypothesis_id == "H05":
        control_mean = primary.get("control_mean")
        reference = control_mean if control_mean is not None else null_mean
        primary_direction = _direction(observed, reference)
        for name, rep in rep_items:
            if not isinstance(rep, Mapping):
                continue
            rep_direction = rep.get("direction")
            if (
                primary_direction in ("above", "below")
                and rep_direction in ("above", "below")
                and rep_direction != primary_direction
            ):
                return (
                    "unstable",
                    f"unstable: replication {name} direction conflicts with primary",
                )
        control_min = primary.get("control_min")
        cohens_d = primary.get("cohens_d")
        nearest_generator = primary.get("nearest_generator_mean")
        closer_to_generator = (
            nearest_generator is not None
            and control_mean is not None
            and abs(float(observed) - float(nearest_generator))
            < abs(float(observed) - float(control_mean))
        )
        any_replication = any(rep.get("criterion_met") is True for rep in reps)
        if (
            q_f < ALPHA
            and observed is not None
            and control_min is not None
            and float(observed) < float(control_min)
            and cohens_d is not None
            and float(cohens_d) <= -1.0
            and closer_to_generator
            and (not reps or any_replication)
        ):
            return (
                "supported",
                "supported: conditional glyph entropy is below all balanced controls, Cohen's d <= -1.0, nearer a generator mean than the control mean, BH q < 0.05, and a replication meets its criterion",
            )
        return (
            "inconclusive",
            "inconclusive: no rejection is defined without opposite-side significance and support criteria were not met",
        )

    if hypothesis_id == "H06":
        primary_side = primary.get("side") or _threshold_side(bootstrap)
        for name, rep in rep_items:
            if not isinstance(rep, Mapping):
                continue
            rep_side = rep.get("side") or _threshold_side(rep.get("bootstrap_ci"))
            if (
                primary_side == "above"
                and rep_side == "below"
                or primary_side == "below"
                and rep_side == "above"
            ):
                return (
                    "unstable",
                    f"unstable: replication {name} lies on the opposite side of the 0.30 copy-rate threshold from primary",
                )
        support_criteria = (
            observed is not None
            and float(observed) >= H06_COPY_RATE_THRESHOLD
            and ci_low is not None
            and float(ci_low) > H06_COPY_RATE_THRESHOLD
            and q_f < ALPHA
        )
        support_replication = any(rep.get("criterion_met") is True for rep in reps)
        if support_criteria and (not reps or support_replication):
            return (
                "supported",
                "supported: copy rate >= 0.30, bootstrap lower bound > 0.30, BH q < 0.05, and replication criterion met",
            )
        rejection_replication = any(
            rep.get("rejection_criterion_met") is True
            or (
                rep.get("side") == "below"
                and rep.get("criterion_met") is not True
            )
            for rep in reps
        )
        if ci_high is not None and float(ci_high) < H06_COPY_RATE_THRESHOLD and rejection_replication:
            return (
                "rejected",
                "rejected: bootstrap upper bound < 0.30 on primary and a replication",
            )
        return (
            "inconclusive",
            "inconclusive: equivalence-threshold agreement criteria were not met",
        )

    if hypothesis_id == "H07":
        primary_direction = _direction(observed, null_mean)
        for name, rep in rep_items:
            if not isinstance(rep, Mapping):
                continue
            rep_direction = rep.get("direction")
            if (
                primary_direction in ("above", "below")
                and rep_direction in ("above", "below")
                and rep_direction != primary_direction
            ):
                return (
                    "unstable",
                    f"unstable: replication {name} direction conflicts with primary",
                )
        secondary = primary.get("secondary")
        if not isinstance(secondary, Mapping):
            secondary = {}
        hand_observed = secondary.get("observed")
        hand_null = secondary.get("null_mean")
        hand_p = secondary.get("p_value")
        hand_effect = secondary.get("effect_size")
        hand_positive = (
            hand_observed is not None
            and hand_null is not None
            and float(hand_observed) > float(hand_null)
        ) or (hand_effect is not None and float(hand_effect) > 0.0)
        any_replication = any(rep.get("criterion_met") is True for rep in reps)
        if (
            q_f < ALPHA
            and observed is not None
            and null_mean is not None
            and float(observed) > float(null_mean)
            and hand_p is not None
            and float(hand_p) < H07_HAND_ALPHA
            and hand_positive
            and any_replication
        ):
            return (
                "supported",
                "supported: section separation BH q < 0.05, secondary hand separation p < 0.05 with positive sign, and section replication nominal p < 0.05",
            )
        if (
            observed is not None
            and null_mean is not None
            and float(observed) <= float(null_mean)
            and reps
            and all(
                rep.get("observed") is not None
                and rep.get("null_mean") is not None
                and float(rep["observed"]) <= float(rep["null_mean"])
                for rep in reps
            )
        ):
            return (
                "rejected",
                "rejected: section separation is at or below the permutation mean on primary and every replication",
            )
        return (
            "inconclusive",
            "inconclusive: section/hand separation criteria and replication agreement were not jointly met",
        )

    raise ValueError(f"unknown primary hypothesis: {hypothesis_id!r}")


# ---------------------------------------------------------------------------
# Sensitivity analysis (descriptive only)


def _sensitivity_row(
    hypothesis_id: str,
    records: Sequence[TokenRecord],
    ctx: _Context,
    primary_payload: Mapping[str, object],
    control_mean: float | None,
) -> dict[str, object]:
    if not records:
        return {
            "observed": None,
            "p_value": None,
            "direction_consistent": False,
            "note": "no tokens after uncertain filter",
        }
    primary_observed = primary_payload.get("observed")
    primary_null = primary_payload.get("null_mean")
    primary_direction = _direction(primary_observed, primary_null)
    if hypothesis_id == "H01":
        observed = page_word_pair_count(records)
        draws = _h01_null_draws(records, ctx.n_perm, ctx.seed)
        summary = permutation_summary(observed, list(draws), alternative="two-sided")
    elif hypothesis_id == "H02":
        stats = _h02_metrics_and_interval(records, ctx)
        observed = float(stats["observed_ic"])
        summary = {
            "p_value": stats["p_value"],
            "null_mean": stats["null_mean"],
        }
    elif hypothesis_id == "H03":
        codes, n_glyphs, letters = _first_char_codes(records)
        observed, _period = periodicity_score(letters)
        draws = _periodicity_null_scores(codes, n_glyphs, ctx.n_perm, ctx.seed)
        summary = permutation_summary(observed, list(draws), alternative="greater")
    elif hypothesis_id == "H05":
        observed = float(entropy_glyph_conditional(_normalized_tokens(records)))
        draws = _conditional_entropy_null_draws(
            _normalized_tokens(records), ctx.n_perm, ctx.seed
        )
        summary = permutation_summary(observed, list(draws), alternative="less")
    elif hypothesis_id == "H06":
        observed = adjacent_copy_rate(_normalized_tokens(records))
        draws = _adjacent_copy_null_draws(
            _normalized_tokens(records), ctx.n_perm, ctx.seed
        )
        summary = permutation_summary(observed, list(draws), alternative="greater")
    elif hypothesis_id == "H07":
        observed = section_word_separation(records, "section")
        matrix, _pages, labels = _page_word_matrix(records)
        draws = (
            _h07_null_draws(matrix, [labels["section"]], ctx.n_perm, ctx.seed)[0]
            if matrix.size
            else np.zeros(max(0, ctx.n_perm), dtype=np.float64)
        )
        summary = permutation_summary(observed, list(draws), alternative="greater")
    else:
        raise ValueError(f"unknown primary hypothesis: {hypothesis_id!r}")
    sensitivity_direction = _direction(observed, summary["null_mean"])
    consistent = (
        primary_direction == sensitivity_direction
        or primary_direction == "equal"
        or sensitivity_direction == "equal"
    )
    if hypothesis_id == "H05" and control_mean is not None:
        consistent = _direction(observed, control_mean) == _direction(
            primary_observed, control_mean
        )
    return {
        "observed": float(observed),
        "p_value": float(summary["p_value"]),
        "direction_consistent": bool(consistent),
        "note": "descriptive only; uncertain=1 tokens excluded; status unchanged",
    }


# ---------------------------------------------------------------------------
# Rendering


def _format_number(value: object, digits: int = 4) -> str:
    if value is None:
        return "n/a"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number == 0.0:
        return "0"
    if abs(number) < 10 ** (-digits) or abs(number) >= 1e6:
        return f"{number:.3e}"
    return f"{number:.{digits}f}"


def _escape_table(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _replication_summary(row: Mapping[str, object]) -> str:
    replications = row.get("replications")
    if not isinstance(replications, Mapping) or not replications:
        return "n/a"
    parts: list[str] = []
    for name in sorted(replications):
        rep = replications[name]
        if not isinstance(rep, Mapping):
            continue
        parts.append(
            f"{name}: obs={_format_number(rep.get('observed'), 4)}, "
            f"p={_format_number(rep.get('p_value'), 4)}, "
            f"dir={rep.get('direction', 'n/a')}, "
            f"criterion={rep.get('criterion_met', False)}, "
            f"unmapped={rep.get('unmapped_tokens', 0)}"
        )
    return "; ".join(parts) if parts else "n/a"


def _test_label(hypothesis_id: str) -> str:
    labels = {
        "H01": "page word-pair count (two-sided permutation)",
        "H02": "index_of_coincidence vs pooled control null (two-sided)",
        "H03": "word-initial periodicity score (one-sided greater)",
        "H05": "conditional glyph entropy (one-sided less)",
        "H06": "adjacent near-copy rate (one-sided greater; equivalence threshold 0.30)",
        "H07": "section word separation (one-sided greater; hand secondary)",
    }
    return labels.get(hypothesis_id, hypothesis_id)


def render_ledger_markdown(result: Mapping[str, object]) -> str:
    hypotheses = result.get("hypotheses", {})
    if not isinstance(hypotheses, Mapping):
        hypotheses = {}
    lines: list[str] = [
        "# Voynich hypothesis ledger",
        "",
        "This ledger records Voynich Lab Phase 2 results and is separate from the Neuralese CLAIMS.md ledger; entries are not cross-validated between projects.",
        "",
        "Pre-registration: `HYPOTHESES.md` was committed before the Phase 2 real-data run. "
        "Exactly six primary p-values enter the Benjamini-Hochberg family in fixed order "
        "(`H01, H02, H03, H05, H06, H07`); H04 and H08 are deferred and excluded from BH.",
        "",
        "| ID | Status | Primary split | Primary test | p | q | Effect | 95% CI | Replication | Artifact | Caveat |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    counts = {status: 0 for status in STATUS_VALUES}
    for hypothesis_id in sorted(hypotheses):
        row = hypotheses[hypothesis_id]
        if not isinstance(row, Mapping):
            continue
        status = str(row.get("status", "inconclusive"))
        if status in counts:
            counts[status] += 1
        artifact = _escape_table(row.get("artifact", ARTIFACT_PATH))
        if not row.get("tested", False):
            reason = str(row.get("reason", "deferred"))
            lines.append(
                "| "
                + " | ".join(
                    [
                        _escape_table(hypothesis_id),
                        _escape_table(status),
                        "deferred (tested: false)",
                        "deferred",
                        "n/a",
                        "n/a",
                        "n/a",
                        "n/a",
                        "n/a",
                        artifact,
                        _escape_table(reason),
                    ]
                )
                + " |"
            )
            continue
        primary = row.get("primary", {})
        if not isinstance(primary, Mapping):
            primary = {}
        bootstrap = primary.get("bootstrap_ci")
        ci_text = "n/a"
        if isinstance(bootstrap, Mapping):
            ci_text = (
                f"[{_format_number(bootstrap.get('lo'), 4)}, "
                f"{_format_number(bootstrap.get('hi'), 4)}]"
            )
        caveat = (
            "pre-registered rule outcome; no claim of decipherment; "
            "see final report limitations and controls caveat"
        )
        lines.append(
            "| "
            + " | ".join(
                [
                    _escape_table(hypothesis_id),
                    _escape_table(status),
                    "held-out 20% folio split",
                    _escape_table(_test_label(hypothesis_id)),
                    _format_number(primary.get("p_value"), 4),
                    _format_number(primary.get("q_value"), 4),
                    _format_number(primary.get("effect_size"), 4),
                    ci_text,
                    _escape_table(_replication_summary(row)),
                    artifact,
                    _escape_table(caveat),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## Status summary",
            "",
            f"- supported: {counts['supported']}",
            f"- rejected: {counts['rejected']}",
            f"- inconclusive: {counts['inconclusive']}",
            f"- unstable: {counts['unstable']}",
            f"- total: {sum(counts.values())} (tested: {sum(1 for row in hypotheses.values() if isinstance(row, Mapping) and row.get('tested'))}, deferred: {sum(1 for row in hypotheses.values() if isinstance(row, Mapping) and not row.get('tested'))})",
            "",
            "## Research-integrity caveats",
            "",
            "- Failure to reject a hypothesis is not proof of its negation; non-significant outcomes are reported as inconclusive, not accepted as evidence for the opposite claim.",
            "- No claim of decipherment is made, and no Voynich result is entered in the Neuralese CLAIMS.md ledger.",
            "- H04 and H08 were deferred before testing and have no fabricated p-values; they are excluded from the Benjamini-Hochberg family.",
            "- Control comparisons use five UD treebanks with different glyph inventories and punctuation/diacritic conventions; glyph-level divergence is descriptive, not a decipherment proof (see RIGHTS.md).",
            "- Sensitivity excluding `uncertain=1` tokens is descriptive only and never alters status.",
            "",
        ]
    )
    return "\n".join(lines)


def render_hypotheses_markdown(result: Mapping[str, object]) -> str:
    hypotheses = result.get("hypotheses", {})
    if not isinstance(hypotheses, Mapping):
        hypotheses = {}
    lines: list[str] = [
        "# Voynich Lab — Phase 2 hypothesis summary",
        "",
        "| ID | Tested | Status | Observed | p | q | Effect | 95% CI | Replication |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for hypothesis_id in sorted(hypotheses):
        row = hypotheses[hypothesis_id]
        if not isinstance(row, Mapping):
            continue
        if not row.get("tested", False):
            lines.append(
                f"| {hypothesis_id} | false | {row.get('status', 'inconclusive')} | n/a | n/a | n/a | n/a | n/a | n/a |"
            )
            continue
        primary = row.get("primary", {})
        if not isinstance(primary, Mapping):
            primary = {}
        bootstrap = primary.get("bootstrap_ci")
        ci_text = "n/a"
        if isinstance(bootstrap, Mapping):
            ci_text = (
                f"[{_format_number(bootstrap.get('lo'), 4)}, "
                f"{_format_number(bootstrap.get('hi'), 4)}]"
            )
        lines.append(
            "| "
            + " | ".join(
                [
                    _escape_table(hypothesis_id),
                    "true",
                    _escape_table(row.get("status", "inconclusive")),
                    _format_number(primary.get("observed"), 4),
                    _format_number(primary.get("p_value"), 4),
                    _format_number(primary.get("q_value"), 4),
                    _format_number(primary.get("effect_size"), 4),
                    ci_text,
                    _escape_table(_replication_summary(row)),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "No claim of decipherment is made. Failure to reject is not proof; "
            "H04 and H08 are deferred; see `LEDGER.md` (separate from Neuralese `CLAIMS.md`) "
            "and `reports/final.md` for limitations and the seven-criterion P4 falsification gate.",
            "",
        ]
    )
    return "\n".join(lines)


def _svg_escape(text: object) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_effect_svg(
    result: Mapping[str, object], width: int = 720, height: int = 360
) -> str:
    hypotheses = result.get("hypotheses", {})
    if not isinstance(hypotheses, Mapping):
        hypotheses = {}
    ids = sorted(hypotheses)
    width_f = float(width)
    height_f = float(height)
    left = 96.0
    right = 36.0
    top = 46.0
    bottom = 28.0
    plot_width = max(20.0, width_f - left - right)
    plot_height = max(20.0, height_f - top - bottom)
    row_height = plot_height / max(1, len(ids))
    effects: list[tuple[str, float | None]] = []
    for hypothesis_id in ids:
        row = hypotheses[hypothesis_id]
        effect: float | None = None
        if isinstance(row, Mapping) and row.get("tested"):
            primary = row.get("primary")
            if isinstance(primary, Mapping):
                value = primary.get("effect_size")
                if isinstance(value, (int, float)) and math.isfinite(float(value)):
                    effect = float(value)
        effects.append((hypothesis_id, effect))
    max_abs = max((abs(value) for _id, value in effects if value is not None), default=0.0)
    scale_max = max(1.0, max_abs)
    zero_x = left + plot_width / 2.0
    pixels_per_unit = (plot_width / 2.0) / scale_max
    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(width)}" height="{int(height)}" viewBox="0 0 {int(width)} {int(height)}" role="img" aria-label="Voynich Phase 2 standardized effects">',
        f'  <rect x="0" y="0" width="{int(width)}" height="{int(height)}" fill="#ffffff"/>',
        f'  <text x="{left:.1f}" y="24" font-family="sans-serif" font-size="14" fill="#111111">Voynich Lab Phase 2 — standardized effect sizes (primary held-out split)</text>',
        f'  <line x1="{zero_x:.2f}" y1="{top - 6:.2f}" x2="{zero_x:.2f}" y2="{top + plot_height + 4:.2f}" stroke="#666666" stroke-width="1"/>',
        f'  <text x="{zero_x:.2f}" y="{height_f - 8:.1f}" text-anchor="middle" font-family="sans-serif" font-size="10" fill="#555555">0</text>',
    ]
    for position, (hypothesis_id, effect) in enumerate(effects):
        row_top = top + position * row_height
        center_y = row_top + row_height / 2.0
        bar_height = max(6.0, row_height * 0.55)
        bar_y = center_y - bar_height / 2.0
        lines.append(
            f'  <text x="{left - 10:.1f}" y="{center_y + 4:.2f}" text-anchor="end" font-family="sans-serif" font-size="12" fill="#111111">{_svg_escape(hypothesis_id)}</text>'
        )
        if effect is None:
            lines.append(
                f'  <text x="{zero_x + 6:.2f}" y="{center_y + 4:.2f}" font-family="sans-serif" font-size="11" fill="#555555">n/a</text>'
            )
            continue
        bar_width = abs(effect) * pixels_per_unit
        if effect >= 0:
            x = zero_x
        else:
            x = zero_x - bar_width
        colour = "#2b6cb0" if effect >= 0 else "#c05621"
        lines.append(
            f'  <rect x="{x:.2f}" y="{bar_y:.2f}" width="{max(0.5, bar_width):.2f}" height="{bar_height:.2f}" fill="{colour}"/>'
        )
        label_x = min(width_f - right, max(zero_x, zero_x + bar_width) + 4.0) if effect >= 0 else max(left, zero_x - bar_width - 4.0)
        anchor = "start" if effect >= 0 else "end"
        lines.append(
            f'  <text x="{label_x:.2f}" y="{center_y + 4:.2f}" text-anchor="{anchor}" font-family="sans-serif" font-size="10" fill="#333333">{effect:.3f}</text>'
        )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Suite orchestration


def run_hypothesis_suite(
    primary_records: Sequence[TokenRecord],
    replication_records: Mapping[str, Sequence[TokenRecord]],
    page_split: Mapping[str, str],
    control_tokens: Mapping[str, Sequence[str]],
    nulls_report: Mapping[str, object],
    *,
    n_perm: int = N_PERM,
    n_boot: int = N_BOOT,
    seed: int = SEED,
    include_sensitivity: bool = True,
) -> dict[str, object]:
    """Run all pre-registered Phase 2 hypotheses and return strict-JSON data."""
    n_perm = int(n_perm)
    n_boot = int(n_boot)
    seed = int(seed)
    generator_means = _generator_means(nulls_report)
    control_counts = _control_glyph_counts(control_tokens)
    ctx = _Context(
        n_perm=n_perm,
        n_boot=n_boot,
        seed=seed,
        control_tokens=control_tokens,
        control_counts=control_counts,
        generator_means=generator_means,
    )

    primary_partition = partition_records(primary_records, page_split)
    heldout = primary_partition["heldout"]
    dev = primary_partition["dev"]

    rep_data: dict[str, Mapping[str, object]] = {}
    for name in sorted(replication_records):
        partition = partition_records(replication_records[name], page_split)
        rep_data[name] = {
            "heldout": partition["heldout"],
            "dev": partition["dev"],
            "unmapped": partition["unmapped"],
            "unmapped_tokens": len(partition["unmapped"]),
            "heldout_tokens": len(partition["heldout"]),
            "dev_tokens": len(partition["dev"]),
        }

    evaluators = {
        "H01": _evaluate_h01,
        "H02": _evaluate_h02,
        "H03": _evaluate_h03,
        "H05": _evaluate_h05,
        "H06": _evaluate_h06,
        "H07": _evaluate_h07,
    }
    evaluated: dict[str, dict[str, object]] = {}
    for hypothesis_id in HYPOTHESIS_IDS:
        evaluator = evaluators[hypothesis_id]
        evaluated[hypothesis_id] = evaluator(ctx, heldout, dev, rep_data)

    p_values = [
        float(evaluated[hypothesis_id]["primary"]["p_value"])  # type: ignore[index]
        for hypothesis_id in HYPOTHESIS_IDS
    ]
    q_values = benjamini_hochberg(p_values)
    bh_p_values = {
        hypothesis_id: p_values[position]
        for position, hypothesis_id in enumerate(HYPOTHESIS_IDS)
    }
    bh_q_values = {
        hypothesis_id: float(q_values[position])
        for position, hypothesis_id in enumerate(HYPOTHESIS_IDS)
    }

    hypotheses: dict[str, object] = {}
    for hypothesis_id in ("H01", "H02", "H03", "H04", "H05", "H06", "H07", "H08"):
        if hypothesis_id in DEFERRED_IDS:
            hypotheses[hypothesis_id] = {
                "id": hypothesis_id,
                "tested": False,
                "status": "inconclusive",
                "reason": DEFERRED_REASONS[hypothesis_id],
                "artifact": ARTIFACT_PATH,
            }
            continue
        partial = evaluated[hypothesis_id]
        primary = partial["primary"]
        assert isinstance(primary, dict)
        primary["q_value"] = bh_q_values[hypothesis_id]
        row: dict[str, object] = {
            "id": hypothesis_id,
            "tested": True,
            "primary": primary,
            "split_checks": partial["split_checks"],
            "replications": partial["replications"],
        }
        if include_sensitivity:
            filtered = [record for record in heldout if not record.uncertain]
            control_mean = None
            if hypothesis_id == "H05":
                value = primary.get("control_mean")
                control_mean = None if value is None else float(value)
            row["sensitivity_exclude_uncertain"] = _sensitivity_row(
                hypothesis_id, filtered, ctx, primary, control_mean
            )
        status, reason = decide_status(hypothesis_id, row)
        row["status"] = status
        row["reason"] = reason
        row["artifact"] = ARTIFACT_PATH
        hypotheses[hypothesis_id] = row

    primary_split = split_summary(primary_records, page_split)
    replication_split: dict[str, object] = {}
    for name in sorted(rep_data):
        data = rep_data[name]
        replication_split[name] = {
            "heldout_tokens": int(data["heldout_tokens"]),
            "dev_tokens": int(data["dev_tokens"]),
            "unmapped_tokens": int(data["unmapped_tokens"]),
        }

    return {
        "schema_version": "voynich-hypotheses/1.0",
        "seed": seed,
        "n_perm": n_perm,
        "n_boot": n_boot,
        "alpha": ALPHA,
        "hypotheses": hypotheses,
        "bh": {
            "method": "benjamini-hochberg",
            "alpha": ALPHA,
            "ids": list(HYPOTHESIS_IDS),
            "p_values": bh_p_values,
            "q_values": bh_q_values,
        },
        "split": {
            "primary": primary_split,
            "replications": replication_split,
        },
    }
