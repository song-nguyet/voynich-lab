# Voynich Lab Phase 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Execute P3–P5 of Voynich Lab: pre-register six testable hypotheses (H01–H03, H05–H07; H04 and H08 explicitly deferred), test them on a deterministic held-out folio split against the primary transcription and both replications using permutation tests, bootstrap CIs, effect sizes and Benjamini–Hochberg FDR, record every outcome in a separate `LEDGER.md`, add the P4 falsification gate (no candidate is claimed), and ship a final report plus a one-command reproduction package.

**Architecture:** Add six small stdlib + NumPy modules under `scripts/`: `splits.py` (deterministic stratified page split), `hypothesis_stats.py` (test statistics and resampling primitives), `hypotheses.py` (six pre-registered evaluators, decision rules, BH correction, sensitivity), `phase2.py` (input loading, provenance guard, ledger and figure output, CLI), `falsification.py` (P4 candidate gate), and `final_report.py` (P5 report). `make phase2` depends on the frozen Phase 1 output `data/processed/nulls.json` and writes `data/processed/phase2/`, `LEDGER.md`, and `reports/figures/hypotheses.svg`. `make report` writes `reports/final.md`; `make reproduce` runs fetch → phase1 → phase2 → report. Raw downloads stay gitignored; all tests are offline.

**Tech Stack:** Python 3.14.10, stdlib (`unittest`, `random`, `csv`, `json`, `hashlib`, `subprocess`, `dataclasses`, `math`), NumPy 2.5.5. No pandas, scikit-learn, scipy, torch, or network access in tests.

**Spec:** `/data/user/0/ai.antigem/files/home/projects/voynich-lab/docs/superpowers/specs/2026-12-17-voynich-lab-design.md`

## Global Constraints

- Python 3.14; stdlib + NumPy only. Do not add dependencies; `requirements.txt` stays `numpy==2.5.5` (a comment may document Python 3.14).
- Tests use `unittest`; run with `python3 -m unittest discover -s tests -v`; no network. Use temporary directories and synthetic fixtures; real data is run only in Task 8.
- Determinism: all randomness uses local RNGs seeded from `seed=1` (`random.Random(seed)` or `np.random.default_rng(seed)`); never use global random state.
- **Pre-registration freeze:** `HYPOTHESES.md` MUST be committed before any real-data Phase 2 run. `make phase2` refuses to run if `HYPOTHESES.md` is untracked or modified, and records the last git commit touching it (`git log -1 --format=%H -- HYPOTHESES.md`) plus its SHA-256 in `hypotheses.json`. Never edit a test definition after seeing real Phase 2 results; anything new goes in a future registry version.
- Statistics defaults: 10,000 permutations/resamples, 1,000 page-block bootstrap replicates, `seed=1`. Bootstrap uses the same bias-shifted page-block percentile interval as Phase 1 (`estimate`, `mean`, `bias = mean - estimate`, `raw_lo/raw_hi`, `lo = raw_lo - bias`, `hi = raw_hi - bias`) and records the method string. Permutation p-values use the `+1` correction: `(extremes + 1) / (n_perm + 1)`.
- Exactly **six primary hypothesis p-values** enter the Benjamini–Hochberg family, in fixed order: `H01, H02, H03, H05, H06, H07`. H07's hand statistic is secondary and is not in the BH family. H04 and H08 are deferred before testing and marked `tested: false`.
- Decision statuses are only `supported`, `rejected`, `inconclusive`, `unstable`. If primary and replication disagree in direction/conclusion, or dev and held-out directions disagree, status is `unstable`. No result is allowed in `LEDGER.md` without an artifact path.
- `LEDGER.md` is separate from Neuralese `CLAIMS.md`; never copy Voynich entries into `CLAIMS.md` or Neuralese claims into `LEDGER.md`.
- All JSON is strict (`allow_nan=False`), UTF-8, sorted keys, indent 2; outputs contain only JSON-native types (cast NumPy scalars).
- Raw data and downloaded controls remain in gitignored `data/raw/`; never commit PDFs, raw transcriptions, or UD control files. Never modify files whose bytes are pinned in `data/manifest.json`.
- No decipherment claim anywhere. H04/H08 are not tested with missing data; absence of a finding is reported as `inconclusive`/`rejected`, not as a decipherment.

## Hypothesis Registry (pre-register verbatim in Task 4)

Shared split for every test: deterministic 20% held-out pages (folio sides) of `ZL3b-n`, stratified by dominant `(section, hand)` per page, `seed=1`, as defined in Task 1. Primary decision split = held-out 20%; development 80% and each replication's held-out pages are stability checks; replication pages absent from the primary split are excluded and counted. All normalized tokens are used (same tokenization as Phase 1); sensitivity excluding `uncertain=1` tokens is reported descriptively and does not change the status.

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

**BH family:** `benjamini_hochberg([p_H01, p_H02, p_H03, p_H05, p_H06, p_H07])`, `alpha = 0.05`. H02 uses its two-sided compatibility p; H06 uses its one-sided greater order-dependence p for BH while threshold rejection uses the equivalence CI rule above. `H04`/`H08` never enter the family. `H07` hand p is reported in `secondary`, not in BH.

---

## Review Focus

- **Pre-registration integrity:** `HYPOTHESES.md` must be committed before the real run; dirty/untracked file abort with `PreregistrationError`; `hypotheses.json` records the exact commit touching it and SHA-256.
- **No leakage:** split by whole pages/folio sides, never tokens/loci within a page; replication pages missing from the primary split are excluded and counted; dev and held-out are disjoint and exhaust the pages.
- **Permutation correctness:** fixed seeded RNG, exact-size/statistic-recomputing permutations, `+1` correction, one-sided vs two-sided declared per hypothesis, arrays stored only as summaries (not giant null lists), strict JSON.
- **Multiple testing:** BH covers exactly the six primary p-values in fixed order; H07 hand and deferred hypotheses are not silently added to or dropped from the family.
- **Thresholds are falsifiable:** H06 rejection requires the bootstrap upper CI < 0.30; H02 compatibility requires both CI inside control range; non-significant H03 is `inconclusive`, not `rejected`; `unstable` wins on conflicting directions/splits/replications.
- **Separation and honesty:** `LEDGER.md` explicitly says it is not Neuralese `CLAIMS.md`; every row has an artifact; H04/H08 are recorded as deferred; no text says the manuscript is deciphered; controls caveat (orthographic punctuation/occasional foreign-script tokens) stays visible.

---

### Task 1: Deterministic stratified folio split

**Files:**
- Create: `scripts/splits.py`, `tests/test_splits.py`

**Interfaces:**
- `page_strata(records: Sequence[TokenRecord]) -> dict[str, str]` — for each page, dominant `f"{section or 'unknown'}|{hand or 'unknown'}"` by token count; ties resolved by lexicographically smallest stratum string.
- `stratified_page_split(records: Sequence[TokenRecord], holdout_fraction: float = 0.2, seed: int = 1) -> dict[str, str]` — maps every page to `"dev"` or `"heldout"`.
- `split_summary(records: Sequence[TokenRecord], page_to_split: Mapping[str, str]) -> dict[str, object]` — page counts and token counts per split, plus per-stratum page counts.
- `partition_records(records: Sequence[TokenRecord], page_to_split: Mapping[str, str]) -> dict[str, list[TokenRecord]]` — keys `dev`, `heldout`, `unmapped`; preserves original record order; records on pages not in the mapping go to `unmapped` (used for replication pages absent from primary).
- `write_split_manifest(records: Sequence[TokenRecord], page_to_split: Mapping[str, str], path: Path, *, seed: int, holdout_fraction: float) -> dict[str, object]` — writes `data/processed/phase2/split.json` (`schema_version: "voynich-split/1.0"`) with sorted `pages` entries `{split, stratum}`, `counts`, `seed`, `holdout_fraction`, and returns the dict.

