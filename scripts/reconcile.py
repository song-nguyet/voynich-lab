from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from scripts.normalize import TokenRecord


def levenshtein(a: Sequence[str], b: Sequence[str]) -> int:
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, start=1):
        current = [i] + [0] * len(b)
        for j, right in enumerate(b, start=1):
            cost = 0 if left == right else 1
            current[j] = min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + cost,
            )
        previous = current
    return previous[-1]


def compare_token_lists(
    primary: Sequence[str], replication: Sequence[str]
) -> dict[str, float | int]:
    distance = levenshtein(primary, replication)
    max_len = max(len(primary), len(replication))
    normalized = distance / max_len if max_len else 0.0
    return {
        "edit_distance": distance,
        "max_len": max_len,
        "normalized_edit_distance": normalized,
        "exact_match_rate": 1.0 - normalized,
    }


def _group_by_locus(
    records: Sequence[TokenRecord],
) -> dict[tuple[str, str], list[TokenRecord]]:
    grouped: dict[tuple[str, str], list[TokenRecord]] = {}
    for record in records:
        key = (record.page, record.locus)
        grouped.setdefault(key, []).append(record)
    for items in grouped.values():
        items.sort(key=lambda item: item.token_index)
    return grouped


def _alphabet_family(alphabet: str) -> str:
    """Normalize EVA header variants (Eva-, EvaT, Eva-T) to one family."""
    normalized = alphabet.strip().casefold()
    if normalized.startswith("eva"):
        return "eva"
    return normalized


def reconcile_records(
    primary: Sequence[TokenRecord],
    replication: Sequence[TokenRecord],
    allow_cross_alphabet: bool = False,
) -> dict[str, object]:
    primary_alphabets = {record.alphabet for record in primary}
    replication_alphabets = {record.alphabet for record in replication}
    primary_families = {_alphabet_family(a) for a in primary_alphabets}
    replication_families = {_alphabet_family(a) for a in replication_alphabets}
    if (
        primary_families
        and replication_families
        and primary_families != replication_families
        and not allow_cross_alphabet
    ):
        raise ValueError(
            "cross-alphabet reconciliation is disabled: "
            f"primary={sorted(primary_alphabets)} "
            f"replication={sorted(replication_alphabets)}"
        )

    primary_groups = _group_by_locus(primary)
    replication_groups = _group_by_locus(replication)
    all_keys = sorted(set(primary_groups) | set(replication_groups))

    per_locus: list[dict[str, object]] = []
    per_page: dict[str, dict[str, object]] = {}
    total_distance = 0
    total_max_len = 0
    unstable_loci = 0

    for page, locus in all_keys:
        primary_tokens = [
            record.normalized for record in primary_groups.get((page, locus), [])
        ]
        replication_tokens = [
            record.normalized for record in replication_groups.get((page, locus), [])
        ]
        comparison = compare_token_lists(primary_tokens, replication_tokens)
        distance = int(comparison["edit_distance"])
        max_len = int(comparison["max_len"])
        is_unstable = distance > 0

        total_distance += distance
        total_max_len += max_len
        if is_unstable:
            unstable_loci += 1

        per_locus.append(
            {
                "page": page,
                "locus": locus,
                "distance": distance,
                "max_len": max_len,
            }
        )

        page_stats = per_page.setdefault(
            page,
            {
                "loci": 0,
                "tokens_primary": 0,
                "tokens_replication": 0,
                "total_edit_distance": 0,
                "max_len": 0,
                "unstable_loci": 0,
            },
        )
        page_stats["loci"] = int(page_stats["loci"]) + 1
        page_stats["tokens_primary"] = int(page_stats["tokens_primary"]) + len(
            primary_tokens
        )
        page_stats["tokens_replication"] = int(page_stats["tokens_replication"]) + len(
            replication_tokens
        )
        page_stats["total_edit_distance"] = (
            int(page_stats["total_edit_distance"]) + distance
        )
        page_stats["max_len"] = int(page_stats["max_len"]) + max_len
        if is_unstable:
            page_stats["unstable_loci"] = int(page_stats["unstable_loci"]) + 1

    for page_stats in per_page.values():
        page_max_len = int(page_stats["max_len"])
        page_normalized = (
            int(page_stats["total_edit_distance"]) / page_max_len
            if page_max_len
            else 0.0
        )
        page_stats["normalized_edit_distance"] = page_normalized
        page_stats["exact_match_rate"] = 1.0 - page_normalized

    normalized = total_distance / total_max_len if total_max_len else 0.0
    return {
        "primary_source": primary[0].source if primary else "",
        "replication_source": replication[0].source if replication else "",
        "n_loci": len(all_keys),
        "n_tokens_primary": len(primary),
        "n_tokens_replication": len(replication),
        "total_edit_distance": total_distance,
        "normalized_edit_distance": normalized,
        "exact_match_rate": 1.0 - normalized,
        "unstable_loci": unstable_loci,
        "per_page": per_page,
        "per_locus": per_locus,
    }


def write_reconciliation_json(report: dict[str, object], path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
