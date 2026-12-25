> **Status: Superseded** by `2026-12-17-voynich-lab-phase1.md` and `2026-12-18-voynich-lab-phase2.md` (v0.2.0).

# Voynich Lab — Implementation Plan

- **Date:** 2026-12-18
- **Design doc:** `docs/superpowers/specs/2026-12-17-voynich-lab-design.md`
- **Status:** Draft for execution
- **Scope:** P0–P3 and P5; P4 only if a candidate emerges. No UI, web app, video, or LLM oracle.

---

## 1. Decisions on the seven open questions

These are the assumptions the plan is built on. Each is recorded here so the final report can state it explicitly.

| # | Question | Decision | Consequence |
|---|---|---|---|
| 1 | Exploratory/confirmatory boundary | Freeze the 20% folio holdout in P0, before any token-level analysis. P2 runs on the 80% development set only. The holdout is opened only in P3, after `HYPOTHESES.md` is frozen. | The split is created from page metadata, not from token content. Every P2 script filters to dev folios. P2 results are labelled exploratory; P3 results are the only confirmatory results. |
| 2 | Who freezes `HYPOTHESES.md` | The builder writes it after P2, commits it, and writes `HYPOTHESES.lock` (SHA-256 + UTC timestamp). A human review gate is included before P3. If the gate is skipped, the ledger marks the result `self-certified`. | `make freeze-hypotheses` and `make test-hypotheses` enforce the lock. The plan has a hard checkpoint after P2. |
| 3 | Fidelity to published tests | Use literature-standard operationalisations where a canonical test exists (Montemurro–Zanette, IC/frequency, Timm–Schinner, etc.). Where a paper is underspecified or infeasible on this device, implement a documented approximation and label it. H01–H07 are active; H08 is deferred. | P3 tests are traceable to the cited literature; every deviation is logged in `HYPOTHESES.md`. |
| 4 | Known-language controls | Use period- and genre-matched public-domain texts where available; run sensitivity analyses with and without vocalisation/diacritics; record edition, source, and licence. | `data/sources.json` includes control URLs; `scripts/controls.py` normalises and tokenises them. Mismatches are reported as limitations. |
| 5 | H08 scope | Defer H08 as “pre-registered, not tested in this phase”. Seven text hypotheses (H01–H07) satisfy the ≥6 requirement. Images are still downloaded and mapped for provenance and future work. | No image pipeline or manual illustration annotation in this phase. H08 is marked `deferred` in the ledger with the reason and what would be needed. |
| 6 | Language | English is the canonical language for `HYPOTHESES.md`, `LEDGER.md`, and `reports/final.md`. Provide a Vietnamese executive summary (`reports/final.vi.md`) and a Vietnamese quickstart section in `README.md`. | Translation is limited to the summary and README; figure labels are English. This matches the hub’s English + `.vi.md` pattern without doubling all prose. |
| 7 | Runtime | `make repro-fast` targets ≤10 minutes (1,000 permutations, dev set). `make repro` targets ≤2 hours, with an overnight hard cap. Confirmatory tests always use ≥10,000 permutations. | Parsed data and null distributions are cached; NumPy vectorisation is used; nulls are shared where statistically valid. Confirmatory permutation counts are never reduced. |

### What remains a builder decision

The design doc’s §11 items stay with the builder: exact IVTFF tags and high-ascii handling, image-to-folio spot checks, per-hypothesis numeric thresholds (fixed in `HYPOTHESES.md` after dev-only calibration), public-repo choice, external reviewer choice, and whether to add `matplotlib`/`scikit-learn`. The plan below only fixes the decisions that affect scope, validity, and deliverables.

---

## 2. Definition of done

