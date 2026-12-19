"""Statistical primitives shared by the Phase 2 pre-registered hypotheses.

Everything here is deterministic, offline, and accepts explicit seeds.  The
permutation and bootstrap functions return JSON-native Python floats/ints,
never NumPy scalars, so callers can serialise results with strict JSON.
"""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Callable, Mapping, Sequence

import numpy as np

from scripts.normalize import TokenRecord
from scripts.stats import js_divergence

ALTERNATIVES = ("two-sided", "greater", "less")
BOOTSTRAP_METHOD = "bias-shifted page-block percentile bootstrap"


def permutation_summary(
    observed: float,
    null_draws: Sequence[float],
    alternative: str = "two-sided",
) -> dict[str, object]:
    """Summarize a permutation null with the +1 corrected empirical p-value."""
    if alternative not in ALTERNATIVES:
        raise ValueError(
            f"alternative must be one of {ALTERNATIVES!r}, got {alternative!r}"
        )
    draws = [float(value) for value in null_draws]
    if not draws:
        raise ValueError("null_draws must not be empty")
    count = len(draws)
    null_mean = sum(draws) / count
    null_sd = statistics.stdev(draws) if count >= 2 else 0.0
    obs = float(observed)
    if alternative == "greater":
        extremes = sum(1 for value in draws if value >= obs)
    elif alternative == "less":
        extremes = sum(1 for value in draws if value <= obs)
    else:
        observed_deviation = abs(obs - null_mean)
        extremes = sum(
            1 for value in draws if abs(value - null_mean) >= observed_deviation
        )
    tolerance = 1e-12 * max(1.0, abs(obs), abs(null_mean))
    standardized_effect = (
        (obs - null_mean) / null_sd if null_sd > tolerance else None
    )
    return {
        "n_perm": count,
        "alternative": alternative,
        "p_value": float((extremes + 1) / (count + 1)),
        "null_mean": float(null_mean),
        "null_sd": float(null_sd),
        "standardized_effect": (
            None if standardized_effect is None else float(standardized_effect)
        ),
        "min": float(min(draws)),
        "max": float(max(draws)),
    }


def page_word_pair_count(records: Sequence[TokenRecord]) -> float:
    """Sum over pages and words of C(count(page, word), 2)."""
    counts: dict[str, Counter[str]] = {}
    for record in records:
        counts.setdefault(record.page, Counter())[record.normalized] += 1
    total = 0
    for counter in counts.values():
        for count in counter.values():
            if count >= 2:
                total += count * (count - 1) // 2
    return float(total)


def _mutual_information(codes: np.ndarray, n_glyphs: int, period: int) -> float:
    length = codes.size
    rows = np.arange(length) % period
    joint = np.bincount(
        rows * n_glyphs + codes, minlength=period * n_glyphs
    ).reshape(period, n_glyphs)
    row_totals = joint.sum(axis=1, keepdims=True).repeat(n_glyphs, axis=1)
    col_totals = joint.sum(axis=0, keepdims=True).repeat(period, axis=0)
    nonzero = joint > 0
    cells = joint[nonzero].astype(np.float64)
    numerator = cells * length
    denominator = row_totals[nonzero] * col_totals[nonzero]
    score = float(np.sum((cells / length) * np.log2(numerator / denominator)))
    return max(0.0, score)


def periodicity_score_codes(
    codes: np.ndarray, n_glyphs: int, max_period: int = 20
) -> tuple[float, int]:
    """Vectorized periodicity score for integer glyph codes."""
    array = np.asarray(codes, dtype=np.int64)
    length = int(array.size)
    if length < 2 or max_period < 2 or n_glyphs <= 0:
        return (0.0, 0)
    best_score = -math.inf
    best_period = 0
    upper = min(int(max_period), length)
    for period in range(2, upper + 1):
        score = _mutual_information(array, int(n_glyphs), period)
        if score > best_score + 1e-12:
            best_score = score
            best_period = period
    if best_period == 0:
        return (0.0, 0)
    return (float(max(0.0, best_score)), int(best_period))


def periodicity_score(
    glyphs: Sequence[str], max_period: int = 20
) -> tuple[float, int]:
    """Max mutual information (bits) between glyph and position mod p."""
    length = len(glyphs)
    if length < 2 or max_period < 2:
        return (0.0, 0)
    mapping: dict[str, int] = {}
    codes = np.empty(length, dtype=np.int64)
    for index, glyph in enumerate(glyphs):
        code = mapping.get(glyph)
        if code is None:
            code = len(mapping)
            mapping[glyph] = code
        codes[index] = code
    return periodicity_score_codes(codes, len(mapping), max_period)


def _hamming_at_most_one(left: str, right: str) -> bool:
    if len(left) != len(right):
        return False
    differences = 0
    for first, second in zip(left, right):
        if first != second:
            differences += 1
            if differences > 1:
                return False
    return True


def adjacent_copy_rate(tokens: Sequence[str]) -> float:
    """Fraction of adjacent pairs equal in length with Hamming distance <= 1."""
    if len(tokens) < 2:
        return 0.0
    matches = 0
    for index in range(1, len(tokens)):
        if len(tokens[index - 1]) == len(tokens[index]) and _hamming_at_most_one(
            tokens[index - 1], tokens[index]
        ):
            matches += 1
    return float(matches / (len(tokens) - 1))


