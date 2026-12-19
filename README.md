# Voynich Lab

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

## Status

- Phase 1 (P0–P2): complete on real data (data freeze, reconciliation,
  descriptive baseline, null models and controls).
- Phase 2 (P3–P5): plan at
  `docs/superpowers/plans/2026-12-18-voynich-lab-phase2.md`; pre-registered
  hypotheses in `HYPOTHESES.md`, P4 falsification gate in `FALSIFICATION.md`,
  implementation through `make phase2`/`make report`/`make reproduce`
  complete. Phase 2 results are recorded in `LEDGER.md` and
  `reports/final.md` when run on real data; the Voynich ledger is separate
  from Neuralese `CLAIMS.md`, and no outcome is a claim of decipherment.
- No external expert review or independent reproduction yet.

## Rights

See `RIGHTS.md`. The manuscript images are public domain; transcriptions and
papers retain their own terms; control corpora keep their upstream licenses.