| Design goal | Artifact | Verification |
|---|---|---|
| G0 Data snapshot with manifest | `data/manifest.json`, `data/raw/`, `RIGHTS.md` | `make verify` re-hashes every file and compares to the manifest. |
| G1 IVTFF parser | `scripts/parse_ivtff.py`, `data/processed/*.tsv` | Parser unit tests; locus/word counts validated per page. |
| G2 Cross-transcription reconciliation | `scripts/reconcile.py`, `data/processed/reconciliation.json`, `reports/reconciliation.md` | ZL3b vs IT2a vs RF1b agreement tables; unstable tokens flagged. |
| G3 Descriptive baseline | `scripts/stats.py`, `data/processed/stats.json`, `reports/figures/` | Baseline computed on dev folios only; holdout guard passes. |
| G4 Null models and controls | `scripts/nulls.py`, `scripts/controls.py`, `data/processed/nulls/` | ≥3 null models plus five known-language controls; distributions stored. |
| G5 Pre-registered hypotheses | `HYPOTHESES.md`, `HYPOTHESES.lock`, `data/processed/hypotheses_results.json` | ≥6 hypotheses tested; lock verified before running. |
| G6 Report with effect sizes, CIs, FDR | `reports/final.md`, `LEDGER.md` | Every claim links to an artifact, split, seed, and hash. |
| G7 Repro package | `Makefile`, `requirements.txt`, `environment.json`, `reproduce.sh` | `make repro` runs from raw data to report. |
| G8 Candidate falsification | `docs/FALSIFICATION.md`, `scripts/falsify.py` | Only triggered if a candidate exists; otherwise recorded as not triggered. |

### Milestones

| Milestone | Content | Gate |
|---|---|---|
| M0 | P0 complete: manifest, split frozen, images/transcriptions hashed | `make fetch && make verify` passes |
| M1 | P1 complete: parser and reconciliation report | ZL3b/IT2a/RF1b reconciled |
| M2 | P2 complete: baseline, nulls, controls on dev | Holdout guard passes |
| M3 | `HYPOTHESES.md` frozen and reviewed | `make freeze-hypotheses` passes; human gate recorded |
| M4 | P3 complete: confirmatory tests and ledger | ≥6 hypotheses tested |
| M5 | P5 complete: report and one-command repro | `make repro` passes |
| M6 | P4 conditional: candidate falsification | Only if a candidate exists |

---

## 3. Repository layout

```text
voynich-lab/
  README.md
  RIGHTS.md
  HYPOTHESES.md
  HYPOTHESES.lock
  LEDGER.md
  Makefile
  requirements.txt
  environment.json
  reproduce.sh
  data/
    sources.json           # input list: URL, expected hash, licence, notes
    manifest.json          # output: URL, date, bytes, SHA-256, status, licence
    raw/                   # gitignored: transcriptions, images, controls
    processed/             # TSV/JSON tables
    cache/                 # gitignored: parsed data, null distributions
  scripts/
    fetch.py
    verify.py
    split.py
    parse_ivtff.py
    reconcile.py
    stats.py
    nulls.py
    controls.py
    hypotheses.py
    freeze_hypotheses.py
    report.py
    falsify.py
  reports/
    figures/
    reconciliation.md
    baseline.md
    hypotheses.md
    final.md
    final.vi.md
  tests/
    test_parser.py
    test_reconcile.py
    test_stats.py
    test_nulls.py
    test_split.py
    test_manifest.py
    test_hypotheses.py
  docs/
    FALSIFICATION.md
    superpowers/specs/2026-12-17-voynich-lab-design.md
    superpowers/plans/2026-12-18-voynich-lab-implementation.md
```

- `data/raw/` and `data/cache/` are gitignored.
- `data/manifest.json`, `data/sources.json`, `HYPOTHESES.lock`, and processed tables are tracked.
- No script hard-codes an absolute path; all paths are relative to the repo root.

---

## 4. Phase P0 — Data freeze

### 4.1 Sources

| Source | URL | Handling |
|---|---|---|
| Yale IIIF manifest | `https://collections.library.yale.edu/manifests/2002046` | Attempt; record HTTP 403 if it persists; do not block. This remains the canonical metadata source. |
| Wikimedia Commons PDF | `File:Voynich_Manuscript.pdf` (209 pages, ~56 MB, public domain) | Download; extract page images or use as fallback. |
| Wikimedia Commons JPGs | `Category:Voynich_manuscript` (224 files) | Query the Wikimedia API for URLs, sizes, and licence metadata; download medium-resolution thumbnails for analysis and full-resolution only for spot checks. |
| Voynich.nu transcriptions | `ZL3b-n.txt`, `IT2a-n.txt`, `RF1b-er.txt`, `CD2a-n.txt`, `GC2a-n.txt`, `FG2a-n.txt`, `VT0e-n.txt` | Download all seven; record version/date/licence. |
| Voynich.nu README | `000_README.txt` | Download; use for provenance and version notes. |
| IVTFF spec | `IVTFF_format.pdf` | Download; use for parser implementation. |
| Known-language controls | Public-domain editions of Latin, Italian, German, Hebrew, Arabic texts | Select period/genre-matched texts where possible; record edition, source, licence. |
| Bibliography | D’Imperio 1978; Tiltman 1967; Currier 1976; Zandbergen; Montemurro & Zanette 2013; Timm & Schinner 2019; Hauer & Kondrak 2016; Rugg 2004; reviews | Store metadata and links only; no copyrighted PDFs in the repo. |

