from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from scripts.normalize import TokenRecord


def shannon_entropy(counts: Mapping[str, int]) -> float:
    positive = [count for count in counts.values() if count > 0]
    if len(positive) <= 1:
        return 0.0
    total = sum(positive)
    entropy = 0.0
    for count in positive:
        probability = count / total
        entropy -= probability * math.log2(probability)
    return entropy


def entropy_glyph_conditional(tokens: Iterable[str]) -> float:
    """Conditional glyph entropy H(next | previous) within tokens, in bits."""
    token_list = list(tokens)
    if not token_list:
        return 0.0
    separator = "\x00"
    if any(separator in token for token in token_list):
        pair_counts: Counter[tuple[str, str]] = Counter()
        for token in token_list:
            for left, right in zip(token, token[1:]):
                pair_counts[(left, right)] += 1
    else:
        text = separator.join(token_list)
        pair_counts = Counter(zip(text, text[1:]))
        pair_counts = Counter(
            {
                pair: count
                for pair, count in pair_counts.items()
                if pair[0] != separator and pair[1] != separator
            }
        )
    total = sum(pair_counts.values())
    if total == 0:
        return 0.0
    previous_counts: Counter[str] = Counter()
    for (left, _right), count in pair_counts.items():
        previous_counts[left] += count
    entropy = 0.0
    for (left, _right), count in pair_counts.items():
        joint = count / total
        conditional = count / previous_counts[left]
        entropy -= joint * math.log2(conditional)
    return entropy


def js_divergence(
    counts_a: Mapping[str, int], counts_b: Mapping[str, int]
) -> float:
    """Jensen-Shannon divergence (base 2) between two count distributions."""
    total_a = sum(count for count in counts_a.values() if count > 0)
    total_b = sum(count for count in counts_b.values() if count > 0)
    if total_a == 0 or total_b == 0:
        return 0.0
    keys = sorted(set(counts_a) | set(counts_b))
    divergence = 0.0
    for key in keys:
        p = max(0, counts_a.get(key, 0)) / total_a
        q = max(0, counts_b.get(key, 0)) / total_b
        mean = (p + q) / 2.0
        if p > 0:
            divergence += 0.5 * p * math.log2(p / mean)
        if q > 0:
            divergence += 0.5 * q * math.log2(q / mean)
    return divergence


def kl_divergence(
    counts_a: Mapping[str, int],
    counts_b: Mapping[str, int],
    smoothing: float = 1e-9,
) -> float:
    """Kullback-Leibler divergence D_KL(A || B) in bits with smoothing."""
    total_a = sum(count for count in counts_a.values() if count > 0)
    total_b = sum(count for count in counts_b.values() if count > 0)
    if total_a == 0 or total_b == 0:
        return 0.0
    keys = sorted(set(counts_a) | set(counts_b))
    size = len(keys)
    if size == 0:
        return 0.0
    eps = max(0.0, float(smoothing))
    denom_a = total_a + eps * size
    denom_b = total_b + eps * size
    divergence = 0.0
    for key in keys:
        p = (max(0, counts_a.get(key, 0)) + eps) / denom_a
        q = (max(0, counts_b.get(key, 0)) + eps) / denom_b
        if p > 0.0 and q > 0.0:
            divergence += p * math.log2(p / q)
    return max(0.0, divergence)


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """Benjamini-Hochberg FDR-adjusted q-values, in input order."""
    values = [float(value) for value in p_values]
    count = len(values)
    if count == 0:
        return []
    order = sorted(range(count), key=lambda index: values[index])
    adjusted = [0.0] * count
    running = 1.0
    for rank in range(count, 0, -1):
        index = order[rank - 1]
        candidate = values[index] * count / rank
        running = min(running, candidate)
        adjusted[index] = min(1.0, max(0.0, running))
    return adjusted


def index_of_coincidence(text: str) -> float:
    length = len(text)
    if length < 2:
        return 0.0
    counts = Counter(text)
    numerator = sum(count * (count - 1) for count in counts.values())
    return numerator / (length * (length - 1))


def zipf_slope(counts: Mapping[str, int]) -> float:
    frequencies = sorted(
        (count for count in counts.values() if count > 0), reverse=True
    )
    if len(frequencies) < 2:
        return 0.0
    xs = [math.log10(rank) for rank in range(1, len(frequencies) + 1)]
    ys = [math.log10(frequency) for frequency in frequencies]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0:
        return 0.0
    numerator = sum(
        (x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True)
    )
    return numerator / denominator


