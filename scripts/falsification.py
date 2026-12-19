"""P4 candidate decipherment falsification gate.

Implements the seven pre-registered criteria in ``FALSIFICATION.md``:

1. ``majority_translation`` — translates the majority of the text, not a few
   lines.
2. ``cross_section_currier_consistency`` — consistent across sections and
   Currier A/B.
3. ``out_of_sample_predictions`` — predicts information not used to fit.
4. ``two_transcription_survival`` — survives at least two transcriptions.
5. ``reproducible_artifact`` — reproducible code and data.
6. ``independent_expert_review`` — at least one independent expert review
   (requires a named ``reviewer`` and ``date`` in addition to evidence).
7. Failing any criterion yields a negative verdict and forbids calling the
   work deciphered.

``evaluate_candidate`` accepts any object (malformed input never raises) and
returns a strict-JSON dict with the per-criterion verdicts, missing criterion
IDs, a ``candidate``/``negative`` verdict and the only permitted label.  A
passing record is at most a ``decipherment candidate``, never an automatic
claim of decipherment.
"""

from __future__ import annotations

from collections.abc import Mapping

REQUIRED_EVIDENCE = (
    "majority_translation",
    "cross_section_currier_consistency",
    "out_of_sample_predictions",
    "two_transcription_survival",
    "reproducible_artifact",
    "independent_expert_review",
)

CRITERIA_DESCRIPTIONS = {
    "majority_translation": "criterion 1: translates the majority of the text, not just a few lines",
    "cross_section_currier_consistency": "criterion 2: consistent across sections and Currier A/B",
    "out_of_sample_predictions": "criterion 3: predicts information not used to fit (tree labels, zodiac, proper names, events)",
    "two_transcription_survival": "criterion 4: survives at least two independent transcriptions",
    "reproducible_artifact": "criterion 5: reproducible code and data",
    "independent_expert_review": "criterion 6: at least one independent expert review with named reviewer and date",
}


def _non_empty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def evaluate_candidate(record: Mapping[str, object]) -> dict[str, object]:
    """Evaluate a candidate decipherment record against the P4 gate."""
    criteria: dict[str, dict[str, object]] = {}
    missing: list[str] = []

    is_mapping = isinstance(record, Mapping)
    for key in REQUIRED_EVIDENCE:
        passed = False
        evidence: str | None = None
        missing_fields: list[str] = []
        reason = ""
        try:
            entry = record.get(key) if is_mapping else None
        except Exception:
            entry = None
        if not isinstance(entry, Mapping):
            missing_fields.append("evidence")
            reason = "criterion entry missing or not a mapping"
        else:
            try:
                raw_passed = entry.get("passed")
                raw_evidence = entry.get("evidence")
            except Exception:
                raw_passed = False
                raw_evidence = None
            if raw_passed is not True:
                missing_fields.append("passed")
            if _non_empty_string(raw_evidence):
                evidence = str(raw_evidence).strip()
            else:
                missing_fields.append("evidence")
            if key == "independent_expert_review":
                try:
                    reviewer = entry.get("reviewer")
                    date = entry.get("date")
                except Exception:
                    reviewer = None
                    date = None
                if not _non_empty_string(reviewer):
                    missing_fields.append("reviewer")
                if not _non_empty_string(date):
                    missing_fields.append("date")
            passed = not missing_fields
            if not passed:
                reason = "missing/invalid fields: " + ", ".join(missing_fields)
        if not passed:
            missing.append(key)
        criteria[key] = {
            "criterion": CRITERIA_DESCRIPTIONS[key],
            "passed": bool(passed),
            "evidence": evidence,
            "missing_fields": missing_fields,
            "reason": reason if not passed else "met",
        }

    all_passed = len(missing) == 0
    if all_passed:
        verdict = "candidate"
        allowed_label = "decipherment candidate"
        note = (
            "all six evidence criteria passed; failing any criterion would "
            "forbid calling the work deciphered (criterion 7); label is a "
            "candidate only, not an automatic decipherment claim"
        )
    else:
        verdict = "negative"
        allowed_label = "not a decipherment"
        note = (
            "failing any criterion records a negative result and forbids "
            "calling the work deciphered (criterion 7); allowed label is "
            "not a decipherment"
        )
    return {
        "passed": bool(all_passed),
        "criteria": criteria,
        "missing": missing,
        "verdict": verdict,
        "allowed_label": allowed_label,
        "note": note,
    }
