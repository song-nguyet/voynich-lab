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


def baseline_report(records: Sequence[TokenRecord]) -> dict[str, object]:
    tokens = [record.normalized for record in records]
    glyph_counts = Counter(char for token in tokens for char in token)
    word_counts = Counter(tokens)
    section_counts = Counter(record.section for record in records)
    hand_counts = Counter(record.hand for record in records)
    combined_text = "".join(tokens)

    return {
        "n_tokens": len(tokens),
        "n_types": len(word_counts),
        "glyph_counts": dict(glyph_counts),
        "word_counts": dict(word_counts),
        "word_length_histogram": word_length_histogram(tokens),
        "entropy_glyph": shannon_entropy(glyph_counts),
        "entropy_word": shannon_entropy(word_counts),
        "index_of_coincidence": index_of_coincidence(combined_text),
        "zipf_slope": zipf_slope(word_counts),
        "section_counts": dict(section_counts),
        "hand_counts": dict(hand_counts),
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