def word_length_histogram(tokens: Iterable[str]) -> dict[int, int]:
    histogram: dict[int, int] = {}
    for token in tokens:
        length = len(token)
        histogram[length] = histogram.get(length, 0) + 1
    return histogram


def glyph_position_counts(tokens: Iterable[str]) -> dict[str, dict[str, int]]:
    positions: dict[str, dict[str, int]] = {}
    for token in tokens:
        length = len(token)
        if length == 0:
            continue
        for index, glyph in enumerate(token):
            entry = positions.setdefault(
                glyph, {"first": 0, "middle": 0, "last": 0}
            )
            if length == 1:
                entry["first"] += 1
                entry["last"] += 1
            elif index == 0:
                entry["first"] += 1
            elif index == length - 1:
                entry["last"] += 1
            else:
                entry["middle"] += 1
    return positions


def _token_metrics(tokens: Sequence[str]) -> dict[str, object]:
    glyph_counts = Counter(char for token in tokens for char in token)
    word_counts = Counter(tokens)
    return {
        "n_tokens": len(tokens),
        "n_types": len(word_counts),
        "entropy_glyph": shannon_entropy(glyph_counts),
        "entropy_glyph_conditional": entropy_glyph_conditional(tokens),
        "entropy_word": shannon_entropy(word_counts),
        "index_of_coincidence": index_of_coincidence("".join(tokens)),
        "zipf_slope": zipf_slope(word_counts),
        "mean_word_length": (
            sum(len(token) for token in tokens) / len(tokens) if tokens else 0.0
        ),
    }


def subset_summaries(
    records: Sequence[TokenRecord],
) -> dict[str, dict[str, dict[str, object]]]:
    """Descriptive metrics grouped by section, hand, Currier language, and Currier hand."""
    groups: dict[str, dict[str, list[str]]] = {
        "section": {},
        "hand": {},
        "currier": {},
        "currier_hand": {},
    }
    for record in records:
        for field in ("section", "hand", "currier", "currier_hand"):
            value = str(getattr(record, field))
            groups[field].setdefault(value, []).append(record.normalized)
    return {
        field: {
            value: _token_metrics(tokens)
            for value, tokens in sorted(values.items())
        }
        for field, values in groups.items()
    }


def baseline_report(records: Sequence[TokenRecord]) -> dict[str, object]:
    tokens = [record.normalized for record in records]
    glyph_counts = Counter(char for token in tokens for char in token)
    word_counts = Counter(tokens)
    section_counts = Counter(record.section for record in records)
    hand_counts = Counter(record.hand for record in records)
    currier_counts = Counter(record.currier for record in records)
    currier_hand_counts = Counter(record.currier_hand for record in records)
    combined_text = "".join(tokens)
    line_initial = [
        record.normalized for record in records if record.token_index == 0
    ]
    line_medial = [
        record.normalized for record in records if record.token_index != 0
    ]
    initial_glyph_counts = Counter(char for token in line_initial for char in token)
    medial_glyph_counts = Counter(char for token in line_medial for char in token)

    return {
        "n_tokens": len(tokens),
        "n_types": len(word_counts),
        "glyph_counts": dict(glyph_counts),
        "word_counts": dict(word_counts),
        "word_length_histogram": word_length_histogram(tokens),
        "entropy_glyph": shannon_entropy(glyph_counts),
        "entropy_glyph_conditional": entropy_glyph_conditional(tokens),
        "entropy_word": shannon_entropy(word_counts),
        "index_of_coincidence": index_of_coincidence(combined_text),
        "zipf_slope": zipf_slope(word_counts),
        "glyph_position_counts": glyph_position_counts(tokens),
        "line_initial_tokens": len(line_initial),
        "line_medial_tokens": len(line_medial),
        "line_initial_mean_word_length": (
            sum(len(token) for token in line_initial) / len(line_initial)
            if line_initial
            else 0.0
        ),
        "line_medial_mean_word_length": (
            sum(len(token) for token in line_medial) / len(line_medial)
            if line_medial
            else 0.0
        ),
        "line_initial_vs_medial_js": js_divergence(
            initial_glyph_counts, medial_glyph_counts
        ),
        "section_counts": dict(section_counts),
        "hand_counts": dict(hand_counts),
        "currier_counts": dict(currier_counts),
        "currier_hand_counts": dict(currier_hand_counts),
        "subset_summaries": subset_summaries(records),
        "top_words": [
            [word, count] for word, count in word_counts.most_common(20)
        ],
    }


def write_baseline_json(report: dict[str, object], path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
