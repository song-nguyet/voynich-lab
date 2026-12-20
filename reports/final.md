# Voynich Lab — Phase 2 final report

This report records the frozen Phase 1 descriptive baseline and the pre-registered Phase 2 hypothesis tests. It makes **no claim of decipherment**; its ledger (`LEDGER.md`) is separate from the Neuralese `CLAIMS.md` ledger and is not cross-validated with it.

## 1. Objective and scope

- Scope: P0–P5 of the Voynich Lab plan — data freeze and provenance (P0), transcription reconciliation and descriptive baseline (P1), seeded null models and known-language controls (P2), pre-registered hypothesis tests with BH correction (P3), the P4 candidate falsification gate, and the final report/reproduction package (P5).
- Goal: test falsifiable statistical hypotheses about the Voynich Manuscript (Beinecke MS 408) text on frozen transcriptions. This project does not promise or claim a decipherment; failure to reject a null is not proof of its negation.

## 2. Data and provenance

### 2.1 Source manifest

- Manifest sources: 12 total — 11 ok, 1 error. Downloaded raw files under `data/raw/` are gitignored and pinned by `data/manifest.json` (URL, SHA-256, bytes, retrieval time, license and attribution metadata).
- Recorded source error: yale_manifest (status=error): HTTP Error 403: Forbidden.

### 2.2 Registration provenance

- Pre-registration file: `HYPOTHESES.md` at commit `f4563a94c604e9116ab8d9e2e1ccc379a34527c3`.
- Pre-registration SHA-256: `541fb269d4d193d5c7d9c6fc12420d6bd7b255fd37ddebc2055c69f08be9120e` (`HYPOTHESES.md` is committed before the real-data Phase 2 run; `make phase2` refuses if it is modified or untracked and records the exact commit hash in `data/processed/phase2/hypotheses.json`).

### 2.3 Input hashes

| Input | SHA-256 |
|---|---|
| IT2a-n.txt | 7f27a8b0feed8f6de0a99900df6bf912dd1d295c38e5f830bac8b41c3f536fb5 |
| RF1b-er.txt | eb857a1f353b18983fbc25b954e1bbce227a26d99cefabfda9206ff9b57644d2 |
| ZL3b-n.txt | bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc |
| ar_padt-ud-test.conllu | d038b211a99d7a7ec54f4b13d55f54fc466ccabe9f6a09264288daefae7d6402 |
| de_gsd-ud-dev.conllu | 01e8e674973592747ffe9a8c77fcf9d2f5936a8484e731ad4f76254318a8952c |
| he_htb-ud-test.conllu | 026fcebd2e953776fe9e954ae5506a2c9d1a7449266ce0cbe76b3297ed793ce7 |
| it_isdt-ud-dev.conllu | 1bc7dda04c58a4d87e2e6607a0e612462b87e7da6dde56be610d3749521af744 |
| la_proiel-ud-test.conllu | bd3d538cf242e8940f09247fd55dc8f9417706f88c6685edd3c0873ebcea05bc |

- Phase 1 `nulls.json` SHA-256: `eca16b7b6a5716a4cff4c86649711ba73b6a5fe94958fc62df600e8638170570`.

## 3. Methods

- **Ingestion and baseline (P0–P2):** IVTFF parsing of the frozen primary transcription `ZL3b-n` and replications `IT2a-n` and `RF1b-er`; locus-level reconciliation with normalized edit distance and unstable-loci flags; descriptive baseline (token/type counts, glyph/conditional/word entropy, index of coincidence, Zipf slope); six seeded null models; five UD treebanks (5 UD controls: Latin, Italian, German, Hebrew, Arabic) with upstream license caveats (glyph-level comparisons are descriptive only).
- **Split:** deterministic stratified 80/20 folio/page split (`holdout_fraction = 0.2`, seed 1, dominant `(section, hand)` stratum, whole pages kept together). The held-out 20% is the primary decision split; the 80% development set is a direction/peak stability check only.
- **Tests:** exact permutation tests with 10,000 permutations (`+1` correction), 1,000 bias-shifted page-block bootstrap replicates for 95% CIs, and standardized effects. The Benjamini–Hochberg (BH) FDR family contains exactly six primary p-values (`H01, H02, H03, H05, H06, H07`) at alpha 0.05; H07's hand statistic is secondary and excluded from BH.
- **Replication and sensitivity:** `IT2a-n` and `RF1b-er` are partitioned with the same page map; only replication pages in the primary held-out split are used for replication checks, and pages absent from the primary map are excluded and counted as unmapped. Replication never enters BH. Sensitivity re-runs each test excluding `uncertain=1` tokens and is descriptive only (status unchanged). H04 and H08 are deferred (`tested: false`) and excluded from BH.

