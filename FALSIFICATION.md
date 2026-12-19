# Voynich Lab — P4 candidate decipherment falsification gate

This document defines the seven pre-registered P4 falsification criteria from
`docs/superpowers/specs/2026-12-17-voynich-lab-design.md`.  Any proposed
decipherment, translation method or glyph mapping must pass **all seven**
criteria before it may be called a decipherment candidate.  **Phase 2 has no
candidate**: the gate is implemented in `scripts/falsification.py` and is not
invoked on any claim because no candidate exists.

## The seven criteria

1. **Majority translation, not a few lines.**  The method translates the
   majority of the manuscript text (not only a handful of lines or isolated
   words), with the translated span and proportion documented.
2. **Cross-section and Currier A/B consistency.**  Results are consistent
   across sections and across both Currier A/B language groupings rather than
   fitting only one section or one hand.
3. **Out-of-sample predictions.**  The method predicts information that was
   not used to fit it, such as tree labels, zodiac labels, proper names or
   historical events; predictions must be stated before checking.
4. **Survives at least two transcriptions.**  The result survives at least two
   independent transcriptions of the manuscript (for example primary plus
   replication transcriptions) with discrepancies recorded, not hidden.
5. **Reproducible code and data.**  Code, data provenance, seeds and hashes
   are available so an independent party can reproduce the result offline or
   from pinned sources.
6. **At least one independent expert review.**  At least one qualified
   independent expert (not an author) reviews the mapping, evidence and
   translations and records a dated verdict.
7. **Failure is a negative result.**  If any criterion fails, the outcome is
   recorded as a negative result, the candidate is not called a decipherment,
   and the failure is kept in the ledger rather than reframed as success.

## Checklist

| # | Criterion | Required evidence | Phase 2 status |
|---|---|---|---|
| 1 | Majority translation | translated fraction and text span with pre-stated scope | no candidate; not assessed |
| 2 | Cross-section and Currier A/B consistency | per-section and Currier A/B results with disagreement analysis | no candidate; not assessed |
| 3 | Out-of-sample predictions | pre-stated predictions and outcomes not used for fitting (tree labels, zodiac, proper names, events) | no candidate; not assessed |
| 4 | At least two transcriptions | survival across ≥2 transcriptions with discrepancy counts | no candidate; not assessed |
| 5 | Reproducible code/data | pinned hashes, seeds, commands, offline tests and artifact paths | no candidate; not assessed |
| 6 | Independent expert review | named independent expert, date, and written review attached | no candidate; not assessed |
| 7 | Negative-result handling | explicit negative record and forbidden decipherment label when any criterion fails | no candidate; not assessed |

## Machine-readable gate

`scripts/falsification.py` exposes `evaluate_candidate(record)`.  A candidate
record must contain a mapping for each of the six evidence criteria
(`majority_translation`, `cross_section_currier_consistency`,
`out_of_sample_predictions`, `two_transcription_survival`,
`reproducible_artifact`, `independent_expert_review`), each with
`passed: true` and a non-empty `evidence` string; the expert-review entry also
requires non-empty `reviewer` and `date` fields.  If any criterion is missing
or fails, the verdict is `negative`, the allowed label is
`not a decipherment`, and criterion 7 records the negative result.  Passing all
criteria only yields the label `decipherment candidate`, never an automatic
claim of decipherment.

## Current Phase 2 status

- No candidate decipherment exists in this repository.
- The Phase 2 hypothesis ledger (`LEDGER.md`, separate from Neuralese
  `CLAIMS.md`) records statistical outcomes and explicitly makes no claim of
  decipherment.
- External independent expert review and independent reproduction remain
  outstanding; until provided, no candidate can pass criterion 5 or 6.
- A failing criterion is recorded as a negative result and forbids calling the
  work deciphered.