### 4.2 Scripts

**`scripts/fetch.py`**
- Read `data/sources.json`.
- Use `urllib.request` with a descriptive User-Agent, 60-second timeout, and three retries with exponential backoff.
- Write to a temporary `.part` file, then atomically rename.
- Compute SHA-256, byte count, content type, HTTP status, final URL, and UTC retrieval time.
- Write `data/manifest.json`; validate against a JSON Schema with `jsonschema`.
- On HTTP 403 from Yale, record `status: 403` and continue.
- Support `--only <id>` and `--update` (refuse to overwrite an existing raw file unless `--update` is given).

**`scripts/verify.py`**
- Re-hash every file listed in `data/manifest.json`.
- Compare bytes and SHA-256; exit non-zero on any mismatch.
- Verify `split.json` and `HYPOTHESES.lock` hashes.

**`scripts/split.py`**
- Parse only page headers from ZL3b to obtain the folio list, section tags, and Currier hand tags. Do not read token content.
- Group folios by `(section, hand_c)`.
- Select 20% of folios per group with a fixed seed (`20261217`), ensuring at least one holdout in groups of five or more; assign small groups deterministically to approximate 20%.
- Write `data/processed/split.json`:
  ```json
  {
    "seed": 20261217,
    "unit": "folio",
    "holdout_fraction": 0.2,
    "dev": ["f1", "f2", "..."],
    "holdout": ["f3", "..."],
    "strata": {"herbal|A": {"dev": 10, "holdout": 3}},
    "sha256": "..."
  }
  ```
- Write `data/processed/split.lock` with the SHA-256 and UTC timestamp.

### 4.3 Manifest schema

```json
{
  "snapshot": "voynich-v0",
  "created_utc": "2026-12-18T00:00:00Z",
  "sources": [
    {
      "id": "zl3b",
      "url": "https://www.voynich.nu/data/ZL3b-n.txt",
      "final_url": "https://www.voynich.nu/data/ZL3b-n.txt",
      "path": "data/raw/transcriptions/ZL3b-n.txt",
      "sha256": "...",
      "bytes": 411671,
      "content_type": "text/plain",
      "http_status": 200,
      "retrieved_utc": "...",
      "license": "...",
      "notes": "..."
    }
  ]
}
```

### 4.4 Exit criteria

- `data/manifest.json` validates and contains all downloaded sources.
- At least three transcriptions, the README, and the IVTFF spec are present.
- At least one image source is present.
- `split.json` is frozen and hashed.
- `make verify` passes.

---

## 5. Phase P1 — Parser and reconciliation

### 5.1 IVTFF parser

**`scripts/parse_ivtff.py`** implements IVTFF 2.0 per the spec. Required features:

- Comment and header lines beginning with `#`.
- Page headers (`<f1r>`, etc.) with tags such as `$P`, `$H`, `$C`, `$I`, `$Q`.
- Locus lines and locus types.
- Inline text tags and comments.
- EVA alphabet, including high-ascii extensions; map high-ascii bytes to named glyphs via `data/glyphs.json`.
- Word separators: `.` for word breaks, `,` for uncertain spaces, `-` for line breaks, and the other IVTFF separators.
- Unreadable or uncertain glyphs; record them in `flags`.

Output columns:

```text
transcription  page  folio  side  section  hand_h  hand_c
line_id  word_id  token_raw  token_norm  locus_type  paragraph_id  flags
```

`flags` is a bitmask or a compact string for: uncertain space, unreadable glyph, inline tag, high-ascii, editorial insertion, and line-break join.

Validation:
- Total loci and words per page match the source file’s own counts.
- No duplicate `(transcription, page, line_id, word_id)` keys.
- Every page has a section/hand value or `unknown`.
- ZL3b should be close to the documented 5,389 loci; investigate discrepancies rather than forcing a match.

### 5.2 Reconciliation

**`scripts/reconcile.py`** compares ZL3b (primary), IT2a, and RF1b (replications).

- Align by `(page, line_id, word_id)`; when line IDs disagree, align lines per page with `difflib.SequenceMatcher`, then align words within aligned lines.
- Metrics:
  - exact token agreement rate after normalisation;
  - normalised edit distance (Levenshtein distance divided by the longer token);
  - word-boundary disagreement (split/merge events);
  - missing/extra loci.
- Flag any token with disagreement across the three files as unstable.
- Output `data/processed/reconciliation.json` and `reports/reconciliation.md` with per-page, per-section, and per-hand summaries.

### 5.3 Exit criteria

- Parser runs on all seven transcriptions.
- ZL3b, IT2a, and RF1b are reconciled.
- `reports/reconciliation.md` identifies the least reliable pages and token classes.
- `data/processed/zl3b.tsv`, `it2a.tsv`, and `rf1b.tsv` are generated.

---

## 6. Phase P2 — Descriptive baseline and null models (dev only)

### 6.1 Features

Computed on the 80% dev folios only:

- Glyph frequency (full distribution and top-k).
- Word frequency, hapax rate, and Zipf slope (log–log regression).
- Word-length distribution.
- Entropy: glyph unigram, word unigram, conditional glyph entropy, conditional word entropy.
- Index of coincidence (glyph and word).
- Positional glyph constraints: initial, medial, final.
- Line-initial versus line-medial distributions.
- Currier A/B and section/hand differences.
- Repetition/self-citation statistics for H06.
- Word co-occurrence network statistics for H01.
- Page-level topic features for H07.

### 6.2 Null models

Implement at least:

1. **Word shuffle** across the text, preserving word frequencies and lengths; run both globally and within pages.
2. **Glyph shuffle** within each word, preserving word lengths.
3. **Unigram-matched random text**.
4. **Bigram-matched random text** fitted on dev.
5. **Timm–Schinner self-citation generator**; document parameters and any approximation.
6. **Rugg-style grille generator**; document the syllable table and any approximation.

For each null, compute the same feature set through a shared `features.py` module so observed and null statistics are directly comparable.

### 6.3 Known-language controls

- Latin: closest available period-matched public-domain prose (15th-century where possible; otherwise document the mismatch).
- Italian: 14th–15th-century Tuscan prose.
- German: 15th–16th-century prose.
- Hebrew: public-domain Hebrew text; run both unvocalised and vocalised variants.
- Arabic: public-domain Arabic text; run both unvocalised and vocalised variants.

Tokenise controls by whitespace, with minimal orthographic normalisation. Match token counts approximately. Record every edition, URL, and licence in `data/sources.json` and `RIGHTS.md`.

### 6.4 Statistics

- Effect sizes: Cohen’s d for continuous features; KL/JS divergence for distributions; AUC where a classifier is used.
- Bootstrap 95% CIs: resample folios (not tokens) 2,000 times.
- Permutation tests: ≥1,000 for fast runs, ≥10,000 for the final run; report the full null distribution, not only the p-value.
- Multiple comparisons: Benjamini–Hochberg within each hypothesis family; report raw and adjusted p-values.

### 6.5 Outputs

- `data/processed/stats.json`
- `data/processed/nulls/`
- `reports/figures/`
- `reports/baseline.md`

### 6.6 Holdout guard

Every P2 script must load `split.json` and assert that no holdout folio appears in its input. A failed assertion aborts the run. This is tested in `tests/test_split.py`.

### 6.7 Exit criteria

- Baseline, null distributions, and controls are complete on dev.
- Figures are generated.
- The holdout guard passes.
- `reports/baseline.md` states which features separate Voynich from nulls/controls on dev and which do not.

---

## 7. Phase P3 — Pre-registration and confirmatory tests

### 7.1 `HYPOTHESES.md`

Write after P2, before opening the holdout. For each active hypothesis (H01–H07), record:

- ID and statement.
- Prediction.
- Metric and threshold, calibrated on dev only.
- Split: the frozen 20% holdout.
- Test procedure and null model.
- Primary and replication transcriptions.
- Decision rule: `supported`, `rejected`, `inconclusive`, or `unstable`.
- Date and commit hash.

H08 is listed as `deferred`, with the reason (requires labelled illustrations) and what would be needed to test it.

A machine-readable `HYPOTHESES.json` mirrors the Markdown for execution and schema validation.

### 7.2 Default test procedures

| ID | Hypothesis | Metric | Null / comparison | Default decision rule |
|---|---|---|---|---|
| H01 | Natural language, not cipher/hoax | Co-occurrence network modularity; long-range mutual information | Degree-preserving graph rewiring; shuffled text | Supported if observed exceeds the 95th percentile of the null and effect size exceeds the pre-registered threshold on holdout and at least one replication. |
| H02 | Monoalphabetic substitution | Index of coincidence; unigram frequency profile | Random glyph permutation preserving word lengths | Reject if the observed IC/profile falls outside the 95% interval of the substitution null. |
| H03 | Polyalphabetic/homophonic | Periodicity, entropy, symbol inventory | Periodicity/entropy nulls | Likely inconclusive without a key or crib; pre-register a descriptive decision rule. |
| H04 | Latin/Italian abbreviation | Expansion consistency; crib-based checks | Abbreviation-expansion null | Reject if consistency falls below the pre-registered threshold. |
| H05 | Constructed language | Phonotactic/morphological regularity | Natural-language controls; generators | Support natural if closer to controls; support constructed/hoax if closer to generators. |
| H06 | Hoax/self-citation | Local repetition; self-citation rate | Timm–Schinner generator | Hoax plausible if within the generator’s 95% interval; reject if outside. |
| H07 | Section/hand structure | Topic-cluster agreement with section/hand labels | Label permutation | Supported if adjusted mutual information exceeds the 95th percentile. |

Numeric thresholds are finalised in `HYPOTHESES.md` after dev-only calibration. The table’s rules are defaults, not permission to change the hypothesis after seeing the holdout.

### 7.3 Freeze and execution

**`scripts/freeze_hypotheses.py`**
- Validate `HYPOTHESES.json` against a schema.
- Require every active hypothesis to have metric, threshold, split, null, and decision rule.
- Write `HYPOTHESES.lock` with SHA-256, UTC timestamp, and git commit hash.
- Refuse to overwrite an existing lock unless `--force` is given; `--force` is logged as a deviation.

**`scripts/hypotheses.py`**
- Verify `HYPOTHESES.lock` and `split.lock` before loading data.
- Load only holdout folios.
- Run each test once on ZL3b; repeat on IT2a and RF1b.
- For permutation tests, permute within the holdout; for fitted generators, fit on dev and generate nulls matched to the holdout size.
- Write `data/processed/hypotheses_results.json` and append to `LEDGER.md`.

No optional stopping. If a test fails or is inconclusive, record it; do not replace it with a new hypothesis after seeing the holdout.

### 7.4 Ledger

`LEDGER.md` table columns:

```text
ID | Hypothesis | Status | Key result | Effect size | 95% CI | p | BH-adjusted p
   | Split | Transcriptions | Artifact | Seed/hash | Caveat
```

Status vocabulary: `supported`, `rejected`, `inconclusive`, `unstable`, `deferred`. Every row links to an artifact under `data/processed/` and a script.

### 7.5 Exit criteria

- At least six hypotheses tested and recorded.
- H08 recorded as deferred.
- Every claim has an artifact, split, seed, and hash.
- Replication status is explicit for each hypothesis.

---

## 8. Phase P4 — Candidate falsification (conditional)

If a candidate decipherment emerges:

1. Translate most of the text, not a few lines.
2. Be consistent across sections and Currier A/B.
3. Predict held-out labels, zodiac signs, proper names, or events.
4. Survive at least two transcriptions.
5. Provide code and data for reproduction.
6. Receive independent expert review.
7. If any check fails, record a negative result and do not call it a decipherment.

Artifacts: `docs/FALSIFICATION.md` checklist and `scripts/falsify.py` skeleton. If no candidate exists, `reports/final.md` states that P4 was not triggered.

---

## 9. Phase P5 — Report and repro package

### 9.1 Report

`reports/final.md` (English) contains:

- Executive summary.
- Data and provenance.
- Methods: parser, reconciliation, features, nulls, statistics.
- Results by hypothesis, including negative and inconclusive results.
- Limitations: transcription uncertainty, image source, control matching, multiple testing, deferred H08.
- Reproducibility instructions.

`reports/final.vi.md` is a Vietnamese executive summary of one to two pages.

### 9.2 Package

- `README.md`: quickstart, data sources, commands, licence summary.
- `RIGHTS.md`: source, licence, attribution for every dataset and control text.
- `Makefile` targets:
  - `fetch`, `verify`, `parse`, `reconcile`, `stats`, `nulls`,
  - `freeze-hypotheses`, `test-hypotheses`, `report`,
  - `repro-fast`, `repro`, `test`, `clean`.
- `requirements.txt`: pin `numpy`, `Pillow`, `jsonschema`; add `matplotlib` only if installation succeeds, otherwise use the Pillow/SVG plotting module.
- `environment.json`: Python version, OS, CPU, library versions, seeds, git commit.
- `reproduce.sh`: one command, `make repro`.
- `make repro` runs `fetch` only if raw data is missing, then `verify`, `parse`, `reconcile`, `stats`, `nulls`, `test-hypotheses`, `report`. It must not silently download data during the test stage.
- `make repro-fast` uses 1,000 permutations and the dev set for iteration.

### 9.3 Exit criteria

- `make repro` completes and regenerates all tables, figures, and the report.
- `make verify` passes.
- The report contains no claim without an artifact.
- `RIGHTS.md` is complete.

---

## 10. Testing and verification

Use the standard-library `unittest` runner to avoid an extra dependency.

| Test file | Coverage |
|---|---|
| `test_parser.py` | Headers, tags, high-ascii, uncertain spaces, word/line breaks, comments; expected tokens. |
| `test_reconcile.py` | Synthetic alignments, missing/extra loci, split/merge events. |
| `test_stats.py` | Entropy, IC, Zipf slope, positional counts on known distributions. |
| `test_nulls.py` | Determinism with fixed seeds; preserved marginals. |
| `test_split.py` | 20% holdout, stratification, determinism, holdout guard. |
| `test_manifest.py` | JSON Schema validation; hash verification. |
| `test_hypotheses.py` | Lock verification; decision rules on synthetic data. |

Additional checks:

- `make repro-fast` twice with the same seed; compare output hashes.
- Data validation: no duplicate word IDs, no missing pages, no NaN in feature tables.
- Performance: time each stage and record in `environment.json`.
- Manual spot checks: image-to-folio mapping for a sample of pages; parser output for pages with high transcription disagreement.

---

## 11. Runtime and performance

- Benchmark parse, feature, and null-generation stages on the device before finalising replicate counts.
- Use NumPy vectorisation; avoid Python loops over individual tokens where possible.
- Cache parsed TSVs and null distributions under `data/cache/` (gitignored).
- Share null distributions across hypotheses when the null model and sample unit are identical; document the sharing.
- `repro-fast`: 1,000 permutations, dev only, ≤10 minutes.
- `repro`: ≥10,000 permutations for confirmatory tests, target ≤2 hours, hard cap overnight.
- If the full run exceeds four hours, reduce exploratory null replicates or the number of exploratory features; never reduce confirmatory permutations below 10,000.

---

## 12. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Yale 403 | Record the error; use Wikimedia for images; retry later; do not block the pipeline. |
| IVTFF parser errors | Unit tests; cross-transcription reconciliation; validate counts per page. |
| Transcription disagreement | Flag unstable tokens; run all tests on primary and replication; report instability. |
| Holdout leakage | Freeze the split in P0; enforce a guard in every P2 script; hash-lock the split. |
| Pre-registration drift | `HYPOTHESES.lock`; deviations logged; no optional stopping. |
| Known-language mismatch | Period/genre matching; sensitivity analyses; explicit limitations. |
| Runtime overrun | Fast/full modes; caching; shared nulls; benchmark before the final run. |
| Image mapping errors | Manual spot checks; record mapping confidence. |
| Licence issues | `RIGHTS.md`; no copyrighted PDFs; metadata and links only. |
| Scope creep | P4 conditional; H08 deferred; no UI/video/LLM oracle. |
| Public misinterpretation | Caveats in every report; no headline “deciphered” claim without P4. |

---

## 13. Out of scope

- Web UI, app, video, or interactive demo.
- LLM as an oracle or as evidence; LLM may only generate hypotheses, and none are used in this phase.
- A full decipherment claim.
- Copyrighted PDFs or large raw data in git.
- Mixing the ledger with the Neuralese `CLAIMS.md`.
- H08 image analysis and manual illustration annotation (deferred).
- Public repo, Zenodo DOI, or external reviewer selection (builder/parent decision).
