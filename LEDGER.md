# Voynich hypothesis ledger

This ledger records Voynich Lab Phase 2 results and is separate from the Neuralese CLAIMS.md ledger; entries are not cross-validated between projects.

Pre-registration: `HYPOTHESES.md` was committed before the Phase 2 real-data run. Exactly six primary p-values enter the Benjamini-Hochberg family in fixed order (`H01, H02, H03, H05, H06, H07`); H04 and H08 are deferred and excluded from BH.

| ID | Status | Primary split | Primary test | p | q | Effect | 95% CI | Replication | Artifact | Caveat |
|---|---|---|---|---|---|---|---|---|---|---|
| H01 | inconclusive | held-out 20% folio split | page word-pair count (two-sided permutation) | 9.999e-05 | 0.0001 | 37.8839 | [-2598.3950, 25854.5050] | IT2a-n: obs=6851.0000, p=9.999e-05, dir=above, criterion=True, unmapped=0; RF1b-er: obs=6910.0000, p=9.999e-05, dir=above, criterion=True, unmapped=0 | data/processed/phase2/hypotheses.json | pre-registered rule outcome; no claim of decipherment; see final report limitations and controls caveat |
| H02 | inconclusive | held-out 20% folio split | index_of_coincidence vs pooled control null (two-sided) | 0.1105 | 0.1326 | 1.7241 | [0.0761, 0.0790] | IT2a-n: obs=0.0775, p=0.0915, dir=mixed, criterion=False, unmapped=0; RF1b-er: obs=0.0773, p=0.1366, dir=mixed, criterion=False, unmapped=0 | data/processed/phase2/hypotheses.json | pre-registered rule outcome; no claim of decipherment; see final report limitations and controls caveat |
| H03 | unstable | held-out 20% folio split | word-initial periodicity score (one-sided greater) | 0.2386 | 0.2386 | 0.6642 | [0.0235, 0.0404] | IT2a-n: obs=0.0317, p=0.3500, dir=above, criterion=False, unmapped=0; RF1b-er: obs=0.0292, p=0.6017, dir=below, criterion=False, unmapped=0 | data/processed/phase2/hypotheses.json | pre-registered rule outcome; no claim of decipherment; see final report limitations and controls caveat |
| H04 | inconclusive | deferred (tested: false) | deferred | n/a | n/a | n/a | n/a | n/a | data/processed/phase2/hypotheses.json | deferred: requires abbreviation/crib data not in frozen corpus |
| H05 | supported | held-out 20% folio split | conditional glyph entropy (one-sided less) | 9.999e-05 | 0.0001 | -331.3942 | [2.0288, 2.1632] | IT2a-n: obs=2.1050, p=9.999e-05, dir=below, criterion=True, unmapped=0; RF1b-er: obs=2.1032, p=9.999e-05, dir=below, criterion=True, unmapped=0 | data/processed/phase2/hypotheses.json | pre-registered rule outcome; no claim of decipherment; see final report limitations and controls caveat |
| H06 | rejected | held-out 20% folio split | adjacent near-copy rate (one-sided greater; equivalence threshold 0.30) | 9.999e-05 | 0.0001 | 11.1502 | [0.0211, 0.0283] | IT2a-n: obs=0.0239, p=9.999e-05, dir=below, criterion=False, unmapped=0; RF1b-er: obs=0.0237, p=9.999e-05, dir=below, criterion=False, unmapped=0 | data/processed/phase2/hypotheses.json | pre-registered rule outcome; no claim of decipherment; see final report limitations and controls caveat |
| H07 | inconclusive | held-out 20% folio split | section word separation (one-sided greater; hand secondary) | 9.999e-05 | 0.0001 | 3.7999 | [0.2058, 0.3231] | IT2a-n: obs=0, p=1.0000, dir=equal, criterion=False, unmapped=0; RF1b-er: obs=0, p=1.0000, dir=equal, criterion=False, unmapped=0 | data/processed/phase2/hypotheses.json | pre-registered rule outcome; no claim of decipherment; see final report limitations and controls caveat |
| H08 | inconclusive | deferred (tested: false) | deferred | n/a | n/a | n/a | n/a | n/a | data/processed/phase2/hypotheses.json | deferred: requires image-region labels not in frozen text corpus |

## Status summary

- supported: 1
- rejected: 1
- inconclusive: 5
- unstable: 1
- total: 8 (tested: 6, deferred: 2)

## Research-integrity caveats

- Failure to reject a hypothesis is not proof of its negation; non-significant outcomes are reported as inconclusive, not accepted as evidence for the opposite claim.
- No claim of decipherment is made, and no Voynich result is entered in the Neuralese CLAIMS.md ledger.
- H04 and H08 were deferred before testing and have no fabricated p-values; they are excluded from the Benjamini-Hochberg family.
- Control comparisons use five UD treebanks with different glyph inventories and punctuation/diacritic conventions; glyph-level divergence is descriptive, not a decipherment proof (see RIGHTS.md).
- Sensitivity excluding `uncertain=1` tokens is descriptive only and never alters status.