def section_word_separation(
    records: Sequence[TokenRecord], label_field: str = "section"
) -> float:
    """Weighted JS divergence of group word distributions from the global one."""
    if not records:
        return 0.0
    global_counts: Counter[str] = Counter()
    groups: dict[str, Counter[str]] = {}
    for record in records:
        token = record.normalized
        global_counts[token] += 1
        label = getattr(record, label_field) or "unknown"
        groups.setdefault(str(label), Counter())[token] += 1
    total = sum(global_counts.values())
    if total <= 0:
        return 0.0
    separation = 0.0
    for label in sorted(groups):
        counts = groups[label]
        group_total = sum(counts.values())
        if group_total <= 0:
            continue
        separation += (group_total / total) * js_divergence(counts, global_counts)
    return float(separation)


def bootstrap_records_statistic(
    records: Sequence[TokenRecord],
    statistic_fn: Callable[[Sequence[TokenRecord]], float],
    n_boot: int = 1000,
    seed: int = 1,
) -> dict[str, object]:
    """Bias-shifted page-block percentile bootstrap over a record statistic."""
    entries = list(records)
    if not entries or n_boot <= 0:
        return {
            "estimate": 0.0,
            "mean": 0.0,
            "bias": 0.0,
            "raw_lo": 0.0,
            "raw_hi": 0.0,
            "lo": 0.0,
            "hi": 0.0,
            "sd": 0.0,
            "n_boot": int(max(0, n_boot)),
            "seed": int(seed),
            "unit": "page",
            "method": BOOTSTRAP_METHOD,
        }
    grouped: dict[str, list[TokenRecord]] = {}
    for record in entries:
        grouped.setdefault(record.page, []).append(record)
    page_blocks = [grouped[page] for page in sorted(grouped)]
    n_pages = len(page_blocks)
    estimate = float(statistic_fn(list(entries)))
    rng = np.random.default_rng(seed)
    replicates = np.empty(int(n_boot), dtype=np.float64)
    for replicate in range(int(n_boot)):
        sampled = rng.integers(0, n_pages, size=n_pages)
        resample: list[TokenRecord] = []
        for page_position in sampled:
            resample.extend(page_blocks[int(page_position)])
        replicates[replicate] = float(statistic_fn(resample))
    mean = float(replicates.mean())
    bias = mean - estimate
    raw_lo, raw_hi = np.percentile(replicates, [2.5, 97.5])
    raw_lo = float(raw_lo)
    raw_hi = float(raw_hi)
    sd = float(np.std(replicates, ddof=1)) if len(replicates) >= 2 else 0.0
    return {
        "estimate": estimate,
        "mean": mean,
        "bias": bias,
        "raw_lo": raw_lo,
        "raw_hi": raw_hi,
        "lo": raw_lo - bias,
        "hi": raw_hi - bias,
        "sd": sd,
        "n_boot": int(n_boot),
        "seed": int(seed),
        "unit": "page",
        "method": BOOTSTRAP_METHOD,
    }


def glyph_multinomial_null(
    control_glyph_counts: Mapping[str, Mapping[str, int]],
    target_glyph_total: int,
    n_resamples: int = 10000,
    seed: int = 1,
) -> dict[str, object]:
    """Pooled multinomial glyph null from known-language control profiles."""
    languages = sorted(control_glyph_counts)
    target = int(target_glyph_total)
    requested = max(0, int(n_resamples))
    if not languages or target <= 0 or requested <= 0:
        return {
            "index_of_coincidence": [],
            "entropy_glyph": [],
            "languages": languages,
            "total": 0,
            "seed": int(seed),
        }
    base, remainder = divmod(requested, len(languages))
    rng = np.random.default_rng(seed)
    ic_values: list[float] = []
    entropy_values: list[float] = []
    for index, language in enumerate(languages):
        draws_here = base + (1 if index < remainder else 0)
        counts = control_glyph_counts[language]
        glyphs = sorted(counts)
        weights = np.array(
            [max(0, int(counts[glyph])) for glyph in glyphs], dtype=np.float64
        )
        weight_total = float(weights.sum())
        if draws_here <= 0:
            continue
        if weight_total <= 0 or not glyphs:
            ic_values.extend([0.0] * draws_here)
            entropy_values.extend([0.0] * draws_here)
            continue
        probabilities = weights / weight_total
        draws = rng.multinomial(target, probabilities, size=draws_here).astype(
            np.float64
        )
        if target >= 2:
            numerator = (draws * (draws - 1.0)).sum(axis=1)
            ic_values.extend(
                float(value) for value in numerator / (target * (target - 1.0))
            )
        else:
            ic_values.extend([0.0] * draws_here)
        if draws.shape[1] <= 1:
            entropy_values.extend([0.0] * draws_here)
        else:
            row_totals = draws.sum(axis=1, keepdims=True)
            safe_totals = np.where(row_totals > 0, row_totals, 1.0)
            proportions = draws / safe_totals
            positive = proportions > 0
            terms = np.zeros_like(proportions)
            terms[positive] = -proportions[positive] * np.log2(
                proportions[positive]
            )
            entropy_values.extend(float(value) for value in terms.sum(axis=1))
    return {
        "index_of_coincidence": ic_values,
        "entropy_glyph": entropy_values,
        "languages": languages,
        "total": len(ic_values),
        "seed": int(seed),
    }
