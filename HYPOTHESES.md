# Voynich Lab — Pre-registered hypotheses (Phase 2)

Registration date: **2026-12-18** (UTC).  This file was committed to git
**before** any Phase 2 hypothesis test was run on real transcriptions.  A file
cannot contain its own commit hash; therefore the exact registration commit is
recorded at run time by `make phase2` in
`data/processed/phase2/hypotheses.json` under `registration.commit` (together
with `registration.sha256`, the SHA-256 of this file).  The pristine
`HYPOTHESES.md` must be clean in git when `make phase2` runs.

## Scope and pre-registration statement

- Six primary hypotheses are testable with the frozen text-only data:
  **H01, H02, H03, H05, H06, H07**.  These are exactly the six p-values in the
  single Benjamini–Hochberg family.
- **H04** and **H08** are **deferred before testing** (`tested: false`), have
  no p-values, and are excluded from the Benjamini–Hochberg family.
- No test definition, threshold, direction or decision rule in this file may
  be changed after observing Phase 2 results.  Anything new belongs in a
  future registry version, not here.
- **No claim of decipherment** is made or implied by any outcome.  This ledger
  is **separate from Neuralese** `CLAIMS.md`; Voynich entries never enter that
  ledger and Neuralese claims never enter `LEDGER.md`.

## Shared statistical protocol (pre-registered)

- **Split:** deterministic 20% held-out pages (folio sides) of the primary
  transcription `ZL3b-n`, stratified by each page's dominant
  `(section, hand)` token stratum, `seed = 1`, as implemented in
  `scripts/splits.py` (`stratified_page_split`, holdout fraction 0.2, whole
  pages never split across dev/held-out).  The held-out 20% is the **primary
  decision split** for every test and for all six BH p-values.  The 80%
  development pages are a stability sign/peak check only.
- **Replications:** `IT2a-n` and `RF1b-er` are partitioned with the same page
  mapping.  Only replication pages that are in the primary held-out split are
  used as replication checks; replication pages absent from the primary split
  are excluded and counted (`unmapped_tokens`).  Replication results are
  consistency checks and never enter the BH family.
- **Randomness and repetitions:** all randomness uses local RNGs seeded with
  `seed = 1`; **10,000** permutations/resamples for each primary test (and
  replication/stability permutation where used); **1,000** bias-shifted
  page-block bootstrap replicates (`estimate`, `mean`, `bias = mean -
  estimate`, raw 2.5/97.5 percentiles, `lo/hi = raw - bias`).  Permutation
  p-values use the `+1` correction `(extreme + 1) / (n_perm + 1)`.
  Only summary statistics are stored (no giant null arrays).
- **Multiple testing:** one Benjamini–Hochberg FDR family over exactly
  `["H01", "H02", "H03", "H05", "H06", "H07"]` in that fixed order,
  `alpha = 0.05`.  H07's hand statistic is secondary and is not in BH.
  H04 and H08 are never silently added to or dropped from the family.
- **Effects:** standardized effect = `(observed - null_mean) / null_sd`
  (permutation null) or Cohen's d versus balanced controls where specified;
  bootstrap 95% CIs use the page-block bias-shifted interval.  H05 controls
  are balanced with `sample_tokens(control_tokens[lang], n_heldout_tokens,
  seed = 1)` and `token_metrics`.  H05 generator means come from the frozen
  Phase 1 `data/processed/nulls.json` (`grille_generate` and
  `self_citation` `entropy_glyph_conditional` means).
- **Sensitivity:** every tested hypothesis is re-evaluated on primary
  held-out tokens excluding `uncertain = 1` tokens with the same
  `n_perm`, `n_boot` and seed; this is **descriptive only** and never changes
  a status (`note: descriptive only; uncertain=1 tokens excluded; status
  unchanged`).
- **Status values:** only `supported`, `rejected`, `inconclusive`,
  `unstable`.  **`unstable` has precedence:** if development and held-out
  directions conflict, or a replication conflicts in direction/threshold/peak
  with the primary decision where a criterion is defined, the status is
  `unstable`.  Otherwise the hypothesis-specific support/reject criteria are
  applied; if neither is met the status is `inconclusive`.  Failure to reject
  is never treated as proof of the opposite claim.

