# Voynich Lab Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a reproducible text-data foundation for Voynich Lab: fetch and hash sources, parse IVTFF 2.0 transcriptions, reconcile multiple transcriptions, compute a descriptive baseline, generate null models, and emit a report.

**Architecture:** A small Python package under `scripts/` using stdlib + NumPy only. Raw downloads live in `data/raw/` (gitignored) and are tracked by `data/manifest.json` with SHA-256. Parsed tokens become a canonical CSV; reconciliation and baseline outputs are JSON/Markdown/SVG under `data/processed/` and `reports/`.

**Tech Stack:** Python 3.14.10, stdlib (`unittest`, `csv`, `json`, `hashlib`, `urllib`, `difflib`, `dataclasses`), NumPy 2.5.5. No pandas, scikit-learn, torch, or network access in tests.

**Spec:** `/data/user/0/ai.antigem/files/home/projects/voynich-lab/docs/superpowers/specs/2026-12-17-voynich-lab-design.md`

## Global Constraints

- Python 3.14; only stdlib + NumPy. Do not add pandas, scikit-learn, torch, or pytest.
- Tests use `unittest`; run with `python3 -m unittest discover -s tests -v`.
- No network in tests. Use `file://` fixtures or temporary files.
- `data/raw/` is gitignored; never commit downloaded images, PDFs, or transcription files.
- Every downloaded source is recorded in `data/manifest.json` with URL, path, bytes, SHA-256, retrieval time, status, and error (if any).
- All text I/O is UTF-8; all paths use `pathlib.Path`.
- Randomness is seeded; tests assert determinism.
- No claim without `LEDGER.md`; this phase produces measurements, not decipherment claims.
- Commit after every task.

## Review Focus

- **Malformed IVTFF lines:** a bad locus line must raise `IvtffParseError` with the line number; it must not be silently dropped.
- **Cross-alphabet comparison:** reconciling EVA with Currier/v101 must fail by default; only explicit `allow_cross_alphabet=True` may proceed.
- **Missing/failed downloads:** a missing source or failed HTTP request must be recorded as `status: "error"`; without `allow_fail=True` the fetch must exit nonzero.
- **Markup and high-ascii:** tokens containing `{}`, `[]`, `@NNN;`, `?`, `<->`, or non-ASCII bytes must preserve uncertain/illegible flags and must not crash.
- **Upstream changes:** if a file changes between fetches, the manifest hash mismatch must be detected and reported; no silent overwrite without `force=True`.

---

### Task 1: Bootstrap repository, sources config, and hash-aware fetcher

**Files:**
- Create: `.gitignore`, `README.md`, `RIGHTS.md`, `requirements.txt`, `data/sources.json`, `data/manifest.json`, `data/raw/.gitkeep`, `scripts/__init__.py`, `scripts/fetch.py`, `tests/__init__.py`, `tests/test_fetch.py`, `tests/fixtures/hello.txt`

**Interfaces:**
- `sha256_file(path: Path) -> str`
- `download(url: str, dest: Path, timeout: int = 30) -> dict[str, object]` returns keys `url`, `path`, `sha256`, `bytes`, `content_type`
- `load_manifest(path: Path) -> dict[str, object]`
- `save_manifest(path: Path, manifest: dict[str, object]) -> None`
- `upsert_entry(manifest: dict[str, object], entry: dict[str, object]) -> dict[str, object]`
- `load_sources(path: Path) -> list[dict[str, object]]`
- `fetch_sources(sources: list[dict[str, object]], raw_dir: Path, manifest_path: Path, allow_fail: bool = False, force: bool = False) -> dict[str, object]`
- `class HashMismatchError(RuntimeError)`

- [ ] **Step 1: Initialize repository and write the failing tests**

```bash
git init
```

