"""Deterministic stratified folio split for Phase 2 hypothesis tests.

A page is a folio side (for example ``f1r``); a stratum is the dominant
``section|hand`` pair on that page, counted over normalized tokens.  The
split keeps whole pages together so that tokens from one page never appear
in both the development and held-out sets.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from scripts.normalize import TokenRecord

SPLIT_SCHEMA_VERSION = "voynich-split/1.0"
SPLIT_KEYS = ("dev", "heldout")


def _record_stratum(record: TokenRecord) -> str:
    section = record.section or "unknown"
    hand = record.hand or "unknown"
    return f"{section}|{hand}"


def page_strata(records: Sequence[TokenRecord]) -> dict[str, str]:
    """Return the dominant ``section|hand`` stratum for every page."""
    counts: dict[str, Counter[str]] = {}
    for record in records:
        counts.setdefault(record.page, Counter())[_record_stratum(record)] += 1
    strata: dict[str, str] = {}
    for page, counter in counts.items():
        # Highest token count wins; ties resolve to the lexicographically
        # smallest stratum string.
        strata[page] = min(
            counter.items(), key=lambda item: (-item[1], item[0])
        )[0]
    return strata


def stratified_page_split(
    records: Sequence[TokenRecord],
    holdout_fraction: float = 0.2,
    seed: int = 1,
) -> dict[str, str]:
    """Assign every page to ``dev`` or ``heldout`` within each stratum."""
    strata = page_strata(records)
    by_stratum: dict[str, list[str]] = {}
    for page, stratum in strata.items():
        by_stratum.setdefault(stratum, []).append(page)

    rng = random.Random(seed)
    page_to_split: dict[str, str] = {}
    for stratum in sorted(by_stratum):
        pages = sorted(by_stratum[stratum])
        rng.shuffle(pages)
        page_count = len(pages)
        if page_count >= 2:
            holdout_count = max(1, int(round(holdout_fraction * page_count)))
        else:
            holdout_count = 0
        for position, page in enumerate(pages):
            page_to_split[page] = (
                "heldout" if position < holdout_count else "dev"
            )

    if page_to_split and "heldout" not in page_to_split.values():
        page_to_split[sorted(page_to_split)[-1]] = "heldout"
    return page_to_split


def split_summary(
    records: Sequence[TokenRecord], page_to_split: Mapping[str, str]
) -> dict[str, object]:
    """Page/token counts per split plus page counts per stratum."""
    strata = page_strata(records)
    pages = {key: 0 for key in SPLIT_KEYS}
    tokens = {key: 0 for key in SPLIT_KEYS}
    stratum_counts: dict[str, dict[str, int]] = {}
    seen_pages: set[str] = set()
    for record in records:
        split = page_to_split.get(record.page)
        if split not in SPLIT_KEYS:
            continue
        tokens[split] += 1
        if record.page not in seen_pages:
            seen_pages.add(record.page)
            pages[split] += 1
            stratum = strata.get(record.page, "unknown|unknown")
            counts = stratum_counts.setdefault(
                stratum, {key: 0 for key in SPLIT_KEYS}
            )
            counts[split] += 1
    return {
        "pages": pages,
        "tokens": tokens,
        "strata": {
            stratum: stratum_counts[stratum] for stratum in sorted(stratum_counts)
        },
    }


def partition_records(
    records: Sequence[TokenRecord], page_to_split: Mapping[str, str]
) -> dict[str, list[TokenRecord]]:
    """Partition records by page split, preserving original record order."""
    partitioned: dict[str, list[TokenRecord]] = {
        "dev": [],
        "heldout": [],
        "unmapped": [],
    }
    for record in records:
        split = page_to_split.get(record.page)
        target = split if split in SPLIT_KEYS else "unmapped"
        partitioned[target].append(record)
    return partitioned


def write_split_manifest(
    records: Sequence[TokenRecord],
    page_to_split: Mapping[str, str],
    path: Path,
    *,
    seed: int,
    holdout_fraction: float,
) -> dict[str, object]:
    """Write the split manifest as strict JSON and return the payload."""
    strata = page_strata(records)
    manifest: dict[str, object] = {
        "schema_version": SPLIT_SCHEMA_VERSION,
        "seed": int(seed),
        "holdout_fraction": float(holdout_fraction),
        "pages": {
            page: {
                "split": page_to_split[page],
                "stratum": strata.get(page, "unknown|unknown"),
            }
            for page in sorted(page_to_split)
        },
        "counts": split_summary(records, page_to_split),
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest
