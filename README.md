# Voynich Lab

[![Tests](https://github.com/song-nguyet/voynich-lab/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/song-nguyet/voynich-lab/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Content: CC BY 4.0](https://img.shields.io/badge/Content-CC%20BY%204.0-lightgrey.svg)](LICENSE-CONTENT)

Reproducible research workbench for the Voynich Manuscript (Beinecke MS 408):
data freeze, multi-transcription reconciliation, descriptive baseline, seeded
null models, known-language controls, and pre-registered hypothesis tests.

This project does not claim a decipherment. All statistics are descriptive
unless recorded as a pre-registered test in `HYPOTHESES.md` and `LEDGER.md`
(Phase 2; ledgers stay separate from Neuralese `CLAIMS.md`).

## Data policy

- Downloaded sources live in `data/raw/` and are not committed.
- `data/manifest.json` records URL, path, bytes, SHA-256, retrieval time,
  status, and license/attribution/notes metadata.
- `data/sources.json` is the fetch configuration. Sources are pinned by URL
  (control corpora by upstream commit SHA) and verified against the manifest
  hash on subsequent fetches.
- Known-language controls are Universal Dependencies treebanks: Latin
  (PROIEL), Italian (ISDT), German (GSD), Hebrew (HTB), Arabic (PADT). They
  carry CC BY-NC-SA / CC BY-SA licenses and are not redistributed here; see
  `RIGHTS.md`.
- The Yale IIIF manifest currently returns HTTP 403 from this environment and
  is recorded as `status: "error"` in the manifest. The Wikimedia Commons
  public-domain PDF archive (209 pages, 56,222,755 bytes) is frozen and
  validated (`%PDF-1.5` header, `%%EOF` trailer).

## Commands

```bash
make fetch      # download and hash configured sources (Yale 403 recorded)
make test       # run the offline unit tests (stdlib + NumPy)
make phase1     # build tokens, reconciliation, baseline, nulls, and comparison
make phase2     # run pre-registered hypothesis tests, ledger, and figure
make report     # render reports/final.md from Phase 1/Phase 2 artifacts
make reproduce  # fetch + phase1 + phase2 + report (./reproduce.sh wrapper)
```

`make fetch` uses `--allow-fail` so the recorded Yale HTTP 403 stays an error
entry while hash checks remain enforced for every downloaded source. `make
phase2` refuses to run unless `HYPOTHESES.md` is committed and clean in git,
and records its commit and SHA-256 in the Phase 2 artifact; it never alters the
pre-registration.

## Phase 1 outputs

`make phase1` reads the frozen primary transcription (`ZL3b-n`, EVA), two
replications (`IT2a-n`, `RF1b-er`), and five balanced known-language controls,
and writes under `data/processed/`:

- `tokens.csv` — canonical token table (page, locus, line, token index, flags,
  section, hand, alphabet, Currier language `$L`, Currier hand `$C`)
- `reconciliation_<stem>.json`, `reconciliation.md`, `unstable_loci.csv` —
  token-level agreement and unstable loci against each replication
- `baseline.json`, `baseline.md`, `zipf.svg` — descriptive baseline
- `nulls.json` — 20 seeds × 6 null models (`voynich-nulls/1.0`), plus null
  summaries for each transcription
- `comparison.json`, `comparison.md` — `voynich-comparison/1.0`: balanced
  controls (N = 10,490 tokens per text, seed 1), effect sizes (Cohen's d),
  JS/KL divergences, page-block bootstrap 95% CIs (1,000 replicates),
  permutation tests (10,000 permutations, Benjamini-Hochberg q-values), and
  feature-stability verdicts

## Phase 1 results (descriptive, 2026-12-18)

- Primary `ZL3b-n`: 39,026 tokens, 8,332 types.
- Reconciliation: IT2a-n has 5,386 loci (2,898 unstable, 0.1701 normalized
  edit distance, 0.8299 exact match); RF1b-er has 5,385 loci (2,516 unstable,
  0.1382 normalized edit distance, 0.8618 exact match).
- Feature stability: only `zipf_slope` is `distinct` (stably below all five
  controls and outside 5/6 null models; the exception is the word-shuffle
  null, which preserves word frequencies). `entropy_glyph`,
  `entropy_glyph_conditional`, `n_glyphs`, and `index_of_coincidence` are
  `distinct_vs_controls_only` (outside the control range but outside only
  0–2/6 null models). `n_types`, `entropy_word`, and `mean_word_length` fall
  within the known-language controls ("mixed"). Glyph/script inventories
  differ across control languages, so glyph divergences are descriptive only.
  Control text keeps orthographic punctuation/diacritics after CoNLL-U PUNCT
  removal (plus occasional foreign-script tokens from the source treebanks),
  so glyph-inventory comparisons are approximate. These separations are not
  evidence of meaning or decipherment.

## Phase 2 results (pre-registered, 2026-12-19)

`HYPOTHESES.md` was committed before the real-data run at
`f4563a94c604e9116ab8d9e2e1ccc379a34527c3` (SHA-256
`541fb269d4d193d5c7d9c6fc12420d6bd7b255fd37ddebc2055c69f08be9120e`).
The deterministic 20% held-out split (seed 1, stratified by dominant
section/hand) contains 46 held-out pages / 7,701 tokens and 181 development
pages / 31,325 tokens. Replication held-out page matches contain 7,618
(`IT2a-n`) and 7,597 (`RF1b-er`) tokens, with 0 unmapped tokens.

Six primary p-values entered the Benjamini-Hochberg family at alpha 0.05.
Primary results from `data/processed/phase2/hypotheses.json` (effect is the
standardized effect against the permutation null; CI is the bias-shifted
page-block bootstrap interval on the observed metric):

| ID | Status | p | BH q | Std. effect | 95% CI | Replication check |
|---|---|---|---|---|---|---|
| H01 | inconclusive | 9.999e-05 | 1.4999e-04 | 37.8839 | [-2598.3950, 25854.5050] | both replications met; primary CI includes 0 |
| H02 | inconclusive | 0.1105 | 0.1326 | 1.7241 | [0.0761, 0.0790] | mixed; both support criteria false |
| H03 | unstable | 0.2386 | 0.2386 | 0.6642 | [0.0235, 0.0404] | development below vs held-out above |
| H04 | inconclusive (deferred) | n/a | n/a | n/a | n/a | no p-value; excluded from BH |
| H05 | supported | 9.999e-05 | 1.4999e-04 | -331.3942 | [2.0288, 2.1632] | both replications met |
| H06 | rejected | 9.999e-05 | 1.4999e-04 | 11.1502 | [0.0211, 0.0283] | both rejection checks met (upper bound < 0.30) |
| H07 | inconclusive | 9.999e-05 | 1.4999e-04 | 3.7999 | [0.2058, 0.3231] | held-out section separation 0 in both replications |
| H08 | inconclusive (deferred) | n/a | n/a | n/a | n/a | no p-value; excluded from BH |

Summary: supported 1 (`H05`), rejected 1 (`H06`), inconclusive 5 (`H01`,
`H02`, `H04`, `H07`, `H08`; H04/H08 deferred), unstable 1 (`H03`).

- `H05`: conditional glyph entropy 2.0982 bits vs balanced-control mean
  3.3973 (Cohen's d -3.629), nearest generator mean 2.1433; replicated.
- `H06`: adjacent copy rate 0.0247, bootstrap CI [0.0211, 0.0283], so the
  upper bound is below the pre-registered 0.30 equivalence threshold on the
  primary split and on both replications. The artifact's `criterion_met` field
  records the support criterion (false); the separate rejection criterion is
  true.
- `H01`: word-pair count 6,991 vs permutation null mean 3,564.2 and both
  replications point the same way, but the primary bootstrap CI includes 0, so
  the pre-registered support rule is not jointly met.
- `H02`: index of coincidence is compatible with the pooled controls, but
  glyph entropy is below the control interval; the both-metric compatibility
  rule is not met.
- `H03` is `unstable` because the development direction (below) conflicts with
  the held-out direction (above); it is not a rejection.
- `H07`: held-out section separation 0.2654 vs permutation null mean 0.2025,
  but both replication held-out page sets yield 0 separation; the section and
  replication criteria are not jointly met. The hand secondary statistic is
  p = 9.999e-05, effect 5.3431 (not in BH).
- `H04` and `H08` were deferred before testing and have no fabricated
  p-values.

Full artifacts: [`HYPOTHESES.md`](HYPOTHESES.md) (pre-registration),
[`LEDGER.md`](LEDGER.md), [`reports/final.md`](reports/final.md),
[`reports/figures/hypotheses.svg`](reports/figures/hypotheses.svg), and
[`FALSIFICATION.md`](FALSIFICATION.md). Reproduce with `./reproduce.sh` or
`make reproduce`; the Phase 2 outputs are byte-identical on rerun with the
same frozen inputs and seeds.

These outcomes are pre-registered statistical decisions, not a decipherment.
Control texts retain punctuation/diacritics and occasional foreign-script
tokens, and glyph inventories differ across scripts, so control comparisons
are approximate. No external independent reproduction or expert review exists
yet. The Voynich ledger is separate from Neuralese `CLAIMS.md` and is never
cross-validated with it.

## Status

- Phase 1 (P0–P2): complete on real data (data freeze, reconciliation,
  descriptive baseline, null models and controls).
- Phase 2 (P3–P5): complete on real data; pre-registration commit
  `f4563a94c604e9116ab8d9e2e1ccc379a34527c3`; split 46 held-out pages /
  7,701 tokens; statuses supported 1, rejected 1, inconclusive 5 (including
  deferred H04/H08), unstable 1. See `HYPOTHESES.md`, `LEDGER.md`,
  `reports/final.md`, `FALSIFICATION.md`, and `reproduce.sh`. The Voynich
  ledger is separate from Neuralese `CLAIMS.md`; no outcome is a claim of
  decipherment.
- No external expert review or independent reproduction yet.

## Rights

See `RIGHTS.md`. The manuscript images are public domain; transcriptions and
papers retain their own terms; control corpora keep their upstream licenses.

## License and citation

- **Code** (scripts, tests, configuration): MIT — see `LICENSE`.
- **Original text, reports and figures**: CC BY 4.0 — see `LICENSE-CONTENT`.
- Third-party manuscript images, transcriptions, control corpora and papers
  are **not** relicensed or redistributed; see `RIGHTS.md`.
- Citation metadata is in `CITATION.cff` (version `0.2.0`). No DOI or external
  independent reproduction exists yet.
- CI (`.github/workflows/tests.yml`) verifies the frozen SHA-256 of
  `HYPOTHESES.md` and runs the offline unit tests (no network, no raw data)
  on every push and pull request.