```python
# tests/test_fetch.py
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.fetch import (
    HashMismatchError,
    download,
    fetch_sources,
    load_manifest,
    save_manifest,
    sha256_file,
    upsert_entry,
)


class FetchTests(unittest.TestCase):
    def test_sha256_file_known_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "hello.txt"
            p.write_bytes(b"hello\n")
            self.assertEqual(
                sha256_file(p),
                hashlib.sha256(b"hello\n").hexdigest(),
            )

    def test_download_file_uri(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "hello.txt"
            src.write_bytes(b"hello\n")
            dest = Path(td) / "copy.txt"
            entry = download(src.as_uri(), dest)
            self.assertEqual(entry["bytes"], 6)
            self.assertEqual(entry["sha256"], hashlib.sha256(b"hello\n").hexdigest())
            self.assertEqual(dest.read_bytes(), b"hello\n")

    def test_manifest_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "manifest.json"
            manifest = {"schema_version": "voynich-manifest/1.0", "sources": []}
            save_manifest(path, manifest)
            self.assertEqual(load_manifest(path), manifest)

    def test_upsert_entry_replaces_same_id(self):
        manifest = {"schema_version": "voynich-manifest/1.0", "sources": [{"id": "a", "sha256": "1"}]}
        manifest = upsert_entry(manifest, {"id": "a", "sha256": "2"})
        self.assertEqual(len(manifest["sources"]), 1)
        self.assertEqual(manifest["sources"][0]["sha256"], "2")

    def test_fetch_sources_records_error_when_allow_fail(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            manifest_path = td / "manifest.json"
            sources = [{"id": "missing", "url": (td / "nope.txt").as_uri(), "path": "raw/nope.txt"}]
            manifest = fetch_sources(sources, td / "raw", manifest_path, allow_fail=True)
            self.assertEqual(manifest["sources"][0]["status"], "error")
            self.assertIn("error", manifest["sources"][0])

    def test_fetch_sources_raises_without_allow_fail(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            sources = [{"id": "missing", "url": (td / "nope.txt").as_uri(), "path": "raw/nope.txt"}]
            with self.assertRaises(FileNotFoundError):
                fetch_sources(sources, td / "raw", td / "manifest.json", allow_fail=False)

    def test_hash_mismatch_detected(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "hello.txt"
            src.write_bytes(b"one")
            dest = td / "raw" / "hello.txt"
            sources = [{"id": "hello", "url": src.as_uri(), "path": "raw/hello.txt"}]
            manifest = fetch_sources(sources, td / "raw", td / "manifest.json")
            src.write_bytes(b"two")
            with self.assertRaises(HashMismatchError):
                fetch_sources(sources, td / "raw", td / "manifest.json", allow_fail=False)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_fetch -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.fetch'`.

- [ ] **Step 3: Implement `scripts/fetch.py` and config files**

Create `.gitignore`:

```
__pycache__/
*.pyc
.venv/
data/raw/
```

Create `requirements.txt`:

```
numpy==2.5.5
```

Create `data/sources.json` with these exact entries:

```json
{
  "schema_version": "voynich-sources/1.0",
  "sources": [
    {"id": "zl3b", "kind": "transcription", "url": "https://www.voynich.nu/data/ZL3b-n.txt", "path": "transcriptions/ZL3b-n.txt"},
    {"id": "it2a", "kind": "transcription", "url": "https://www.voynich.nu/data/IT2a-n.txt", "path": "transcriptions/IT2a-n.txt"},
    {"id": "rf1b", "kind": "transcription", "url": "https://www.voynich.nu/data/RF1b-er.txt", "path": "transcriptions/RF1b-er.txt"},
    {"id": "cd2a", "kind": "transcription", "url": "https://www.voynich.nu/data/CD2a-n.txt", "path": "transcriptions/CD2a-n.txt"},
    {"id": "gc2a", "kind": "transcription", "url": "https://www.voynich.nu/data/GC2a-n.txt", "path": "transcriptions/GC2a-n.txt"},
    {"id": "voynich_pdf", "kind": "image_archive", "url": "https://upload.wikimedia.org/wikipedia/commons/9/9e/Voynich_Manuscript.pdf", "path": "images/Voynich_Manuscript.pdf"},
    {"id": "yale_manifest", "kind": "metadata", "url": "https://collections.library.yale.edu/manifests/2002046", "path": "metadata/yale_2002046.json"}
  ]
}
```

Implement:
- `download`: use `urllib.request.urlopen`; create parent dirs; write to a temporary file then `os.replace`; return the entry dict. For `file://`, `content_type` may be `text/plain` or `application/octet-stream`; do not assert it in tests.
- `fetch_sources`: for each source, compute destination `raw_dir / source["path"]`. If manifest already has an entry with the same `id` and the destination exists, compare hashes; if different and `force=False`, raise `HashMismatchError` (or record error if `allow_fail=True`). Otherwise download, compute hash, and upsert with `status: "ok"`, `retrieved_at` UTC ISO-8601, `error: ""`.
- `save_manifest` writes JSON with `indent=2, sort_keys=True` and a trailing newline.
- `upsert_entry` replaces by `id`, preserving order.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_fetch -v`
Expected: `OK` (7 tests).

- [ ] **Step 5: Commit**

```bash
git add .gitignore README.md RIGHTS.md requirements.txt data/sources.json data/manifest.json data/raw/.gitkeep scripts/__init__.py scripts/fetch.py tests/__init__.py tests/test_fetch.py tests/fixtures/hello.txt
git commit -m "feat: bootstrap Voynich Lab data fetcher with hash manifest"
```

---

### Task 2: Parse IVTFF 2.0 transcription files

**Files:**
- Create: `scripts/ivtff.py`, `tests/test_ivtff.py`, `tests/fixtures/sample.ivtff`

**Interfaces:**
- `@dataclass(frozen=True) class Page: page_id: str; vars: dict[str, str]; comments: tuple[str, ...] = ()`
- `@dataclass(frozen=True) class Locus: locus_id: str; page_id: str; line_no: int; marker: str; locus_type: str; raw_text: str`
- `@dataclass(frozen=True) class Transcription: source: str; header: dict[str, str]; pages: tuple[Page, ...]; loci: tuple[Locus, ...]; warnings: tuple[str, ...] = ()`
- `class IvtffParseError(ValueError)`
- `parse_ivtff(text: str, source: str = "<memory>") -> Transcription`
- `parse_ivtff_file(path: Path) -> Transcription`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_ivtff.py
import tempfile
import unittest
from pathlib import Path

from scripts.ivtff import IvtffParseError, parse_ivtff, parse_ivtff_file

SAMPLE = """#=IVTFF Eva- 2.0 M 5
# ZL transliteration file
#
<f1r>      <! $Q=A $P=A $F=a $B=1 $I=T $L=A $H=1 $C=1 $X=V>
# page 1
# herbal
# Currier's Language A, hand 1
#
<f1r.1,@P0>       <%>fachys.ykal.ar
<f1r.2,+P0>       sory.ckhar
<f1r.3,=Pt>       dain<$>
<f1v>      <! $Q=A $P=B $F=a $B=1 $I=H $L=A $H=2 $C=1 $X=C>
# page 2
# astronomical
<f1v.1,@Lp>       ytoail
"""


class IvtffTests(unittest.TestCase):
    def test_header_and_pages(self):
        t = parse_ivtff(SAMPLE, source="sample")
        self.assertEqual(t.header["format"], "IVTFF")
        self.assertEqual(t.header["alphabet"], "Eva-")
        self.assertEqual(t.header["version"], "2.0")
        self.assertEqual(len(t.pages), 2)
        self.assertEqual(t.pages[0].page_id, "f1r")
        self.assertEqual(t.pages[0].vars["$H"], "1")
        self.assertEqual(t.pages[0].comments[0], "page 1")
        self.assertIn("herbal", t.pages[0].comments)

    def test_loci(self):
        t = parse_ivtff(SAMPLE)
        self.assertEqual(len(t.loci), 4)
        first = t.loci[0]
        self.assertEqual(first.locus_id, "f1r.1")
        self.assertEqual(first.page_id, "f1r")
        self.assertEqual(first.line_no, 1)
        self.assertEqual(first.marker, "@")
        self.assertEqual(first.locus_type, "P0")
        self.assertEqual(first.raw_text, "<%>fachys.ykal.ar")
        self.assertEqual(t.loci[3].locus_type, "Lp")

    def test_malformed_locus_raises_with_line_number(self):
        with self.assertRaises(IvtffParseError) as ctx:
            parse_ivtff("#=IVTFF Eva- 2.0 M 5\n<f1r.1> missing spec\n")
        self.assertIn("line 2", str(ctx.exception))

    def test_file_parser(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sample.ivtff"
            path.write_text(SAMPLE, encoding="utf-8")
            t = parse_ivtff_file(path)
            self.assertEqual(len(t.loci), 4)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_ivtff -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.ivtff'`.

- [ ] **Step 3: Implement `scripts/ivtff.py`**

Parsing rules:
- Header line starts `#=IVTFF`; split on whitespace into `format`, `alphabet`, `version`, and optional flags.
- Page line matches `^<([^,>]+)>\s*(.*)$` where the rest starts with `<!`; parse `$VAR=value` with `re.findall(r"\$([A-Z])=([^\s>]+)", rest)`.
- Locus line matches `^<([^>]+)>\s*(.*)$` and the id contains a comma; split into `locus_id` and `locus_spec`; `locus_spec` must match `^([@+=*])([A-Za-z0-9]+)$`, else raise `IvtffParseError(f"line {line_no}: invalid locus spec ...")`.
- `line_no` is the integer after the last dot in `locus_id`; if absent, raise.
- Comments starting `#` attach to the current page if one exists; otherwise ignore.
- Blank lines are ignored.
- Unknown lines starting with `<` raise; other unknown lines append to `warnings`.
- Preserve raw text exactly (do not strip internal markup).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_ivtff -v`
Expected: `OK` (4 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/ivtff.py tests/test_ivtff.py tests/fixtures/sample.ivtff
git commit -m "feat: parse IVTFF 2.0 pages and loci"
```

---

### Task 3: Tokenize markup, normalize tokens, emit canonical CSV

**Files:**
- Create: `scripts/normalize.py`, `tests/test_normalize.py`

**Interfaces:**
- `@dataclass(frozen=True) class Token: raw: str; text: str; uncertain: bool; illegible: bool`
- `@dataclass(frozen=True) class TokenRecord: source: str; page: str; locus: str; line_no: int; token_index: int; raw: str; normalized: str; uncertain: bool; illegible: bool; section: str; hand: str; alphabet: str`
- `tokenize_locus(raw_text: str) -> list[Token]`
- `normalize_token(raw: str) -> Token`
- `infer_section(comments: tuple[str, ...] | list[str]) -> str`
- `iter_token_records(transcription: Transcription, source: str) -> Iterator[TokenRecord]`
- `write_token_csv(records: Iterable[TokenRecord], path: Path) -> None`
- `read_token_csv(path: Path) -> list[TokenRecord]`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_normalize.py
import tempfile
import unittest
from pathlib import Path

from scripts.ivtff import parse_ivtff
from scripts.normalize import (
    Token,
    infer_section,
    iter_token_records,
    normalize_token,
    read_token_csv,
    tokenize_locus,
    write_token_csv,
)

SAMPLE = """#=IVTFF Eva- 2.0 M 5
<f1r> <! $Q=A $H=1>
# herbal
<f1r.1,@P0> <%>fachys.ykal<->sory.ckhar<$>
<f1r.2,+P0> {c'y}.o,@252;dain.?
"""


class NormalizeTests(unittest.TestCase):
    def test_tokenize_markup_and_line_break(self):
        tokens = tokenize_locus("<%>fachys.ykal<->sory.ckhar<$>")
        self.assertEqual([t.text for t in tokens], ["fachys", "ykal", "sory", "ckhar"])
        self.assertFalse(any(t.uncertain or t.illegible for t in tokens))

    def test_uncertain_and_illegible_flags(self):
        tokens = tokenize_locus("{c'y}.o,@252;dain.?")
        self.assertEqual(tokens[0].text, "c'y")
        self.assertTrue(tokens[0].uncertain)
        self.assertEqual(tokens[1].text, "o")
        self.assertTrue(tokens[1].uncertain)
        self.assertTrue(tokens[2].illegible)
        self.assertTrue(tokens[3].illegible)

    def test_high_ascii_preserved(self):
        tokens = tokenize_locus("daiin.\u00e9")
        self.assertEqual(tokens[1].text, "\u00e9")

    def test_infer_section(self):
        self.assertEqual(infer_section(["page 1", "herbal"]), "herbal")
        self.assertEqual(infer_section(["astronomical"]), "astronomical")
        self.assertEqual(infer_section(["unknown"]), "")

    def test_iter_and_csv_roundtrip(self):
        t = parse_ivtff(SAMPLE, source="sample")
        records = list(iter_token_records(t, "sample"))
        self.assertTrue(records)
        self.assertEqual(records[0].section, "herbal")
        self.assertEqual(records[0].hand, "1")
        self.assertEqual(records[0].alphabet, "Eva-")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "tokens.csv"
            write_token_csv(records, path)
            back = read_token_csv(path)
            self.assertEqual([r.normalized for r in back], [r.normalized for r in records])
            self.assertEqual([r.uncertain for r in back], [r.uncertain for r in records])
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_normalize -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.normalize'`.

- [ ] **Step 3: Implement `scripts/normalize.py`**

Rules:
- Replace `<->` with `.`; remove `<%>` and `<$>`; remove `<...>` tags.
- `@\d+;` becomes `?` with `illegible=True`.
- `{...}` becomes inner text with `uncertain=True`.
- `[...]` becomes inner text with `uncertain=True`.
- `?` stays `?` with `illegible=True`.
- `!` is treated as uncertain and removed.
- Split on `.` and `,`; a `,` separator sets `uncertain=True` for the token after it.
- Strip whitespace; drop empty tokens.
- `normalized = text.casefold()`.
- `infer_section` lowercases comments and returns the first of `herbal`, `astronomical`, `biological`, `cosmological`, `pharmaceutical`, `recipes` found; else `""`.
- CSV columns: `source,page,locus,line_no,token_index,raw,normalized,uncertain,illegible,section,hand,alphabet`; booleans as `1`/`0`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_normalize -v`
Expected: `OK` (5 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/normalize.py tests/test_normalize.py
git commit -m "feat: tokenize IVTFF markup and write canonical token CSV"
```

---

### Task 4: Reconcile transcriptions with Levenshtein distance

**Files:**
- Create: `scripts/reconcile.py`, `tests/test_reconcile.py`

**Interfaces:**
- `levenshtein(a: Sequence[str], b: Sequence[str]) -> int`
- `compare_token_lists(primary: Sequence[str], replication: Sequence[str]) -> dict[str, float | int]`
- `reconcile_records(primary: Sequence[TokenRecord], replication: Sequence[TokenRecord], allow_cross_alphabet: bool = False) -> dict[str, object]`
- `write_reconciliation_json(report: dict[str, object], path: Path) -> None`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_reconcile.py
import tempfile
import unittest
from pathlib import Path

from scripts.normalize import TokenRecord
from scripts.reconcile import (
    compare_token_lists,
    levenshtein,
    reconcile_records,
    write_reconciliation_json,
)


def rec(page, locus, idx, text, alphabet="Eva-"):
    return TokenRecord(
        source="s", page=page, locus=locus, line_no=1, token_index=idx,
        raw=text, normalized=text, uncertain=False, illegible=False,
        section="", hand="1", alphabet=alphabet,
    )


class ReconcileTests(unittest.TestCase):
    def test_levenshtein(self):
        self.assertEqual(levenshtein(["a", "b"], ["a", "b"]), 0)
        self.assertEqual(levenshtein(["a", "b"], ["a", "c"]), 1)
        self.assertEqual(levenshtein(["a", "b"], ["a", "b", "c"]), 1)

    def test_compare_token_lists(self):
        r = compare_token_lists(["a", "b"], ["a", "c"])
        self.assertEqual(r["edit_distance"], 1)
        self.assertAlmostEqual(r["exact_match_rate"], 0.5)
        self.assertAlmostEqual(r["normalized_edit_distance"], 0.5)

    def test_cross_alphabet_guard(self):
        p = [rec("f1r", "f1r.1", 0, "a", "Eva-")]
        q = [rec("f1r", "f1r.1", 0, "A", "Curr")]
        with self.assertRaises(ValueError):
            reconcile_records(p, q)
        report = reconcile_records(p, q, allow_cross_alphabet=True)
        self.assertEqual(report["n_loci"], 1)

    def test_grouping_and_json(self):
        p = [rec("f1r", "f1r.1", 0, "a"), rec("f1r", "f1r.1", 1, "b")]
        q = [rec("f1r", "f1r.1", 0, "a"), rec("f1r", "f1r.1", 1, "c")]
        report = reconcile_records(p, q)
        self.assertEqual(report["n_loci"], 1)
        self.assertEqual(report["n_tokens_primary"], 2)
        self.assertEqual(report["unstable_loci"], 1)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "rec.json"
            write_reconciliation_json(report, path)
            self.assertTrue(path.exists())
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_reconcile -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.reconcile'`.

- [ ] **Step 3: Implement `scripts/reconcile.py`**

Rules:
- `levenshtein` uses dynamic programming over sequences of strings.
- `compare_token_lists`: `distance = levenshtein(p, r)`, `max_len = max(len(p), len(r))`, `normalized = distance / max_len if max_len else 0.0`, `exact_match_rate = 1.0 - normalized`.
- `reconcile_records`: check `alphabet` equality; if not equal and not `allow_cross_alphabet`, raise `ValueError`. Group by `(page, locus)`, sort by `token_index`. Sum distances; count unstable loci. Return keys: `primary_source`, `replication_source`, `n_loci`, `n_tokens_primary`, `n_tokens_replication`, `total_edit_distance`, `normalized_edit_distance`, `exact_match_rate`, `unstable_loci`, `per_page` (dict), `per_locus` (list of dicts with `page`, `locus`, `distance`, `max_len`).
- `write_reconciliation_json` uses `json.dump(..., indent=2, sort_keys=True)` and trailing newline.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_reconcile -v`
Expected: `OK` (4 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/reconcile.py tests/test_reconcile.py
git commit -m "feat: reconcile transcriptions with edit distance"
```

---

### Task 5: Descriptive baseline statistics

**Files:**
- Create: `scripts/stats.py`, `tests/test_stats.py`

**Interfaces:**
- `shannon_entropy(counts: Mapping[str, int]) -> float`
- `index_of_coincidence(text: str) -> float`
- `zipf_slope(counts: Mapping[str, int]) -> float`
- `word_length_histogram(tokens: Iterable[str]) -> dict[int, int]`
- `glyph_position_counts(tokens: Iterable[str]) -> dict[str, dict[str, int]]`
- `baseline_report(records: Sequence[TokenRecord]) -> dict[str, object]`
- `write_baseline_json(report: dict[str, object], path: Path) -> None`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_stats.py
import math
import tempfile
import unittest
from pathlib import Path

from scripts.normalize import TokenRecord
from scripts.stats import (
    baseline_report,
    glyph_position_counts,
    index_of_coincidence,
    shannon_entropy,
    word_length_histogram,
    write_baseline_json,
    zipf_slope,
)


def rec(text, section="herbal", hand="1"):
    return TokenRecord(
        source="s", page="f1r", locus="f1r.1", line_no=1, token_index=0,
        raw=text, normalized=text, uncertain=False, illegible=False,
        section=section, hand=hand, alphabet="Eva-",
    )


class StatsTests(unittest.TestCase):
    def test_entropy(self):
        self.assertAlmostEqual(shannon_entropy({"a": 1, "b": 1, "c": 1, "d": 1}), 2.0)
        self.assertEqual(shannon_entropy({"a": 4}), 0.0)

    def test_index_of_coincidence(self):
        self.assertAlmostEqual(index_of_coincidence("ABAB"), 1.0 / 3.0)

    def test_zipf_slope(self):
        self.assertLess(zipf_slope({"a": 4, "b": 2, "c": 1}), 0.0)

    def test_word_length_histogram(self):
        self.assertEqual(word_length_histogram(["a", "bb", "cc"]), {1: 1, 2: 2})

    def test_glyph_positions(self):
        pos = glyph_position_counts(["abc"])
        self.assertEqual(pos["a"]["first"], 1)
        self.assertEqual(pos["b"]["middle"], 1)
        self.assertEqual(pos["c"]["last"], 1)

    def test_baseline_report_and_json(self):
        report = baseline_report([rec("abc"), rec("abd", section="astronomical", hand="2")])
        self.assertIn("glyph_counts", report)
        self.assertIn("word_counts", report)
        self.assertIn("section_counts", report)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "baseline.json"
            write_baseline_json(report, path)
            self.assertTrue(path.exists())
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_stats -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.stats'`.

- [ ] **Step 3: Implement `scripts/stats.py`**

Rules:
- `shannon_entropy` uses base-2 logs over counts; return 0.0 for empty or single symbol.
- `index_of_coincidence` uses character counts: `sum(n*(n-1)) / (N*(N-1))`, 0.0 if `N < 2`.
- `zipf_slope` sorts counts descending, uses ranks 1..k and log10 frequency; least-squares slope; return 0.0 if fewer than 2 nonzero counts.
- `word_length_histogram` counts `len(token)`.
- `glyph_position_counts` returns `{glyph: {"first": n, "middle": n, "last": n}}`; single-character tokens count as both first and last.
- `baseline_report` includes `n_tokens`, `n_types`, `glyph_counts`, `word_counts`, `word_length_histogram`, `entropy_glyph`, `entropy_word`, `index_of_coincidence`, `zipf_slope`, `section_counts`, `hand_counts`, `top_words` (top 20).
- Use plain dicts/lists so JSON serialization is trivial.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_stats -v`
Expected: `OK` (6 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/stats.py tests/test_stats.py
git commit -m "feat: add descriptive Voynich baseline statistics"
```

---

### Task 6: Null models and generator approximations

**Files:**
- Create: `scripts/nulls.py`, `tests/test_nulls.py`

**Interfaces:**
- `shuffle_words(tokens: Sequence[str], seed: int) -> list[str]`
- `shuffle_glyphs_within_words(tokens: Sequence[str], seed: int) -> list[str]`
- `unigram_random(tokens: Sequence[str], seed: int, n: int | None = None) -> list[str]`
- `bigram_markov(tokens: Sequence[str], seed: int, n: int | None = None) -> list[str]`
- `self_citation(tokens: Sequence[str], seed: int, copy_prob: float = 0.7, mutate_prob: float = 0.2) -> list[str]`
- `grille_generate(tokens: Sequence[str], seed: int, n: int | None = None) -> list[str]`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_nulls.py
import unittest

from scripts.nulls import (
    bigram_markov,
    grille_generate,
    self_citation,
    shuffle_glyphs_within_words,
    shuffle_words,
    unigram_random,
)


TOKENS = ["daiin", "chol", "shol", "qokaiin", "otol", "daiin", "chol", "shol"]


class NullTests(unittest.TestCase):
    def test_shuffle_words_is_permutation_and_deterministic(self):
        a = shuffle_words(TOKENS, seed=1)
        b = shuffle_words(TOKENS, seed=1)
        c = shuffle_words(TOKENS, seed=2)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertEqual(sorted(a), sorted(TOKENS))

    def test_shuffle_glyphs_preserves_lengths(self):
        out = shuffle_glyphs_within_words(TOKENS, seed=1)
        self.assertEqual([len(x) for x in out], [len(x) for x in TOKENS])

    def test_unigram_membership(self):
        out = unigram_random(TOKENS, seed=1, n=20)
        self.assertEqual(len(out), 20)
        self.assertTrue(set(out).issubset(set(TOKENS)))

    def test_bigram_and_self_citation_lengths(self):
        self.assertEqual(len(bigram_markov(TOKENS, seed=1, n=20)), 20)
        out = self_citation(TOKENS, seed=1)
        self.assertEqual(len(out), len(TOKENS))

    def test_grille_length(self):
        self.assertEqual(len(grille_generate(TOKENS, seed=1, n=20)), 20)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_nulls -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.nulls'`.

- [ ] **Step 3: Implement `scripts/nulls.py`**

Rules:
- Use `random.Random(seed)`; never global random.
- `shuffle_words`: copy and shuffle.
- `shuffle_glyphs_within_words`: shuffle characters within each word, preserving length.
- `unigram_random`: `rng.choices` weighted by token frequency; `n` defaults to `len(tokens)`.
- `bigram_markov`: build bigram counts over token sequence; start from a random token; sample next by counts, fallback to unigram; `n` defaults to `len(tokens)`.
- `self_citation`: approximate Timm–Schinner; for each position, copy previous token with `copy_prob`; with `mutate_prob` mutate one character; otherwise sample unigram. Docstring must say "approximation for null comparison, not exact replication".
- `grille_generate`: approximate Rugg-style; build a repeated grid of tokens, select a pseudo-random column per row and concatenate a syllable from each selected token; docstring must say "approximation, not exact replication". The test only checks length.
- All functions return `list[str]`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_nulls -v`
Expected: `OK` (5 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/nulls.py tests/test_nulls.py
git commit -m "feat: add null models and generator approximations"
```

---

### Task 7: Markdown report and SVG figure

**Files:**
- Create: `scripts/report.py`, `tests/test_report.py`

**Interfaces:**
- `render_baseline_markdown(report: dict[str, object]) -> str`
- `render_zipf_svg(counts: Mapping[str, int], width: int = 640, height: int = 400) -> str`
- `write_baseline_report(report: dict[str, object], markdown_path: Path, svg_path: Path) -> None`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_report.py
import tempfile
import unittest
from pathlib import Path

from scripts.report import (
    render_baseline_markdown,
    render_zipf_svg,
    write_baseline_report,
)


class ReportTests(unittest.TestCase):
    def test_markdown_contains_key_values(self):
        report = {
            "n_tokens": 3,
            "n_types": 2,
            "entropy_glyph": 1.5,
            "entropy_word": 0.9,
            "index_of_coincidence": 0.07,
            "zipf_slope": -1.2,
            "top_words": [["daiin", 2]],
            "section_counts": {"herbal": 3},
            "hand_counts": {"1": 3},
        }
        text = render_baseline_markdown(report)
        self.assertIn("# Voynich baseline", text)
        self.assertIn("3", text)
        self.assertIn("daiin", text)

    def test_svg_contains_polyline(self):
        svg = render_zipf_svg({"a": 4, "b": 2, "c": 1})
        self.assertIn("<svg", svg)
        self.assertIn("<polyline", svg)

    def test_write_files(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            report = {"n_tokens": 1, "n_types": 1, "entropy_glyph": 0.0,
                      "entropy_word": 0.0, "index_of_coincidence": 0.0,
                      "zipf_slope": 0.0, "top_words": [], "section_counts": {},
                      "hand_counts": {}}
            write_baseline_report(report, td / "baseline.md", td / "zipf.svg")
            self.assertTrue((td / "baseline.md").exists())
            self.assertTrue((td / "zipf.svg").exists())
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_report -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.report'`.

- [ ] **Step 3: Implement `scripts/report.py`**

Rules:
- Markdown starts with `# Voynich baseline`, includes a table of key metrics, top words, section counts, hand counts.
- `render_zipf_svg` computes log10 ranks and frequencies, maps to SVG coordinates, returns a string with `<svg>`, `<polyline points="...">`, and axis labels. Handle fewer than 2 points by returning an SVG with a message.
- `write_baseline_report` writes both files UTF-8 and creates parent dirs.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_report -v`
Expected: `OK` (3 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/report.py tests/test_report.py
git commit -m "feat: render baseline report and Zipf SVG"
```

---

### Task 8: End-to-end Phase 1 pipeline

**Files:**
- Create: `scripts/pipeline.py`, `tests/test_pipeline.py`, `tests/fixtures/phase1/ZL3b-n.txt`, `tests/fixtures/phase1/IT2a-n.txt`, `tests/fixtures/phase1/RF1b-er.txt`, `Makefile`
- Modify: `README.md`

**Interfaces:**
- `run_phase1(primary_path: Path, replication_paths: Sequence[Path], out_dir: Path) -> dict[str, object]`
- `main(argv: Sequence[str] | None = None) -> int`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_pipeline.py
import tempfile
import unittest
from pathlib import Path

from scripts.pipeline import run_phase1

FIX = Path(__file__).parent / "fixtures" / "phase1"


class PipelineTests(unittest.TestCase):
    def test_phase1_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            report = run_phase1(
                FIX / "ZL3b-n.txt",
                [FIX / "IT2a-n.txt", FIX / "RF1b-er.txt"],
                out,
            )
            self.assertIn("baseline", report)
            self.assertTrue((out / "tokens.csv").exists())
            self.assertTrue((out / "baseline.json").exists())
            self.assertTrue((out / "baseline.md").exists())
            self.assertTrue((out / "zipf.svg").exists())
            self.assertTrue((out / "reconciliation_IT2a-n.json").exists())
            self.assertTrue((out / "reconciliation_RF1b-er.json").exists())
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_pipeline -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.pipeline'`.

- [ ] **Step 3: Create fixtures and implement pipeline**

Fixtures: copy a small valid IVTFF sample into each of the three files, with at least two pages and three loci. Use the same page/locus structure but vary one token so reconciliation is non-trivial.

`run_phase1`:
1. Parse primary; tokenize to records; write `tokens.csv`.
2. For each replication path: parse, tokenize, reconcile against primary; write `reconciliation_<stem>.json`.
3. Compute `baseline_report` on primary records; write `baseline.json`.
4. Render markdown/SVG; write `baseline.md`, `zipf.svg`.
5. Return `{"baseline": baseline, "reconciliations": {...}}`.

`main` parses `--primary`, repeated `--replication`, `--out`; returns 0 on success, 1 on error.

Create `Makefile`:

```make
.PHONY: test fetch phase1 clean

test:
	python3 -m unittest discover -s tests -v

fetch:
	python3 -m scripts.fetch --sources data/sources.json --raw-dir data/raw --manifest data/manifest.json

phase1:
	python3 -m scripts.pipeline \
		--primary data/raw/transcriptions/ZL3b-n.txt \
		--replication data/raw/transcriptions/IT2a-n.txt \
		--replication data/raw/transcriptions/RF1b-er.txt \
		--out data/processed

clean:
	rm -rf data/processed reports/figures
```

Update `README.md` with the Phase 1 commands and the note that raw data is gitignored.

- [ ] **Step 4: Run all tests**

Run: `python3 -m unittest discover -s tests -v`
Expected: `OK` (all tests from Tasks 1–8).

- [ ] **Step 5: Commit**

```bash
git add scripts/pipeline.py tests/test_pipeline.py tests/fixtures/phase1 Makefile README.md
git commit -m "feat: add end-to-end Phase 1 pipeline"
```

---

## Phase Boundary

This plan implements **P0–P2** only: data freeze, transcription reconciliation, descriptive baseline, and null models. It does **not** implement P3–P5 (pre-registered hypothesis tests, candidate decipherment falsification, final report). Those require a separate plan after Phase 1 is green, because the hypothesis tests depend on the exact processed tables and reconciliation flags produced here.

## Self-Review

- **Spec coverage:** P0 is covered by Task 1 (sources/manifest) and Task 2–3 (transcriptions). P1 is covered by Task 4. P2 is covered by Tasks 5–7. P3–P5 are explicitly out of scope for this plan.
- **Step scan:** every task has a failing test, a run-fail step, an implementation step with exact signatures, a run-pass step, and a commit.
- **Type consistency:** `TokenRecord` fields are used consistently across Tasks 3–8; `alphabet` is added in Task 3 and checked in Task 4; `baseline_report` keys used in Task 7 match Task 5.
- **Review Focus:** malformed IVTFF (Task 2), cross-alphabet (Task 4), missing/failed downloads (Task 1), markup/high-ascii (Task 3), hash mismatch (Task 1).
- **Proportion:** the plan specifies interfaces and tests; implementation bodies are left to the builder except for data rules and exact config values.