## 4. Results

### 4.1 Phase 1 baseline (descriptive)

- Tokens: 39,026; types: 8,332.
- Entropy (bits): glyph = 3.8818, conditional glyph = 2.1305, word = 10.4389.
- Index of coincidence: 0.0767; Zipf slope: -0.9000.

### 4.2 Transcription reconciliation

| Replication | Loci | Stable | Unstable | Missing | Extra | Normalized edit distance | Exact match |
|---|---|---|---|---|---|---|---|
| IT2a-n.txt | 5,386 | 2,488 | 2,898 | 171 | 1 | 0.1701 | 0.8299 |
| RF1b-er.txt | 5,385 | 2,869 | 2,516 | 0 | 0 | 0.1382 | 0.8618 |

Narrative and unstable-locus details: `reconciliation.md` (and `unstable_loci.csv`).

### 4.3 Phase 2 pre-registered hypothesis results

| ID | Status | Tested | Primary p | BH q | Effect | 95% CI | Replication | Artifact |
|---|---|---|---|---|---|---|---|---|
| H01 | inconclusive | true | 9.999e-05 | 0.0001 | 37.8839 | [-2598.3950, 25854.5050] | IT2a-n: obs=6851.0000, p=9.999e-05, criterion=true, unmapped=0; RF1b-er: obs=6910.0000, p=9.999e-05, criterion=true, unmapped=0 | data/processed/phase2/hypotheses.json |
| H02 | inconclusive | true | 0.1105 | 0.1326 | 1.7241 | [0.0761, 0.0790] | IT2a-n: obs=0.0775, p=0.0915, criterion=false, unmapped=0; RF1b-er: obs=0.0773, p=0.1366, criterion=false, unmapped=0 | data/processed/phase2/hypotheses.json |
| H03 | unstable | true | 0.2386 | 0.2386 | 0.6642 | [0.0235, 0.0404] | IT2a-n: obs=0.0317, p=0.3500, criterion=false, unmapped=0; RF1b-er: obs=0.0292, p=0.6017, criterion=false, unmapped=0 | data/processed/phase2/hypotheses.json |
| H04 | inconclusive (deferred) | false | n/a | n/a | n/a | n/a | n/a | data/processed/phase2/hypotheses.json |
| H05 | supported | true | 9.999e-05 | 0.0001 | -331.3942 | [2.0288, 2.1632] | IT2a-n: obs=2.1050, p=9.999e-05, criterion=true, unmapped=0; RF1b-er: obs=2.1032, p=9.999e-05, criterion=true, unmapped=0 | data/processed/phase2/hypotheses.json |
| H06 | rejected | true | 9.999e-05 | 0.0001 | 11.1502 | [0.0211, 0.0283] | IT2a-n: obs=0.0239, p=9.999e-05, criterion=false, unmapped=0; RF1b-er: obs=0.0237, p=9.999e-05, criterion=false, unmapped=0 | data/processed/phase2/hypotheses.json |
| H07 | inconclusive | true | 9.999e-05 | 0.0001 | 3.7999 | [0.2058, 0.3231] | IT2a-n: obs=0, p=1.0000, criterion=false, unmapped=0; RF1b-er: obs=0, p=1.0000, criterion=false, unmapped=0 | data/processed/phase2/hypotheses.json |
| H08 | inconclusive (deferred) | false | n/a | n/a | n/a | n/a | n/a | data/processed/phase2/hypotheses.json |

Deferred hypotheses:
- H04: deferred: requires abbreviation/crib data not in frozen corpus (no p-value or BH entry).
- H08: deferred: requires image-region labels not in frozen text corpus (no p-value or BH entry).

Summary counts across all eight registry entries (deferred H04/H08 are counted as inconclusive): supported=1, rejected=1, inconclusive=5, unstable=1.

Primary standardized effects are charted in `reports/figures/hypotheses.svg` (deferred entries shown as `n/a`). Negative and inconclusive results are reported without reframing; even a `supported` status is not a claim of decipherment.

## 5. Falsification gate (P4)

- There is **no candidate** decipherment in this repository. The P4 gate is implemented in `scripts/falsification.py` and its seven criteria are specified in `FALSIFICATION.md`.
- The seven criteria are: majority translation (not a few lines); cross-section and Currier A/B consistency; out-of-sample predictions; survival across at least two transcriptions; reproducible code/data; at least one independent expert review; and the negative-result rule (criterion 7).
- Failing any criterion records a negative result and forbids calling the work deciphered; the only allowed labels are `decipherment candidate` or `not a decipherment`. No candidate has been evaluated or passed, and any claim without ledger artifact is unsupported.

## 6. Limitations and caveats

- **Transcription instability:** the replications disagree at unstable loci (see `reconciliation.md` and `unstable_loci.csv`); all statistics inherit transcription uncertainty, and uncertain tokens are only addressed in descriptive sensitivity checks.
- **Controls are approximate:** control text retains orthographic punctuation/diacritics after CoNLL-U PUNCT removal and includes occasional foreign-script tokens; glyph inventories differ across scripts and languages, so glyph comparisons are descriptive only, not evidence of meaning or decipherment. Controls retain their upstream licenses and are not redistributed.
- **Small held-out split:** the 20% held-out folio split has few pages per stratum, so permutation/bootstrap summaries have wide uncertainty and replication pages are limited to primary held-out page matches (unmapped pages are counted, not silently imputed).
- **Bootstrap caveat:** page-block bias-shifted percentile CIs can miscover when page-level bias is noisy; CIs are reported with the full bias-shifted summary in the artifact and never alone prove a hypothesis.
- **Approximate generators:** the `grille_generate` and `self_citation` nulls are approximations, not exact implementations of historical hoax/self-citation generators; null compatibility does not establish origin or meaning.
- **No independent expert review** has been completed; external independent reproductions: 0. Until both exist, no candidate could pass the P4 gate.
- **No claim from null compatibility:** failure to reject or a supported hypothesis is not proof of the opposite claim, and no physical analogy is used as evidence.

## 7. Reproduction

- Commands: `make test` (offline unit tests), `make phase1` (baseline/nulls/controls), `make phase2` (pre-registered tests, ledger, figure), `make report` (this report), and `make reproduce` (runs `fetch` → `phase1` → `phase2` → `report`; `./reproduce.sh` is an executable wrapper that runs `exec make reproduce`).
- Environment: Python 3.14.10, NumPy 2.5.5 (stdlib + NumPy only). Seeds: split seed 1; permutation/bootstrap/null seed 1; 10,000 permutations and 1,000 bootstrap replicates.
- Deterministic artifacts: `data/processed/phase2/split.json`, `data/processed/phase2/hypotheses.json`, `data/processed/phase2/hypotheses.md`, `LEDGER.md`, and `reports/final.md` contain no wall-clock timestamps and are byte-identical on rerun with the same frozen inputs and seed.
- Pre-registration: `HYPOTHESES.md` must be clean in git; `make phase2` records its commit and SHA-256 in `hypotheses.json` and refuses modified or untracked pre-registration.
- Ledger separation: the Voynich ledger is separate from Neuralese `CLAIMS.md`; entries are never mixed or cross-validated between projects.

## 8. Ledger

- Results are recorded in `LEDGER.md` (path `LEDGER.md`), separate from Neuralese `CLAIMS.md`.
- Summary counts: supported=1, rejected=1, inconclusive=5, unstable=1 across 8 registry entries (H04/H08 deferred as inconclusive).
- No claim is reported without a ledger entry and artifact path (`data/processed/phase2/hypotheses.json`). No claim of decipherment is made.