**Rules:**
- Stratum counts use all pages sorted; iterate strata in lexicographically sorted order using one local `rng = random.Random(seed)` per call, call `rng.shuffle(sorted_pages)` for each stratum; `holdout_count = max(1, int(round(holdout_fraction * n)))` when `n >= 2`, else `0`; the first `holdout_count` shuffled pages are `"heldout"`, the rest `"dev"`. If no page is held out overall (all strata singletons), force the lexicographically last sorted page to `"heldout"`.
- Empty `records` returns `{}`; summary returns zero counts; no crash.
- Do not mutate `TokenRecord` or use global random.

- [ ] **Step 1: Write failing tests in `tests/test_splits.py`**

Required test cases:
- `test_split_deterministic_and_disjoint`: synthetic records on 10 pages across 2 strata; same call twice yields identical dict; every page assigned; `dev` and `heldout` disjoint and union equals page set.
- `test_stratified_holds_at_least_one_page_per_multi_page_stratum`: a stratum with 4 pages gets `round(0.2*4)=1` held-out; a singleton stratum gets `0`; assert exact page set chosen by the documented RNG rule.
- `test_page_stratum_uses_dominant_and_tie_breaks`: page with 3 herbal/hand1 tokens and 1 biological/hand2 token → `herbal|1`; tie → lexicographically smallest.
- `test_partition_unmapped_records`: replication records include a page absent from mapping; it goes to `unmapped`, order preserved.
- `test_manifest_roundtrip`: `write_split_manifest` creates parent dirs and writes JSON with sorted pages, `counts`, and schema; reloaded dict equals returned dict.
- `test_empty_records`: empty input returns empty mapping and zero summary counts.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_splits -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.splits'`.

- [ ] **Step 3: Implement `scripts/splits.py`**

Implement the interfaces exactly; use `pathlib.Path`, UTF-8, `json.dumps(..., indent=2, sort_keys=True, allow_nan=False) + "\n"`. Add module docstring explaining page = folio side and stratum = dominant section/hand.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_splits -v`
Expected: `OK` (6 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/splits.py tests/test_splits.py
git -c user.name='Voynich Lab' -c user.email='voynich-lab@localhost' commit -m "feat: add deterministic stratified folio split for Phase 2"
```

---

### Task 2: Hypothesis statistical primitives

**Files:**
- Create: `scripts/hypothesis_stats.py`, `tests/test_hypothesis_stats.py`

**Interfaces:**
- `permutation_summary(observed: float, null_draws: Sequence[float], alternative: str = "two-sided") -> dict[str, object]`
  - `alternative` is `"two-sided"`, `"greater"`, or `"less"`; raises `ValueError` otherwise or on empty `null_draws`.
  - `"greater"`: `(count(null >= observed) + 1) / (n + 1)`; `"less"`: `(count(null <= observed) + 1) / (n + 1)`; `"two-sided"`: `(count(|null - null_mean| >= |observed - null_mean|) + 1) / (n + 1)`.
  - Returns `n_perm`, `alternative`, `p_value`, `null_mean`, `null_sd`, `standardized_effect` (`(observed - null_mean) / null_sd` if `null_sd > 1e-12 * max(1, |observed|, |null_mean|)` else `None`), `min`, `max`.
- `page_word_pair_count(records: Sequence[TokenRecord]) -> float`
  - Group normalized tokens by `record.page`; return `Σ_page Σ_token C(count, 2)` as float.
- `periodicity_score(glyphs: Sequence[str], max_period: int = 20) -> tuple[float, int]`
  - For each `p` in `2..min(max_period, len(glyphs))`, compute mutual information (bits) between `index % p` and glyph identity: `Σ_{r,g} (n_{r,g}/N) log2((n_{r,g} * N) / (n_r * n_g))`, skipping zero cells. Return `(max_score, best_p)`; tie within `1e-12` picks smallest `p`. If sequence too short (`len < 2` or `max_period < 2`), return `(0.0, 0)`.
- `adjacent_copy_rate(tokens: Sequence[str]) -> float`
  - Fraction of adjacent pairs `(i-1, i)` with `len(a) == len(b)` and Hamming distance ≤ 1 (equality included); return `0.0` if `len(tokens) < 2`.
- `section_word_separation(records: Sequence[TokenRecord], label_field: str = "section") -> float`
  - Group by `getattr(record, label_field) or "unknown"`; build word distributions over all normalized tokens; global distribution; return `Σ_g (N_g / N) * JS(p_g || p_global)` using `scripts.stats.js_divergence` (treat mappings/counts correctly; JS is in bits as in existing code). Return `0.0` if empty.
- `bootstrap_records_statistic(records: Sequence[TokenRecord], statistic_fn: Callable[[Sequence[TokenRecord]], float], n_boot: int = 1000, seed: int = 1) -> dict[str, object]`
  - Group records by sorted page; resample pages with replacement (`np.random.default_rng(seed)`); concatenate records; call `statistic_fn`; compute `estimate`, `mean`, `bias = mean - estimate`, `raw_lo`, `raw_hi` (2.5/97.5 percentiles), `lo = raw_lo - bias`, `hi = raw_hi - bias`, `sd` (sample), `n_boot`, `seed`, `unit: "page"`, `method: "bias-shifted page-block percentile bootstrap"`. If no records or `n_boot <= 0`, return zeroed structure with empty-safe values.
- `glyph_multinomial_null(control_glyph_counts: Mapping[str, Mapping[str, int]], target_glyph_total: int, n_resamples: int = 10000, seed: int = 1) -> dict[str, object]`
  - For each control language sorted, split `n_resamples` evenly (first languages get remainder) and draw `rng.multinomial(target_glyph_total, probabilities)`; compute `index_of_coincidence = Σ n(n-1)/(G(G-1))` and `entropy_glyph` (Shannon bits) for each draw; return concatenated lists under keys `index_of_coincidence`, `entropy_glyph`, plus `languages`, `total`, `seed`. Use probabilities from control glyph counts (sorted glyph keys). Deterministic; test with `n_resamples=1000` small.
- `permute_page_labels(pages: Sequence[str], labels: Sequence[str], n_perm: int, seed: int) -> list[list[str]]` (or generator) maybe not needed as public; document that permutation helpers are implementable with local NumPy RNG inside evaluators. Keep public surface minimal.

**Rules:**
- No `np.ndarray` in returned JSON: convert to Python floats/ints.
- Numerical tolerances: zero variance effect size `None`; entropy computations return `0.0` for single glyph.
- Tests must use small `n_perm` / `n_boot` (e.g., 99 / 20) except one deterministic 1000-resample multinomial test that still runs in <1s.

- [ ] **Step 1: Write failing tests in `tests/test_hypothesis_stats.py`**