## Registry table (verbatim pre-registration)

| ID | Hypothesis | Prediction | Primary test / metric | Threshold and decision rule | Replication / instability rule |
|---|---|---|---|---|---|
| H01 | VMS has natural-language-like long-range lexical structure (not a memoryless cipher/hoax) | Identical-token pairs within pages exceed chance given page sizes and unigram frequencies | `O = Σ_page Σ_word C(count(page,word), 2)`; 10,000 global token shuffles preserving page sizes; two-sided p; standardized effect vs permutation mean/SD; page bootstrap CI | `supported`: excess `O - null_mean > 0`, BH `q < 0.05`, CI excludes 0 on positive side; `rejected`: excess `< 0`, `q < 0.05`, negative CI; else `inconclusive`. `unstable` on split/replication direction conflict | Same direction and one-sided replication p `< 0.05` on held-out split of `IT2a-n` or `RF1b-er` |
| H02 | A monoalphabetic substitution is compatible with the glyph frequency profile | Observed `index_of_coincidence` and `entropy_glyph` are compatible with known-language controls | `index_of_coincidence` primary; `entropy_glyph` secondary; 10,000 total multinomial glyph resamples (2,000 per control language, matched to held-out glyph count); two-sided empirical p; Cohen's d vs control values; page bootstrap CI | `supported`: observed and 95% bootstrap CI lie inside the central 95% interval of pooled control resamples for both IC and glyph entropy; `rejected`: BH `q < 0.05` for IC outside controls, replicated; else `inconclusive`. `unstable` if split/replication sides conflict | Replication outside the same pooled control interval on the same side with nominal p `< 0.05` |
| H03 | A periodic polyalphabetic/homophonic signal exists at period 2–20 | Word-initial glyph depends on token position modulo some period ≤ 20 | Sequence = first character of each held-out normalized token; `periodicity_score` = max mutual information (bits) between glyph and position mod p, p ∈ [2, 20], tie → smallest p; 10,000 glyph-order permutations; one-sided greater p; standardized effect; page bootstrap CI | `supported`: BH `q < 0.05` and same best period in a replication with nominal one-sided p `< 0.05`; otherwise `inconclusive` (pre-registered: homophonic ciphers need not be periodic, so absence is not rejection). `unstable` if significant peaks disagree across splits/replications | Same `best_period` (within 0) and nominal p `< 0.05`; conflict → `unstable` |
| H04 | Latin/Italian abbreviation expansion is systematic | Expansion consistency is checkable against a crib/mapping | **Deferred** — no abbreviation-expansion map or crib exists in the frozen text data | `tested: false`, status `inconclusive`, reason `deferred: requires abbreviation/crib data not in frozen corpus`; excluded from BH | Not applicable |
| H05 | VMS is closer to a generator/artificial-language regularity profile than natural-language controls | Conditional glyph entropy is lower than all natural-language controls and nearer to a generator null than to controls | `entropy_glyph_conditional` (bits) on held-out tokens; 10,000 within-word glyph shuffles; one-sided less p; standardized effect; page bootstrap CI; Cohen's d vs balanced controls (`sample_tokens` controls to held-out token count, seed 1); generator means from frozen `nulls.json` (`grille_generate`, `self_citation`) | `supported`: BH `q < 0.05` (one-sided less), observed below all five controls, Cohen's d ≤ −1.0, and `min(|obs−gen_mean|) < |obs−control_mean|`; else `inconclusive` (no rejection without opposite-side significance). `unstable` on split/replication direction conflict | Same direction (observed lower than permutation/control reference) with nominal p `< 0.05` on a replication |
| H06 | Hoax/self-citation generator (approximate Timm–Schinner) explains local token copying | Adjacent-token copy rate is generator-like: `P(rate ≥ 0.30)` under the generator | `adjacent_copy_rate` = fraction of adjacent token pairs with equal length and Hamming distance ≤ 1; 1,000 page-block bootstrap; 10,000 token-shuffle permutations (one-sided greater p, secondary to equivalence); compare threshold 0.30 (conservative lower bound for the approximate 0.7 copy probability generator) | `supported`: rate ≥ 0.30, bootstrap 95% CI lower bound > 0.30, BH `q < 0.05` (greater than shuffle); `rejected`: bootstrap 95% CI upper bound < 0.30 on primary and a replication; else `inconclusive`. `unstable` on split/replication threshold conflict | Replication CI upper bound < 0.30 (for rejection) or both rate ≥ 0.30 and CI lower bound > 0.30 (for support) |
| H07 | Word distributions cluster by section (primary) and hand (secondary) more than chance | Page-group word distributions separate by section label more than label permutation | `section_word_separation = Σ_g (N_g/N) * JS(p_g || p_global)` over all normalized words, group = `section or "unknown"`; 10,000 page-label permutations; one-sided greater p; standardized effect; page bootstrap CI; secondary `hand_word_separation` with same machinery | `supported`: section BH `q < 0.05`, hand secondary p `< 0.05` with positive effect, and replication agrees; `rejected`: section separation ≤ permutation mean on primary and both replications; else `inconclusive`. `unstable` on split/replication direction conflict | Section one-sided nominal p `< 0.05` and same sign; hand secondary reported |
| H08 | Word clusters align with image regions/categories | Cluster assignment predicts image-derived category/region labels | **Deferred** — no image-region annotations/labels exist in the frozen data | `tested: false`, status `inconclusive`, reason `deferred: requires image-region labels not in frozen text corpus`; excluded from BH | Not applicable |

## Detailed pre-registered entries

The table above is the compact registry; the entries below repeat the required
pre-registered fields.  All dates are `2026-12-18`.  The registration commit is
recorded by `make phase2` at run time in
`data/processed/phase2/hypotheses.json` (`registration.commit`), because this
file cannot contain its own commit hash.

### H01 — Within-page identical-token pairs

- **ID:** H01
- **Hypothesis:** VMS has natural-language-like long-range lexical structure (not a memoryless cipher/hoax).
- **Prediction:** Identical-token pairs within pages exceed chance given page sizes and unigram frequencies.
- **Test:** Two-sided permutation test against 10,000 global token shuffles preserving page sizes; page-block bootstrap CI and standardized effect.
- **Metric:** `O = Σ_page Σ_word C(count(page, word), 2)` (`page_word_pair_count`).
- **Threshold:** BH `q < 0.05`, 95% bootstrap CI excluding 0 on the predicted side.
- **Split:** Deterministic 20% held-out folio pages of `ZL3b-n` (stratified by dominant `(section, hand)`, seed 1); 80% dev sign check; held-out pages of `IT2a-n` / `RF1b-er` replications; unmapped pages counted.
- **Decision rule:** `supported` if `observed > null_mean`, `q < 0.05`, `bootstrap_ci.lo > 0`, and a replication meets its criterion (held-out observed > permutation null mean, one-sided greater p < 0.05); `rejected` if `observed < null_mean`, `q < 0.05`, `bootstrap_ci.hi < 0`; else `inconclusive`; `unstable` on split/replication direction conflict.
- **Date:** 2026-12-18
- **Registration commit:** Recorded at run time by `make phase2` in `data/processed/phase2/hypotheses.json` as `registration.commit` (this file's own commit hash).
- **Status before run:** pre-registered

### H02 — Monoalphabetic glyph-profile compatibility

- **ID:** H02
- **Hypothesis:** A monoalphabetic substitution is compatible with the glyph frequency profile.
- **Prediction:** Observed `index_of_coincidence` and `entropy_glyph` are compatible with known-language controls.
- **Test:** Two-sided empirical test against 10,000 total multinomial glyph resamples (2,000 per control language, pooled from five UD controls, matched to held-out glyph total), seed 1; page-block bootstrap CI; Cohen's d vs controls.
- **Metric:** Primary `index_of_coincidence`; secondary `entropy_glyph`; central 95% interval of pooled control resamples.
- **Threshold:** BH `q < 0.05` for IC outside controls (replicated) for rejection; compatibility requires observed and bootstrap CI inside the central 95% interval for both metrics.
- **Split:** Same 20% held-out folio split; dev stability check; held-out pages of both replications; unmapped pages counted.
- **Decision rule:** `supported` if observed and 95% bootstrap CI lie inside the central 95% pooled control interval for both IC and entropy, and replication is also inside; `rejected` if IC `q < 0.05`, both metrics are outside on the same side with replication outside the same side at nominal p < 0.05; mixed inside/outside → `inconclusive`; `unstable` if split/replication sides conflict.
- **Date:** 2026-12-18
- **Registration commit:** Recorded at run time by `make phase2` in `data/processed/phase2/hypotheses.json` as `registration.commit` (this file's own commit hash).
- **Status before run:** pre-registered

### H03 — Word-initial periodicity (period 2–20)

- **ID:** H03
- **Hypothesis:** A periodic polyalphabetic/homophonic signal exists at period 2–20.
- **Prediction:** Word-initial glyph depends on token position modulo some period ≤ 20.
- **Test:** One-sided greater permutation test against 10,000 glyph-order shuffles; page-block bootstrap CI; standardized effect.
- **Metric:** `periodicity_score` = maximum mutual information (bits) between word-initial glyph and position mod p for p ∈ [2, 20], tie → smallest p; keep observed `best_period`.
- **Threshold:** BH `q < 0.05` and a replication with the same `best_period` (exact equality) and nominal one-sided p < 0.05.
- **Split:** Same 20% held-out folio split; dev stability check; held-out pages of both replications; unmapped pages counted.
- **Decision rule:** `supported` only when BH `q < 0.05` and a replication recovers the same best period with nominal p < 0.05; `rejected` is never assigned by pre-registration (non-significant → `inconclusive`); `unstable` if significant peaks conflict across splits/replications.
- **Date:** 2026-12-18
- **Registration commit:** Recorded at run time by `make phase2` in `data/processed/phase2/hypotheses.json` as `registration.commit` (this file's own commit hash).
- **Status before run:** pre-registered

### H04 — Abbreviation expansion (deferred)

- **ID:** H04
- **Hypothesis:** Latin/Italian abbreviation expansion is systematic.
- **Prediction:** Expansion consistency is checkable against a crib/mapping.
- **Test:** **Deferred** — no abbreviation-expansion map or crib exists in the frozen text data.
- **Metric:** Not tested.
- **Threshold:** Not applicable; `tested: false`, status `inconclusive`, excluded from the BH family.
- **Split:** Not applicable.
- **Decision rule:** `deferred: requires abbreviation/crib data not in frozen corpus`; no p-value is fabricated.
- **Date:** 2026-12-18
- **Registration commit:** Recorded at run time by `make phase2` in `data/processed/phase2/hypotheses.json` as `registration.commit` (this file's own commit hash).
- **Status before run:** deferred

### H05 — Conditional glyph entropy vs controls and generators

- **ID:** H05
- **Hypothesis:** VMS is closer to a generator/artificial-language regularity profile than natural-language controls.
- **Prediction:** Conditional glyph entropy is lower than all natural-language controls and nearer to a generator null than to controls.
- **Test:** One-sided less permutation test against 10,000 within-word glyph shuffles; page-block bootstrap CI; balanced controls (`sample_tokens(..., seed=1)` and `token_metrics`); Cohen's d; generator means from frozen `nulls.json` (`grille_generate`, `self_citation`).
- **Metric:** `entropy_glyph_conditional` (bits) on held-out normalized tokens.
- **Threshold:** BH `q < 0.05` (one-sided less), observed below all five sampled controls, Cohen's d ≤ −1.0, nearest generator mean closer than the control mean; no rejection without opposite-side significance.
- **Split:** Same 20% held-out folio split; dev stability check; held-out pages of both replications; unmapped pages counted.
- **Decision rule:** `supported` if all thresholds above hold and a replication has nominal one-sided less p < 0.05 with observed below control mean; otherwise `inconclusive`; `unstable` on split/replication direction conflict.
- **Date:** 2026-12-18
- **Registration commit:** Recorded at run time by `make phase2` in `data/processed/phase2/hypotheses.json` as `registration.commit` (this file's own commit hash).
- **Status before run:** pre-registered

### H06 — Adjacent near-copy token rate

- **ID:** H06
- **Hypothesis:** Hoax/self-citation generator (approximate Timm–Schinner) explains local token copying.
- **Prediction:** Adjacent-token copy rate is generator-like: `P(rate ≥ 0.30)` under the generator.
- **Test:** One-sided greater permutation test against 10,000 global token shuffles (secondary to equivalence); 1,000 page-block bootstrap replicates.
- **Metric:** `adjacent_copy_rate` = fraction of adjacent token pairs with equal length and Hamming distance ≤ 1.
- **Threshold:** `0.30` conservative copy-rate threshold; support requires rate ≥ 0.30 and bootstrap CI lower bound > 0.30; rejection requires bootstrap CI upper bound < 0.30 on primary and a replication.
- **Split:** Same 20% held-out folio split; dev stability check; held-out pages of both replications; unmapped pages counted.
- **Decision rule:** `supported` if rate ≥ 0.30, CI `lo > 0.30`, BH `q < 0.05`, and a replication meets the support criterion; `rejected` if CI `hi < 0.30` on primary and a replication; else `inconclusive`; `unstable` on threshold-side conflict across splits/replications.
- **Date:** 2026-12-18
- **Registration commit:** Recorded at run time by `make phase2` in `data/processed/phase2/hypotheses.json` as `registration.commit` (this file's own commit hash).
- **Status before run:** pre-registered

### H07 — Section and hand word-distribution separation

- **ID:** H07
- **Hypothesis:** Word distributions cluster by section (primary) and hand (secondary) more than chance.
- **Prediction:** Page-group word distributions separate by section label more than label permutation.
- **Test:** One-sided greater permutation test against 10,000 page-label permutations; page-block bootstrap CI; standardized effect; hand secondary computed in the same permutations but excluded from BH.
- **Metric:** `section_word_separation = Σ_g (N_g/N) * JS(p_g || p_global)` over normalized words, group = `section or "unknown"`; secondary `hand_word_separation`.
- **Threshold:** Section BH `q < 0.05` with positive effect; hand secondary nominal p < 0.05 with positive effect; section replication nominal p < 0.05.
- **Split:** Same 20% held-out folio split; dev stability check; held-out pages of both replications; unmapped pages counted.
- **Decision rule:** `supported` if section `q < 0.05`, positive section effect, hand secondary p < 0.05 positive, and section replication nominal p < 0.05 (same sign); `rejected` if section observed ≤ section permutation mean on primary and both replications; else `inconclusive`; `unstable` on split/replication direction conflict.
- **Date:** 2026-12-18
- **Registration commit:** Recorded at run time by `make phase2` in `data/processed/phase2/hypotheses.json` as `registration.commit` (this file's own commit hash).
- **Status before run:** pre-registered

### H08 — Word clusters aligned with image regions (deferred)

- **ID:** H08
- **Hypothesis:** Word clusters align with image regions/categories.
- **Prediction:** Cluster assignment predicts image-derived category/region labels.
- **Test:** **Deferred** — no image-region annotations/labels exist in the frozen data.
- **Metric:** Not tested.
- **Threshold:** Not applicable; `tested: false`, status `inconclusive`, excluded from the BH family.
- **Split:** Not applicable.
- **Decision rule:** `deferred: requires image-region labels not in frozen text corpus`; no p-value is fabricated.
- **Date:** 2026-12-18
- **Registration commit:** Recorded at run time by `make phase2` in `data/processed/phase2/hypotheses.json` as `registration.commit` (this file's own commit hash).
- **Status before run:** deferred

## Anti-goals (binding)

- **No decipherment claim** from any result, including a `supported` outcome;
  any candidate must first pass the separate `FALSIFICATION.md` P4 gate.
- No LLM output is accepted as statistical evidence or as a decipherment.
- No physical analogy (e.g. entropy/thermodynamics metaphors) is used as
  evidence.
- No claim is reported without a ledger entry and artifact path
  (`data/processed/phase2/hypotheses.json`, `LEDGER.md`, `reports/final.md`).
- The Voynich ledger is **separate from Neuralese** `CLAIMS.md`; entries are
  never mixed or cross-validated between projects.
- H04 and H08 remain deferred; they are never given fabricated p-values and
  never silently included in the Benjamini–Hochberg family.
- Controls retain their upstream licenses and are not redistributed; glyph
  comparisons across scripts/orthographies are descriptive only.
