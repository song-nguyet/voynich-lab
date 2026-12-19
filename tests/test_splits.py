import json
import tempfile
import unittest
from pathlib import Path

from scripts.normalize import TokenRecord
from scripts.splits import (
    page_strata,
    partition_records,
    split_summary,
    stratified_page_split,
    write_split_manifest,
)


def rec(
    page,
    section="herbal",
    hand="1",
    text="daiin",
    token_index=0,
    uncertain=False,
):
    return TokenRecord(
        source="test",
        page=page,
        locus=f"{page}.1",
        line_no=1,
        token_index=token_index,
        raw=text,
        normalized=text,
        uncertain=uncertain,
        illegible=False,
        section=section,
        hand=hand,
        alphabet="Eva-",
    )


class SplitTests(unittest.TestCase):
    def test_split_deterministic_and_disjoint(self):
        records = [rec(f"p{index:02d}", "herbal" if index < 5 else "astronomical", "1" if index < 5 else "2") for index in range(1, 11)]
        first = stratified_page_split(records, holdout_fraction=0.2, seed=1)
        second = stratified_page_split(records, holdout_fraction=0.2, seed=1)
        self.assertEqual(first, second)
        pages = {record.page for record in records}
        self.assertEqual(set(first), pages)
        self.assertEqual(
            {page for page, split in first.items() if split == "dev"}
            & {page for page, split in first.items() if split == "heldout"},
            set(),
        )
        self.assertEqual(
            {page for page, split in first.items() if split == "dev"}
            | {page for page, split in first.items() if split == "heldout"},
            pages,
        )

    def test_stratified_holds_at_least_one_page_per_multi_page_stratum(self):
        records = [rec(page) for page in ("a1", "a2", "a3", "a4")]
        records.append(rec("b1", "astronomical", "2"))
        split = stratified_page_split(records, holdout_fraction=0.2, seed=1)
        # Documented RNG rule: one local Random(1) shuffles each sorted stratum.
        self.assertEqual(split["a4"], "heldout")
        self.assertEqual(split["a1"], "dev")
        self.assertEqual(split["b1"], "dev")

    def test_page_stratum_uses_dominant_and_tie_breaks(self):
        records = [
            rec("p1", "herbal", "1"),
            rec("p1", "herbal", "1"),
            rec("p1", "herbal", "1"),
            rec("p1", "biological", "2"),
            rec("p2", "herbal", "1"),
            rec("p2", "biological", "2"),
        ]
        strata = page_strata(records)
        self.assertEqual(strata["p1"], "herbal|1")
        self.assertEqual(strata["p2"], "biological|2")

    def test_partition_unmapped_records(self):
        records = [rec("p1"), rec("p2"), rec("p3"), rec("p1", token_index=1)]
        split = {"p1": "dev", "p2": "heldout"}
        partitioned = partition_records(records, split)
        self.assertEqual([r.page for r in partitioned["dev"]], ["p1", "p1"])
        self.assertEqual([r.page for r in partitioned["heldout"]], ["p2"])
        self.assertEqual([r.page for r in partitioned["unmapped"]], ["p3"])
        self.assertEqual(
            [r.token_index for r in partitioned["dev"]], [0, 1]
        )

    def test_manifest_roundtrip(self):
        records = [rec("p1"), rec("p2", "astronomical", "2")]
        split = stratified_page_split(records, holdout_fraction=0.2, seed=1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "split.json"
            manifest = write_split_manifest(
                records, split, path, seed=1, holdout_fraction=0.2
            )
            self.assertTrue(path.exists())
            reloaded = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(reloaded, manifest)
        self.assertEqual(reloaded["schema_version"], "voynich-split/1.0")
        self.assertEqual(sorted(reloaded["pages"]), ["p1", "p2"])
        self.assertIn("counts", reloaded)
        self.assertEqual(reloaded["seed"], 1)
        self.assertEqual(reloaded["holdout_fraction"], 0.2)

    def test_empty_records(self):
        self.assertEqual(page_strata([]), {})
        self.assertEqual(stratified_page_split([]), {})
        summary = split_summary([], {})
        self.assertEqual(summary["pages"], {"dev": 0, "heldout": 0})
        self.assertEqual(summary["tokens"], {"dev": 0, "heldout": 0})
        self.assertEqual(summary["strata"], {})


if __name__ == "__main__":
    unittest.main()