Required test cases:
- `test_permutation_summary_three_alternatives`: fixed null `[0,1,2,3,4]`, observed `4`: greater p `(1+1)/6`, less p `(5+1)/6`, two-sided p computed by documented formula; `standardized_effect` equals `(4-2)/sd`.
- `test_permutation_summary_rejects_bad_inputs`: wrong alternative and empty null raise `ValueError`.
- `test_page_word_pair_count`: two pages `[["a","a","b"],["a","c"]]` → `1` (page 1 pair `a,a`; page 2 no pairs); empty → `0`.
- `test_periodicity_score_detects_period_two`: `list("abababab...")` length 40 → `best_period == 2` and score ≈ `1.0` bits; `["a"]` → `(0.0, 0)`; a balanced random synthetic sequence scores lower.
- `test_adjacent_copy_rate_equal_and_hamming_one`: `["abc","abc","abd","xyz"]` → 2/3 adjacent pairs match ≤1 (pairs: equal, hamming1, mismatch) `≈ 0.6667`; single token → `0.0`.
- `test_section_word_separation_structure`: disjoint vocab by section gives positive separation; same vocab identical distributions gives `0.0`; label field `"hand"` works.
- `test_bootstrap_records_statistic_deterministic`: synthetic records on pages; same seed yields identical dict; keys `estimate`, `lo`, `hi`, `raw_lo`, `raw_hi`, `bias`, `mean`, `sd`, `method`; `mean - estimate == bias` within tolerance.
- `test_glyph_multinomial_null_matches_metrics`: one control `{"a":1,"b":1}`, target 100, `n_resamples=500`, seed 1; lengths 500; IC values between 0 and 1; mean IC near 0.5 (for 2 equally likely glyphs, expected IC ≈ (n-1)/(2n-...)? assert `0.45 < mean < 0.55`), mean entropy near ~1 bit (assert `0.85 < mean < 1.0`); repeated call identical.
- `test_standardized_effect_none_when_constant_null`: `null_draws=[1.0,1.0,1.0]` → `standardized_effect is None`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_hypothesis_stats -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.hypothesis_stats'`.

- [ ] **Step 3: Implement `scripts/hypothesis_stats.py`**

Use `scripts.stats.js_divergence`, `scripts.stats.shannon_entropy` helpers; implement vectorized `periodicity_score` loops over periods with `np.bincount` or `Counter` (small tests); implement permutation null generation in evaluator modules, not here. Keep everything pure and offline.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_hypothesis_stats -v`
Expected: `OK` (9 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/hypothesis_stats.py tests/test_hypothesis_stats.py
git -c user.name='Voynich Lab' -c user.email='voynich-lab@localhost' commit -m "feat: add hypothesis statistics primitives"
```

---

### Task 3: Hypothesis evaluators, decisions, and BH family

**Files:**
- Create: `scripts/hypotheses.py`, `tests/test_hypotheses.py`

**Interfaces:**
- Constants: `HYPOTHESIS_IDS = ("H01", "H02", "H03", "H05", "H06", "H07")`, `DEFERRED_IDS = ("H04", "H08")`, `ALPHA = 0.05`, `N_PERM = 10000`, `N_BOOT = 1000`, `SEED = 1`, `H06_COPY_RATE_THRESHOLD = 0.30`, `H07_HAND_ALPHA = 0.05`.
- `run_hypothesis_suite(primary_records: Sequence[TokenRecord], replication_records: Mapping[str, Sequence[TokenRecord]], page_split: Mapping[str, str], control_tokens: Mapping[str, Sequence[str]], nulls_report: Mapping[str, object], *, n_perm: int = N_PERM, n_boot: int = N_BOOT, seed: int = SEED, include_sensitivity: bool = True) -> dict[str, object]`
  - Returns `{"schema_version": "voynich-hypotheses/1.0", "seed": seed, "n_perm": n_perm, "n_boot": n_boot, "alpha": ALPHA, "hypotheses": {...}, "bh": {...}, "split": {...}}`.
  - `hypotheses` has keys `H01,H02,H03,H04,H05,H06,H07,H08` in sorted order. Each tested hypothesis dict contains: `id`, `tested: True`, `status`, `reason`, `primary` (observed statistic, `p_value`, `q_value`, `effect_size`, `bootstrap_ci`, `n_perm`, `null_mean`, `null_sd`, optional `secondary`), `split_checks` (`dev` observed/p/direction_consistent), `replications` (`{name: {observed, p_value, direction, criterion_met, unmapped_tokens, criterion_note}}`), `sensitivity_exclude_uncertain` (`observed`, `p_value`, `direction_consistent`, `note`) when `include_sensitivity=True`, and `artifact` (string set by caller or `"data/processed/phase2/hypotheses.json"` default).
  - Deferred entries: `{"id": "H04"/"H08", "tested": False, "status": "inconclusive", "reason": "deferred: ...", ...}` with no fabricated p-values; they have `artifact`.
  - `bh`: `{"method": "benjamini-hochberg", "alpha": 0.05, "ids": [...], "p_values": {...}, "q_values": {...}}` computed over exactly the six primary IDs in fixed order using `scripts.stats.benjamini_hochberg`; attach q to each primary result.
  - `split`: primary dev/heldout token counts and replication held-out/unmapped counts.
- `decide_status(hypothesis_id: str, payload: Mapping[str, object]) -> tuple[str, str]` (pure helper used by evaluators; returns `(status, reason)`).
- `render_ledger_markdown(result: Mapping[str, object]) -> str`:
  - Starts with `# Voynich hypothesis ledger` and the exact sentence: `This ledger records Voynich Lab Phase 2 results and is separate from the Neuralese CLAIMS.md ledger; entries are not cross-validated between projects.`
  - Table columns: `ID | Status | Primary split | Primary test | p | q | Effect | 95% CI | Replication | Artifact | Caveat`.
  - Include deferred H04/H08 rows with `tested: false`, status `inconclusive`, and full deferred reason.
  - Include summary counts by status and the pre-registered caveat that failure to reject is not proof and that no claim of decipherment is made.
- `render_hypotheses_markdown(result: Mapping[str, object]) -> str`: compact summary table of statuses/effects for `data/processed/phase2/hypotheses.md` (same honesty footer).
- `render_effect_svg(result: Mapping[str, object], width: int = 720, height: int = 360) -> str`: deterministic SVG bar/point chart of standardized effects (`primary.effect_size`) with zero line and hypothesis labels; handle `None` effects with text `n/a`; include `<svg`, labels, and `<polyline>` or `<rect>`.

**Decision rules (implement exactly as table above; expose reason strings):**
- Status precedence: if `split_checks.heldout_dev_direction_consistent is False` OR any replication decision/direction conflicts with primary for a hypothesis where a criterion is defined → `unstable`. Else evaluate support/reject criteria; otherwise `inconclusive`.
- H01: two-sided p; supported if `observed > null_mean`, `q < 0.05`, `bootstrap_ci.lo > 0`; rejected if `observed < null_mean`, `q < 0.05`, `bootstrap_ci.hi < 0`; replication criterion: held-out observed > null mean and one-sided p (computed from the two-sided/permutation? use one-sided `greater` p on replication) `< 0.05`.
- H02: primary `index_of_coincidence` two-sided p from pooled multinomial control null; secondary `entropy_glyph`. Supported if observed and bootstrap CI both inside central 95% interval of pooled control draws for both metrics AND replication also inside; rejected if `q < 0.05` (IC) and replication outside same side nominal p `< 0.05`; else inconclusive. (If observed outside on one metric and inside on another, inconclusive.)
- H03: one-sided greater; supported if `q < 0.05` and a replication has same `best_period` and nominal p `< 0.05`; never rejected by pre-registration; non-significant → inconclusive; significant with conflicting peaks across splits/replications → unstable.
- H04/H08: always deferred `inconclusive`, `tested: false`, excluded from BH.
- H05: one-sided less; controls balanced via `sample_tokens(control_tokens[lang], n_heldout_tokens, seed=1)` and `token_metrics`; `cohens_d = (obs - mean(control_values)) / stdev(control_values)` (if sd > 0 else None); generator means from `nulls_report["models"][name]["summary"]["metrics"]["entropy_glyph_conditional"]["mean"]` for `grille_generate` and `self_citation`; supported if `q < 0.05`, `obs < min(control_values)`, `cohens_d is not None and cohens_d <= -1.0`, and nearest generator mean closer than control mean; replication criterion: nominal one-sided less p `< 0.05` and observed below control mean; otherwise inconclusive.
- H06: `adjacent_copy_rate`; bootstrap CI; one-sided greater permutation p vs token shuffle; supported if `rate >= 0.30`, CI `lo > 0.30`, `q < 0.05`; rejected if CI `hi < 0.30` on primary and a replication (same condition in replication); else inconclusive; direction conflict where one split `<0.30` CI and another `>0.30` CI → unstable.
- H07: one-sided greater; `section_word_separation` primary; `hand_word_separation` secondary (same permutations different labels; secondary p reported, not BH); supported if section `q < 0.05`, positive effect, hand nominal p `< 0.05` positive, and section replication nominal p `< 0.05`; rejected if section observed ≤ section null mean on primary and both replications; else inconclusive.
- All p-values for BH are computed on primary held-out split; replication is only a consistency check and never enters BH.
- Sensitivity: rerun evaluator on primary held-out records filtered to `uncertain == False` with same `n_perm`/`n_boot`/seed; record result but do not alter status; if no tokens remain, record `observed: None`, `note: "no tokens after uncertain filter"`.

**Permutation implementation rules:**
- H01 null: map each record to a token ID; for each permutation, shuffle the token ID list with local RNG, assign shuffled IDs to record positions (page membership fixed by record list), compute `page_word_pair_count`; chunked NumPy or Python is acceptable, but default 10,000 must finish in under ~2 minutes on the ~8k held-out tokens. Tests use `n_perm=199`.
- H02 null: use `glyph_multinomial_null` with each control's glyph counts, target total = held-out glyph total, `n_resamples=n_perm`, seed; compute central 95% intervals using `np.percentile(..., [2.5, 97.5])`; compute two-sided empirical p for each metric via `permutation_summary(..., alternative="two-sided")` (note: this formula treats null distribution symmetrically around its mean; acceptable pre-registered compatibility test).
- H03 null: `word_initial_glyphs = [token[0] for token in tokens if token]`; for each permutation shuffle glyph array with local RNG, recompute `periodicity_score`; one-sided greater; keep best period observed; default 10,000 on ~7.8k glyphs must finish under ~3 minutes (use integer glyph IDs and chunked NumPy bincounts; document choice).
- H05 null: for each permutation, shuffle glyphs within each token independently (`rng.permutation` per token is too slow; implement length-grouped chunked NumPy or a seeded per-token shuffle; default run under ~3 minutes) and compute `entropy_glyph_conditional`; one-sided less. Do not import `shuffle_glyphs_within_words` per token in a Python loop for 10k if too slow; if using an optimized vectorized version, add a unit test that a single deterministic seed matches a reference shuffle for a small fixture.
- H06 null: shuffle token list globally with local RNG (`np.random.default_rng` index permutation) 10,000 times, compute `adjacent_copy_rate`; one-sided greater; page bootstrap via `bootstrap_records_statistic`.
- H07 null: map records to pages, build each page's word-count vector over sorted vocabulary; permute labels among pages `n_perm` times; compute weighted JS separation from aggregated group counts; one-sided greater; hand secondary same loop with hand labels (optimize by precomputing page-word matrix). Tests use `n_perm=99`.
- All evaluators must accept tiny synthetic datasets without division-by-zero crashes; return `None`/`0.0` appropriately and test edge cases.

- [ ] **Step 1: Write failing tests in `tests/test_hypotheses.py`**

Required test cases:
- `test_suite_has_all_eight_ids_and_deferred` on tiny synthetic records (3 pages, sections/hands, 2 transcriptions) with `n_perm=49`, `n_boot=10`, `include_sensitivity=True`: keys exactly `H01..H08`; H04/H08 `tested is False`, `status == "inconclusive"`, reasons contain `deferred`; tested IDs have `tested is True`, required fields (`status`, `primary`, `split_checks`, `replications`, `primary["bootstrap_ci"]`, `artifact`).
- `test_bh_family_exactly_six_in_fixed_order`: `bh["ids"] == ["H01","H02","H03","H05","H06","H07"]`; `q_values` match `benjamini_hochberg` on the six primary p-values; H07 hand p is under `secondary`, not in `bh`.
- `test_deterministic_same_seed_and_strict_json`: calling twice with same args produces equal `json.dumps(result, sort_keys=True, allow_nan=False)`; no `NaN`/`Infinity`; all values JSON-native.
- `test_decide_status_supported_rejected_inconclusive_unstable`: call pure `decide_status` with synthetic payloads for H01/H03/H06 to check each status mapping and precedence (split/replication conflict → unstable; H03 non-significant → inconclusive; H06 CI upper < 0.30 → rejected; H01 positive significant → supported).
- `test_h06_threshold_rejection_rule`: synthetic tokens all near-copies (`["abc","abd","abe",...]`) gives high rate and no rejection; random/distant tokens (`["abc","xyz","lmn",...]`) low rate; synthetic payload with CI upper 0.12 → rejected.
- `test_sensitivity_filters_uncertain`: synthetic record with `uncertain=True` changes sensitivity observed or note while primary status unchanged.
- `test_ledger_contains_separation_and_deferred`: `render_ledger_markdown(result)` includes the separation sentence, H04/H08 deferred rows, status counts, no phrase `"we deciphered"`.
- `test_effect_svg_writes_markup`: `render_effect_svg` returns string starting `<svg`, contains H01 label and `n/a` when effects missing.
- `test_replication_unmapped_counted`: replication missing one primary page in split → `replications[name]["unmapped_tokens"] > 0` and no crash.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_hypotheses -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.hypotheses'`.

- [ ] **Step 3: Implement `scripts/hypotheses.py`**

Implement constants, evaluators, `decide_status`, `run_hypothesis_suite`, renderers. Reuse `scripts.hypothesis_stats`, `scripts.stats.benjamini_hochberg`, `scripts.compare.token_metrics`/`sample_tokens`, `scripts.splits.partition_records`. Keep functions small and pure where possible; isolate slow permutation loops in helper functions. Do not read real files inside suite; inputs are passed in.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_hypotheses -v`
Expected: `OK` (8 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/hypotheses.py tests/test_hypotheses.py
git -c user.name='Voynich Lab' -c user.email='voynich-lab@localhost' commit -m "feat: add pre-registered Phase 2 hypothesis evaluators"
```

---

### Task 4: Freeze pre-registration and falsification checklist documents

**Files:**
- Create: `HYPOTHESES.md`, `FALSIFICATION.md`, `tests/test_docs.py`

**Rules for `HYPOTHESES.md` (must be written before any real Phase 2 run):**
- Header states: `# Voynich Lab — Pre-registered hypotheses (Phase 2)`, registration date `2026-12-18`, and that `HYPOTHESES.md` is committed before running on real data; the exact registration commit hash is recorded by `make phase2` in `data/processed/phase2/hypotheses.json` (`registration.commit`) because a file cannot contain its own commit hash.
- Include the full registry table from this plan (H01–H08) with each entry containing: ID, hypothesis, prediction, test, metric, threshold, split, decision rule, date `2026-12-18`, registration commit reference, and status before run (`pre-registered` / `deferred`).
- State the shared statistical protocol: split algorithm/seed/fraction; held-out primary decision split; dev stability sign check; replication rule; 10,000 permutations, 1,000 bias-shifted page-block bootstrap, seed 1; BH FDR family exactly six IDs; effect sizes; sensitivity excluding uncertain tokens is descriptive only; status definitions; unstable precedence; no post-hoc changes.
- State H04/H08 deferred reasons and that they are not part of BH.
- Add anti-goals: no decipherment claim, no LLM output as evidence, no physical analogy, no claim without ledger artifact, no mixing with Neuralese `CLAIMS.md`.

**Rules for `FALSIFICATION.md`:**
- Document the seven P4 criteria from the spec: (1) translates majority of text, not just a few lines; (2) consistent across sections and Currier A/B; (3) predicts info not used to fit (tree labels, zodiac, proper names, events); (4) survives ≥2 transcriptions; (5) reproducible code/data; (6) ≥1 independent expert review; (7) failing any criterion records a negative result and forbids calling it “deciphered”.
- State Phase 2 has **no candidate**; the gate is implemented in Task 5 and not invoked on a claim.
- Include a checklist table with all 7 criteria and "required evidence" column.

- [ ] **Step 1: Write failing doc tests in `tests/test_docs.py`**

Required test cases:
- `test_hypotheses_has_all_ids_and_fields`: file exists; contains `H01` through `H08`; for H01,H02,H03,H05,H06,H07 contains each required field marker (`ID`, `Hypothesis`, `Prediction`, `Test`, `Metric`, `Threshold`, `Split`, `Decision rule`, `Date`, `Registration commit`); contains `2026-12-18`; contains `H04` and `H08` with `deferred`; mentions `10,000`, `1,000`, `Benjamini`, `separate from Neuralese`.
- `test_falsification_has_seven_criteria_and_no_candidate`: contains criteria 1–7 keywords, `independent expert`, `no candidate`, `not`/`negative`, and checklist table rows.
- `test_docs_do_not_claim_decipherment`: neither doc contains `"we deciphered"`, `"has been deciphered"`, `"solved the Voynich"` (case-insensitive).

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_docs -v`
Expected: FAIL with `FileNotFoundError` / missing files.

- [ ] **Step 3: Write `HYPOTHESES.md` and `FALSIFICATION.md`**

Follow the rules above. Commit these files BEFORE Task 8; no test code can run real data in Tasks 1–7.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_docs -v`
Expected: `OK` (3 tests).

- [ ] **Step 5: Commit**

```bash
git add HYPOTHESES.md FALSIFICATION.md tests/test_docs.py
git -c user.name='Voynich Lab' -c user.email='voynich-lab@localhost' commit -m "docs: pre-register Voynich Phase 2 hypotheses and falsification gate"
```

Record this commit hash (`git log -1 --format=%H -- HYPOTHESES.md`) in the execution log/README later; do not amend this commit after seeing results.

---

### Task 5: P4 falsification gate implementation

**Files:**
- Create: `scripts/falsification.py`, `tests/test_falsification.py`

**Interfaces:**
- `REQUIRED_EVIDENCE = ("majority_translation", "cross_section_currier_consistency", "out_of_sample_predictions", "two_transcription_survival", "reproducible_artifact", "independent_expert_review")`
- `evaluate_candidate(record: Mapping[str, object]) -> dict[str, object]`
  - Returns `{"passed": bool, "criteria": {...}, "missing": [...], "verdict": "candidate" | "negative", "allowed_label": "decipherment candidate" | "not a decipherment", "note": str}`.
  - Each required key must be a mapping with `passed: true` and a non-empty `evidence` string (URL/path/description). `independent_expert_review` additionally requires non-empty `reviewer` and `date`. Anything missing/false/non-mapping → criterion failed and listed in `missing`.
  - `passed` is True only if all six evidence criteria pass; otherwise `verdict: "negative"`, `allowed_label: "not a decipherment"`, and note says failing any criterion forbids calling it deciphered (criterion 7).
  - Never raises on arbitrary mapping input; handle `None`, wrong types gracefully (treat as failed).

- [ ] **Step 1: Write failing tests in `tests/test_falsification.py`**

Required test cases:
- `test_complete_candidate_passes`: record with all six keys `{passed: True, evidence: "..."}`, expert with reviewer/date → `passed True`, `verdict "candidate"`, `allowed_label "decipherment candidate"`, `missing []`.
- `test_missing_or_failed_criterion_rejects`: remove one key or set `passed False` → `passed False`, `verdict "negative"`, failed id in `missing`, `allowed_label "not a decipherment"`.
- `test_expert_review_requires_reviewer_and_date`: expert evidence without reviewer/date fails; with fields passes.
- `test_malformed_record_does_not_crash`: `{}`, `{"majority_translation": "yes"}`, and `None`-like values produce negative verdict without exception.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_falsification -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.falsification'`.

- [ ] **Step 3: Implement `scripts/falsification.py`**

Add module docstring mapping each key to the numbered P4 criteria and citing `FALSIFICATION.md`. Pure stdlib; deterministic.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_falsification -v`
Expected: `OK` (4 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/falsification.py tests/test_falsification.py
git -c user.name='Voynich Lab' -c user.email='voynich-lab@localhost' commit -m "feat: add P4 candidate falsification gate"
```

---

### Task 6: Phase 2 orchestration, provenance guard, ledger and CLI

**Files:**
- Create: `scripts/phase2.py`, `tests/test_phase2.py`, `tests/fixtures/phase2/` (small IVTFF transcription fixture and minimal `nulls.json` if needed; reuse `tests/fixtures/controls/sample.conllu` and `tests/fixtures/phase1/` where possible)
- Modify: `tests/test_pipeline.py`? No—keep Phase 1 tests untouched unless adding shared fixture helper; prefer self-contained `tests/test_phase2.py`.

**Interfaces:**
- `class PreregistrationError(RuntimeError)`
- `registration_provenance(repo_root: Path, hypotheses_path: Path) -> dict[str, object]`
  - Runs `git -C repo_root status --porcelain -- <relative hypotheses path>`; if output non-empty or file untracked/modified → raise `PreregistrationError`.
  - Runs `git -C repo_root log -1 --format=%H -- <relative path>`; if empty → raise `PreregistrationError`.
  - Returns `{"commit": hash, "file": relative_path, "sha256": sha256_file(hypotheses_path)}` (reuse/sha256 implementation; `scripts.fetch.sha256_file` is available).
- `load_registered_hypotheses(path: Path) -> str` not needed; provenance hash covers content.
- `run_phase2(*, primary_path: Path, replication_paths: Sequence[Path], control_paths: Mapping[str, Path], phase1_dir: Path, out_dir: Path, ledger_path: Path, figure_path: Path, hypotheses_path: Path, repo_root: Path, n_perm: int = N_PERM, n_boot: int = N_BOOT, seed: int = SEED, require_registration: bool = True) -> dict[str, object]`
  - If `require_registration`, call `registration_provenance(repo_root, hypotheses_path)`; else `{"commit": "unverified", "file": ..., "sha256": ...}` (tests may bypass only when explicitly passed).
  - Parse `primary_path` and each replication with `parse_ivtff_file` + `iter_token_records`; read controls with `read_control_tokens`; require non-empty primary and control mapping.
  - Load `phase1_dir / "nulls.json"` and verify `models` has `grille_generate`/`self_citation` with `summary.metrics.entropy_glyph_conditional.mean`; raise `ValueError` otherwise.
  - Build `page_split = stratified_page_split(primary_records, 0.2, seed)`; write `out_dir / "split.json"` via `write_split_manifest`.
  - Call `run_hypothesis_suite(...)` with `include_sensitivity=True`.
  - Compute `input_hashes` = `{path.name: sha256_file(path)}` for primary, replication, control files (sorted keys; no raw contents); include `manifest_hash` = sha256 of `data/manifest.json`? Since `run_phase2` receives `phase1_dir`; manifest path optional; include hashes of input files passed, sufficient; Phase 1 manifest copied? Plan: include `phase1_nulls_sha256` and `input_hashes`.
  - Build final result dict:
    ```json
    {
      "schema_version": "voynich-phase2/1.0",
      "registration": {...},
      "input_hashes": {...},
      "phase1_nulls_sha256": "...",
      "split": {...},
      "hypotheses": {...},
      "bh": {...},
      "summary_counts": {"supported": 0, "rejected": 0, "inconclusive": ..., "unstable": ...}
    }
    ```
    (Set `schema_version` inside suite or override to `voynich-phase2/1.0`; document exact schema in module docstring; ensure deferred entries counted in summary).
  - Write `out_dir / "hypotheses.json"` strict JSON, `out_dir / "hypotheses.md"` via `render_hypotheses_markdown`, `ledger_path` via `render_ledger_markdown`, and `figure_path` via `render_effect_svg`; create parent dirs. Do not write outside repo-relative paths except temp dirs in tests.
  - Return result.
- `main(argv: Sequence[str] | None = None) -> int`
  - Args: `--primary` (required Path), repeated `--replication` (required ≥1? enforce at least one), repeated `--control` (`LANG=PATH`, reuse parsing logic or implement local `_parse_control_specs` copied/import from pipeline? Prefer extract shared parser? Do not modify Phase 1 unless needed; implement same validation or import `_parse_control_specs` from `scripts.pipeline` is private; define local helper and test invalid), `--phase1-dir` (default `data/processed`), `--out` (required), `--ledger` (default `LEDGER.md`), `--figure` (default `reports/figures/hypotheses.svg`), `--hypotheses-file` (default `HYPOTHESES.md`), `--repo-root` (default `.`), `--skip-registration-check` (not exposed? Tests call `run_phase2` directly with `require_registration=False`; CLI always require registration). On `PreregistrationError`, `ValueError`, or exception: print `phase2 failed: <exc>` to stderr and return 1. On success print minimal line and return 0.
- `tests` can use tiny fixture IVTFF files. Use existing `tests/fixtures/phase1/ZL3b-n.txt` etc. for synthetic suite; control fixture `tests/fixtures/controls/sample.conllu`; create `tests/fixtures/phase2/nulls.json` with minimal `self_citation`/`grille_generate` summaries including `entropy_glyph_conditional` min/mean/max (and other metrics not needed) or construct in test with `tempfile`. Better create fixture in `tests/fixtures/phase2/nulls.json` for reuse. Need `HYPOTHESES.md` committed in actual repo for Task 8; tests use `require_registration=False` except provenance tests use temp git repo.

**Rules:**
- Never run `run_phase2` on real `data/raw/` in unit tests. Fixtures are tiny; pass `n_perm=49`, `n_boot=10` in tests.
- `registration_provenance` handles path outside git? Tests call in temp git repo with `git init`, config user/email, commit HYPOTHESES.md. If git unavailable, fail clearly (environment has git). Must resolve relative path using `hypotheses_path.resolve().relative_to(repo_root.resolve())`; raise `PreregistrationError` if outside repo.
- `git status --porcelain -- <path>` may output `?? HYPOTHESES.md` → error; modified → error; clean → okay.
- Deterministic ordering in JSON and summaries; include `tested` and deferred counts.
- No `date` timestamps inside deterministic JSON (or if included use provided? Keep deterministic by excluding wall-clock time; registration date is in HYPOTHESES.md only). This allows hash reproduction.

- [ ] **Step 1: Write failing tests in `tests/test_phase2.py`**

Required test cases:
- `test_registration_provenance_requires_clean_commit`: create temp dir, `git init`, write `HYPOTHESES.md`, `git add`/commit; `registration_provenance(tmp, tmp/"HYPOTHESES.md")` returns 40-char commit hex and matching `sha256_file`; modify file → raises `PreregistrationError`; untracked repo without commit → raises.
- `test_run_phase2_writes_outputs_and_schema`: temp dir with fixture transcriptions, control sample, minimal `nulls.json` in temp phase1 dir; `run_phase2(..., require_registration=False, n_perm=49, n_boot=10)` returns dict; files `split.json`, `hypotheses.json`, `hypotheses.md`, ledger, figure exist; reloaded JSON equals returned dict (sort keys/float tolerance exact); `schema_version == "voynich-phase2/1.0"`; `hypotheses` has 8 ids, H04/H08 `tested False`; `bh.ids` exactly six; ledger contains separation sentence and deferred rows; figure starts `<svg`.
- `test_run_phase2_strict_json_and_deterministic`: run twice in separate temp out dirs with same inputs/seed; `hypotheses.json` bytes identical; `json.loads` succeeds, no `NaN`/`Infinity` strings; `summary_counts` totals sum to 8 (tested + deferred) or documented count.
- `test_run_phase2_missing_nulls_raises`: phase1 dir without `nulls.json` or missing required generator summary raises `ValueError`.
- `test_cli_success_and_error`: subprocess/`main` with fixture args and `--skip` not available; CLI requires git provenance; easiest test CLI invalid control spec returns 1 and stderr `phase2 failed:`; test `main([...])` with a temp git repo as `--repo-root` and fixture paths returns 0. Use `redirect_stderr`.
- `test_input_hashes_and_registration_fields`: result `input_hashes` contains primary/replication/control filenames with 64-hex hashes; registration has `commit` and `sha256`.
- `test_replication_unmapped_pages_counted`: fixture replication missing a page present in primary split → result split/replications records unmapped count.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_phase2 -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.phase2'`.

- [ ] **Step 3: Implement `scripts/phase2.py` and fixture**

Implement interfaces and docstring schema. Use `scripts.fetch.sha256_file` (no network) and `scripts.splits.write_split_manifest`. Make CLI help clear (`Run the Voynich Lab Phase 2 hypothesis pipeline.`). Ensure error handling returns nonzero.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_phase2 -v`
Expected: `OK` (6 tests). Tests must finish in under ~30 seconds with small `n_perm`.

- [ ] **Step 5: Commit**

```bash
git add scripts/phase2.py tests/test_phase2.py tests/fixtures/phase2
git -c user.name='Voynich Lab' -c user.email='voynich-lab@localhost' commit -m "feat: add Phase 2 pipeline with provenance guard and ledger output"
```

---

### Task 7: Final report renderer and reproduction package

**Files:**
- Create: `scripts/final_report.py`, `tests/test_final_report.py`, `reproduce.sh`
- Modify: `Makefile`, `requirements.txt`, `README.md`

**Interfaces:**
- `render_final_markdown(phase1_dir: Path, phase2_dir: Path, manifest_path: Path) -> str`
  - Loads `baseline.json`, `reconciliation.md` or reconciliation JSONs, `hypotheses.json`, `manifest.json`; renders Markdown with exactly these H2 sections (tests check substrings):
    - `## 1. Objective and scope` — states no decipherment claim and scope P0–P5.
    - `## 2. Data and provenance` — manifest source counts (12 total, 11 ok, 1 error Yale 403 noted), raw gitignored, input hashes, registration commit/hash.
    - `## 3. Methods` — IVTFF parsing, reconciliation, baseline, nulls, controls (5 UD controls + license caveat), stratified 80/20 split, permutation 10,000, bootstrap 1,000, BH family 6, replication, sensitivity, H04/H08 deferred.
    - `## 4. Results` — Phase 1 key numbers from `baseline.json` (tokens, types, glyph/conditional/word entropy, IC, Zipf, reconciliation summary), Phase 2 hypothesis table (status, primary p/q, effect, CI, replication) including deferred and negative results; reference `reports/figures/hypotheses.svg`.
    - `## 5. Falsification gate (P4)` — no candidate; gate in `scripts/falsification.py` and criteria in `FALSIFICATION.md`; criterion 7 rule.
    - `## 6. Limitations and caveats` — transcription instability/reconciliation; controls keep orthographic punctuation/occasional foreign-script tokens, glyph comparisons descriptive; held-out split small; bootstrap bias caveat; approximate generators; no independent expert review; external reproductions 0; no claim from null compatibility.
    - `## 7. Reproduction` — commands `make test`, `make phase1`, `make phase2`, `make report`, `make reproduce`; environment Python 3.14 + NumPy 2.5.5; seeds; ledger separate from Neuralese `CLAIMS.md`.
    - `## 8. Ledger` — link to `LEDGER.md`, summary counts by status, statement no claim without ledger artifact.
  - Escapes Markdown table pipes; handles missing hypothesis entries gracefully (render `n/a`) but real artifacts complete.
- `write_final_report(phase1_dir: Path, phase2_dir: Path, manifest_path: Path, out_path: Path) -> str`: writes UTF-8, creates parent dirs, returns markdown.
- CLI `main(argv=None)`: args `--phase1-dir` default `data/processed`, `--phase2-dir` default `data/processed/phase2`, `--manifest` default `data/manifest.json`, `--out` default `reports/final.md`; returns 0/1 with stderr error.

**Makefile changes:**
```make
.PHONY: test fetch phase1 phase2 report reproduce clean

test:
	python3 -m unittest discover -s tests -v

fetch:
	# --allow-fail keeps recorded HTTP 403 (Yale IIIF) as status=error while
	# still enforcing hash checks on every source that downloads.
	python3 -m scripts.fetch --sources data/sources.json --raw-dir data/raw --manifest data/manifest.json --allow-fail

phase1:
	python3 -m scripts.pipeline \
		--primary data/raw/transcriptions/ZL3b-n.txt \
		--replication data/raw/transcriptions/IT2a-n.txt \
		--replication data/raw/transcriptions/RF1b-er.txt \
		--control lat=data/raw/controls/la_proiel-ud-test.conllu \
		--control ita=data/raw/controls/it_isdt-ud-dev.conllu \
		--control deu=data/raw/controls/de_gsd-ud-dev.conllu \
		--control heb=data/raw/controls/he_htb-ud-test.conllu \
		--control arb=data/raw/controls/ar_padt-ud-test.conllu \
		--out data/processed

phase2:
	python3 -m scripts.phase2 \
		--primary data/raw/transcriptions/ZL3b-n.txt \
		--replication data/raw/transcriptions/IT2a-n.txt \
		--replication data/raw/transcriptions/RF1b-er.txt \
		--control lat=data/raw/controls/la_proiel-ud-test.conllu \
		--control ita=data/raw/controls/it_isdt-ud-dev.conllu \
		--control deu=data/raw/controls/de_gsd-ud-dev.conllu \
		--control heb=data/raw/controls/he_htb-ud-test.conllu \
		--control arb=data/raw/controls/ar_padt-ud-test.conllu \
		--phase1-dir data/processed \
		--out data/processed/phase2 \
		--hypotheses-file HYPOTHESES.md \
		--ledger LEDGER.md \
		--figure reports/figures/hypotheses.svg \
		--repo-root .

report:
	python3 -m scripts.final_report \
		--phase1-dir data/processed \
		--phase2-dir data/processed/phase2 \
		--manifest data/manifest.json \
		--out reports/final.md

reproduce:
	$(MAKE) fetch
	$(MAKE) phase1
	$(MAKE) phase2
	$(MAKE) report

clean:
	rm -rf data/processed reports/figures reports/final.md LEDGER.md
```
Add `requirements.txt` header `# Python 3.14.10; stdlib + NumPy only` above `numpy==2.5.5`.
Add executable `reproduce.sh`:
```sh
#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec make reproduce
```
(`chmod +x reproduce.sh`).
Update `README.md` commands/status: add `make phase2`, `make report`, `make reproduce`; note Phase 2 plan/implementation, `LEDGER.md` separate from Neuralese, no decipherment promise; leave result numbers filled in Task 8 only.

- [ ] **Step 1: Write failing tests in `tests/test_final_report.py`**

Required test cases:
- `test_final_report_sections_and_caveats`: create temp phase1/phase2 dirs with minimal `baseline.json` (keys `n_tokens`, `n_types`, `entropy_glyph`, `entropy_glyph_conditional`, `entropy_word`, `index_of_coincidence`, `zipf_slope`), `hypotheses.json` with all 8 statuses/artifacts/registration/input_hashes/summary_counts, `manifest.json` with 12 sources (11 ok, 1 error HTTP 403); call `render_final_markdown` → contains all eight `## ...` section headings, `H04`, `H08`, `deferred`, `no candidate`, `not a decipherment`, `10,000`, `1,000`, `Neuralese`, `LEDGER.md`, `make reproduce`, and does not contain `we deciphered` / `has been deciphered` (case-insensitive).
- `test_write_final_report_creates_dirs`: temp output nested path; return markdown equals file contents; UTF-8.
- `test_main_success_and_error`: `main([...])` returns 0 and file exists; nonexistent phase2 dir returns 1 with `final report failed:` on stderr.
- `test_reproduce_package_files`: `Makefile` contains targets `phase2:`, `report:`, `reproduce:`, `$(MAKE) fetch`/`phase1`/`phase2`/`report`; `reproduce.sh` exists, executable, starts `#!/bin/sh`, contains `exec make reproduce`; `requirements.txt` contains `numpy==2.5.5`.
- `test_makefile_targets_dry_run`: `subprocess.run(["make", "-n", "phase2"], ...)` returns 0 and output contains `scripts.phase2` with all five `--control` arguments and `--hypotheses-file HYPOTHESES.md` (no real network/run).

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_final_report -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.final_report'` / missing files.

- [ ] **Step 3: Implement `scripts/final_report.py`, `reproduce.sh`, Makefile, requirements, README updates**

