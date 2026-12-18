# Voynich Lab

Reproducible research workbench for the Voynich Manuscript (Beinecke MS 408):
data freeze, transcription reconciliation, descriptive statistics, null models,
and pre-registered hypothesis tests.

## Data policy

- Downloaded sources live in `data/raw/` and are not committed.
- `data/manifest.json` records URL, path, bytes, SHA-256, retrieval time, and status.
- `data/sources.json` is the fetch configuration.

## Commands

```bash
make fetch   # download and hash configured sources
make test    # run the unit tests
make phase1  # parse, reconcile, and report on the frozen transcriptions
```

Raw downloads are gitignored: `data/raw/` contents are not committed. Only
`data/sources.json`, `data/manifest.json`, and their hashes are tracked.

## Phase 1 outputs

`make phase1` writes under `data/processed/`:

- `tokens.csv` — canonical token table
- `reconciliation_<stem>.json` — token-level agreement with each replication
- `baseline.json` / `baseline.md` / `zipf.svg` — descriptive baseline
- `nulls.json` — baseline summaries for six seeded null models

## Status

Phase 1 (P0–P2): data freeze, transcription reconciliation, descriptive
baseline, and null models. No decipherment claim is made in this phase.

## Rights

See `RIGHTS.md`. The manuscript images are public domain; transcriptions and
papers retain their own terms.