Implement report rendering and CLI; update Makefile exactly; create executable script; update README commands/status only (do not invent Phase 2 results). Ensure Makefile tabs (not spaces) for recipes.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_final_report -v`
Expected: `OK` (5 tests). `make -n phase2` must show the exact recipe without running it.

- [ ] **Step 5: Commit**

```bash
git add scripts/final_report.py tests/test_final_report.py reproduce.sh Makefile requirements.txt README.md
git -c user.name='Voynich Lab' -c user.email='voynich-lab@localhost' commit -m "feat: add final report renderer and Phase 2 reproduction targets"
```

---

### Task 8: Run Phase 2 on frozen real data, verify, and record results

**Files:**
- Generated/tracked outputs: `data/processed/phase2/split.json`, `hypotheses.json`, `hypotheses.md`; `LEDGER.md`; `reports/figures/hypotheses.svg`; `reports/final.md`; update `README.md` with actual Phase 2 status/results; update `docs/superpowers/plans/2026-12-17-voynich-lab-phase1.md` unchanged (Phase 1 already complete).

**Preconditions:**
- `git status --short HYPOTHESES.md` is empty and `git log -1 --format=%H -- HYPOTHESES.md` is non-empty. Do **not** amend/rewrite that commit.
- `data/raw/transcriptions/{ZL3b-n,IT2a-n,RF1b-er}.txt` and `data/raw/controls/*.conllu` exist (if not, run `make fetch`; Yale HTTP 403 remains a recorded error).
- All offline tests pass before running real data.

- [ ] **Step 1: Verify preconditions and full test suite**

Run:
```bash
git status --short HYPOTHESES.md
git log -1 --format=%H -- HYPOTHESES.md
python3 -m unittest discover -s tests -v
```
Expected: clean HYPOTHESES status, 40-char commit hash, all tests `OK` (count = 82 existing Phase 1 tests including the determinism regression + new Phase 2 tests; record actual count and wall time).

- [ ] **Step 2: Run Phase 2 on real data**

Run: `make phase2`
Expected: exit 0; writes `data/processed/phase2/{split.json,hypotheses.json,hypotheses.md}`, `LEDGER.md`, `reports/figures/hypotheses.svg`. Record wall time (target: feasible on this CPU within a few minutes; if a default 10,000-permutation step is too slow, optimize the vectorized loop without changing definitions/thresholds/seeds—do not reduce n_perm).

Verify with Python:
```bash
python3 - <<'PY'
import json
from pathlib import Path
for p in ["data/processed/phase2/split.json", "data/processed/phase2/hypotheses.json"]:
    data = json.loads(Path(p).read_text(encoding="utf-8"))
    print(p, data.get("schema_version"))
r = json.loads(Path("data/processed/phase2/hypotheses.json").read_text(encoding="utf-8"))
print("registration", r["registration"])
print("bh", r["bh"]["ids"], r["bh"]["q_values"])
for hid, row in r["hypotheses"].items():
    print(hid, row["status"], row.get("tested"), row["reason"][:100])
print("split", r["split"])
PY
```
Expected: schema printed; registration commit matches HYPOTHESES commit; BH ids exactly six; H04/H08 `tested False`; all tested entries have artifact; held-out ~20% pages; strict JSON loads without NaN. Check `LEDGER.md` includes separation sentence, all 8 rows, statuses; no decipherment claim; figure parses as XML/SVG.

- [ ] **Step 3: Run final report and verify one-command reproduction**

Run: `make report`
Expected: `reports/final.md` created; sections 1–8 present; references all hypotheses including deferred/negative; no decipherment claim.

Run: `make reproduce` (network fetch + Phase 1 + Phase 2 + report; if network unavailable, run `make phase1 && make phase2 && make report` and record the network limitation). Before/after compare SHA-256 of deterministic outputs (`data/processed/phase2/hypotheses.json`, `data/processed/phase2/hypotheses.md`, `reports/final.md`, `LEDGER.md`) to confirm reproducible. Expected: identical hashes (manifest fetch timestamp may differ; raw data re-hashed). Record wall time and any mismatch.

- [ ] **Step 4: Update README with actual Phase 2 status/results**

Replace the Phase 2 "plan at ..." status line with implementation/result summary: registration commit, split counts, hypothesis statuses and key numbers (from `hypotheses.json`, no embellishment), link `HYPOTHESES.md`, `LEDGER.md`, `reports/final.md`, `FALSIFICATION.md`, `reproduce.sh`; repeat caveats and separate-ledger statement. Do not edit `HYPOTHESES.md` after seeing results.

- [ ] **Step 5: Final verification and commits**

Run:
```bash
git diff --check
python3 -m unittest discover -s tests -v
python3 - <<'PY'
import json, glob
for p in sorted(glob.glob("data/processed/**/*.json", recursive=True)):
    json.loads(open(p, encoding="utf-8").read(), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
print("strict JSON OK")
PY
git status --short
```
Expected: tests all pass; strict JSON OK; no raw files staged (`git status --short` excludes `data/raw/`); all intended outputs tracked. (Tasks 1–7 were committed separately per task; Task 8 commits only generated outputs, README results update, and any fixture adjustments. Never amend the pre-registration commit.)

```bash
git add data/processed/phase2 LEDGER.md reports/final.md reports/figures/hypotheses.svg README.md
git -c user.name='Voynich Lab' -c user.email='voynich-lab@localhost' commit -m "data: record Phase 2 hypothesis results and final report"
```

Report back with: registration commit hash, hold-out/replication counts, each hypothesis final status with primary p/q, effect, CI, replication check and caveat; runtime; reproducibility hash verification; all commands run; unresolved limitations; ledger separate from Neuralese.

---

## Phase Boundary

This plan implements **P3–P5** on top of frozen Phase 1 outputs. It does not promise a decipherment; P4 is a gate that stays unused while no candidate exists. It must not modify Phase 1 data/source files, add new dependencies, commit raw/PDF/control corpus files, or touch Neuralese `CLAIMS.md`.

## Self-Review

- **Spec coverage:** P3 covered by Tasks 1–6 and 8 (pre-registration `HYPOTHESES.md`, six testable hypotheses, held-out stratified folio split, primary + replications, permutation 10,000, bootstrap 1,000, effect size, BH FDR, `LEDGER.md` separate from Neuralese). P4 covered by Task 5 and `FALSIFICATION.md`/final report (no candidate, gate + seven criteria). P5 covered by Task 7 (final report sections, `make reproduce`/`reproduce.sh`, requirements, RIGHTS already updated, seeds/hashes). H04/H08 honestly deferred instead of fabricated.
- **Step scan:** every code task has failing tests, run-fail command, exact interfaces/rules, run-pass command, and commit; doc/falsification tasks have contract tests. Real-data run is isolated in Task 8 after pre-registration is committed.
- **Type consistency:** `TokenRecord` fields used (`page`, `normalized`, `section`, `hand`, `uncertain`) match Phase 1; `nulls.json` path/shape matches `scripts/pipeline.py` (`models[model]["summary"]["metrics"][metric]["mean"]`); `scripts.stats.benjamini_hochberg` signature reused; `scripts.fetch.sha256_file` reuse; `sample_tokens`/`token_metrics` from `scripts.compare` reused; `js_divergence` from `scripts.stats` reused.
- **Review Focus applied:** provenance guard, unmapped replication pages, fixed RNG/one-vs-two-sided declarations, exact six-test BH family, H06 equivalence threshold, H03 non-rejection, deferred H04/H08, separate ledger and no decipherment claim, offline deterministic tests, strict JSON.
