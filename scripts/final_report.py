"""Render the deterministic Voynich Lab Phase 2 final report.

Reads Phase 1 artifacts (``baseline.json``, reconciliation JSONs and/or
``reconciliation.md``), Phase 2 artifacts (``hypotheses.json``), and the
source ``manifest.json``; writes ``reports/final.md`` with eight fixed
sections.  The renderer contains no wall-clock timestamp, so the output is
byte-reproducible from the frozen artifacts.  It never claims a decipherment:
H04/H08 are shown as deferred and missing entries render as ``n/a``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

REGISTRY_IDS = ("H01", "H02", "H03", "H04", "H05", "H06", "H07", "H08")
STATUS_KEYS = ("supported", "rejected", "inconclusive", "unstable")


def _load_json(path: Path) -> object:
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8"))


def _escape_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def _format_number(value: object, digits: int = 4) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        if not math.isfinite(value):
            return "n/a"
        if value == 0.0:
            return "0"
        if 0 < abs(value) < 10 ** (-digits):
            return f"{value:.3e}"
        return f"{value:.{digits}f}"
    return str(value)


def _format_ci(primary: Mapping[str, object]) -> str:
    bootstrap = primary.get("bootstrap_ci")
    if not isinstance(bootstrap, Mapping):
        return "n/a"
    low = _format_number(bootstrap.get("lo"))
    high = _format_number(bootstrap.get("hi"))
    return f"[{low}, {high}]"


def _replication_summary(row: Mapping[str, object]) -> str:
    replications = row.get("replications")
    if not isinstance(replications, Mapping) or not replications:
        return "n/a"
    parts: list[str] = []
    for name in sorted(replications):
        rep = replications[name]
        if not isinstance(rep, Mapping):
            continue
        parts.append(
            f"{name}: obs={_format_number(rep.get('observed'))}, "
            f"p={_format_number(rep.get('p_value'))}, "
            f"criterion={_format_number(rep.get('criterion_met'))}, "
            f"unmapped={_format_number(rep.get('unmapped_tokens'))}"
        )
    return "; ".join(parts) if parts else "n/a"


def _baseline_lines(baseline: Mapping[str, object]) -> list[str]:
    def get(key: str) -> object:
        return baseline.get(key)

    return [
        "### 4.1 Phase 1 baseline (descriptive)",
        "",
        f"- Tokens: {_format_number(get('n_tokens'))}; types: "
        f"{_format_number(get('n_types'))}.",
        f"- Entropy (bits): glyph = {_format_number(get('entropy_glyph'))}, "
        f"conditional glyph = {_format_number(get('entropy_glyph_conditional'))}, "
        f"word = {_format_number(get('entropy_word'))}.",
        f"- Index of coincidence: {_format_number(get('index_of_coincidence'))}; "
        f"Zipf slope: {_format_number(get('zipf_slope'))}.",
        "",
    ]


def _reconciliation_section(
    phase1_dir: Path, reconciliation_md: str | None
) -> list[str]:
    lines = ["### 4.2 Transcription reconciliation", ""]
    rows: list[tuple[str, Mapping[str, object]]] = []
    for path in sorted(phase1_dir.glob("reconciliation_*.json")):
        data = _load_json(path)
        if not isinstance(data, Mapping):
            continue
        name = str(
            data.get("replication_source")
            or path.stem.removeprefix("reconciliation_")
        )
        rows.append((name, data))
    if rows:
        lines.extend(
            [
                "| Replication | Loci | Stable | Unstable | Missing | Extra | "
                "Normalized edit distance | Exact match |",
                "|---|---|---|---|---|---|---|---|",
            ]
        )
        for name, data in rows:
            lines.append(
                "| "
                + " | ".join(
                    [
                        _escape_cell(name),
                        _escape_cell(_format_number(data.get("n_loci"))),
                        _escape_cell(_format_number(data.get("stable_loci"))),
                        _escape_cell(_format_number(data.get("unstable_loci"))),
                        _escape_cell(_format_number(data.get("missing_loci"))),
                        _escape_cell(_format_number(data.get("extra_loci"))),
                        _escape_cell(
                            _format_number(data.get("normalized_edit_distance"))
                        ),
                        _escape_cell(_format_number(data.get("exact_match_rate"))),
                    ]
                )
                + " |"
            )
        lines.append("")
    if reconciliation_md is not None:
        note = (
            "Narrative and unstable-locus details: `reconciliation.md` "
            "(and `unstable_loci.csv`)."
        )
        lines.extend([note, ""])
    elif not rows:
        lines.extend(["Reconciliation details: n/a.", ""])
    return lines


def _hypothesis_table(hypotheses: Mapping[str, object]) -> list[str]:
    ids = sorted(set(REGISTRY_IDS) | set(hypotheses))
    lines = [
        "### 4.3 Phase 2 pre-registered hypothesis results",
        "",
        "| ID | Status | Tested | Primary p | BH q | Effect | 95% CI | "
        "Replication | Artifact |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    deferred_notes: list[str] = []
    missing_notes: list[str] = []
    for hypothesis_id in ids:
        row = hypotheses.get(hypothesis_id)
        if not isinstance(row, Mapping):
            missing_notes.append(hypothesis_id)
            lines.append(
                f"| {_escape_cell(hypothesis_id)} | n/a | n/a | n/a | n/a | "
                "n/a | n/a | n/a | n/a |"
            )
            continue
        tested = row.get("tested")
        status = str(row.get("status", "n/a"))
        if tested is False:
            status = f"{status} (deferred)"
        primary = row.get("primary")
        if not isinstance(primary, Mapping):
            primary = {}
        artifact = row.get("artifact") or "n/a"
        lines.append(
            "| "
            + " | ".join(
                [
                    _escape_cell(hypothesis_id),
                    _escape_cell(status),
                    _escape_cell(_format_number(tested)),
                    _escape_cell(_format_number(primary.get("p_value"))),
                    _escape_cell(_format_number(primary.get("q_value"))),
                    _escape_cell(_format_number(primary.get("effect_size"))),
                    _escape_cell(_format_ci(primary)),
                    _escape_cell(_replication_summary(row)),
                    _escape_cell(artifact),
                ]
            )
            + " |"
        )
        if tested is False:
            deferred_notes.append(
                f"- {hypothesis_id}: {row.get('reason', 'deferred')} "
                "(no p-value or BH entry)."
            )
    lines.append("")
    if deferred_notes:
        lines.extend(["Deferred hypotheses:", *deferred_notes, ""])
    if missing_notes:
        lines.extend(
            [
                "Missing hypothesis entries rendered as `n/a`: "
                + ", ".join(missing_notes)
                + ".",
                "",
            ]
        )
    return lines


def _manifest_lines(manifest: object) -> list[str]:
    if isinstance(manifest, Mapping):
        sources = manifest.get("sources")
    elif isinstance(manifest, list):
        sources = manifest
    else:
        raise ValueError("manifest must be a JSON object with a sources list")
    if not isinstance(sources, list):
        raise ValueError("manifest is missing a sources list")
    status_counts = Counter(
        str(source.get("status", "")) if isinstance(source, Mapping) else ""
        for source in sources
    )
    total = len(sources)
    ok = status_counts.get("ok", 0)
    errors = total - ok
    lines = [
        f"- Manifest sources: {total} total — {ok} ok, {errors} error. "
        "Downloaded raw files under `data/raw/` are gitignored and pinned by "
        "`data/manifest.json` (URL, SHA-256, bytes, retrieval time, license "
        "and attribution metadata)."
    ]
    for source in sources:
        if not isinstance(source, Mapping):
            continue
        status = str(source.get("status", ""))
        if status == "ok":
            continue
        name = source.get("id") or source.get("path") or "unknown"
        detail = source.get("error") or status or "error"
        lines.append(
            f"- Recorded source error: {_escape_cell(name)} "
            f"(status={_escape_cell(status)}): {_escape_cell(detail)}."
        )
    return lines


def _input_hash_lines(hypotheses: Mapping[str, object]) -> list[str]:
    lines = ["### 2.3 Input hashes", ""]
    input_hashes = hypotheses.get("input_hashes")
    if isinstance(input_hashes, Mapping) and input_hashes:
        lines.extend(["| Input | SHA-256 |", "|---|---|"])
        for name in sorted(input_hashes):
            lines.append(
                f"| {_escape_cell(name)} | "
                f"{_escape_cell(input_hashes[name])} |"
            )
    else:
        lines.append("Input hashes: n/a.")
    nulls_hash = hypotheses.get("phase1_nulls_sha256")
    if nulls_hash is not None:
        lines.extend(["", f"- Phase 1 `nulls.json` SHA-256: `{nulls_hash}`."])
    lines.append("")
    return lines


def render_final_markdown(
    phase1_dir: Path, phase2_dir: Path, manifest_path: Path
) -> str:
    """Render the final Phase 1 + Phase 2 report as deterministic Markdown."""
    phase1_dir = Path(phase1_dir)
    phase2_dir = Path(phase2_dir)
    baseline_raw = _load_json(phase1_dir / "baseline.json")
    if not isinstance(baseline_raw, Mapping):
        raise ValueError("baseline.json must contain a JSON object")
    baseline = baseline_raw
    hypotheses_raw = _load_json(phase2_dir / "hypotheses.json")
    if not isinstance(hypotheses_raw, Mapping):
        raise ValueError("hypotheses.json must contain a JSON object")
    hypotheses = hypotheses_raw
    manifest = _load_json(Path(manifest_path))

    reconciliation_md: str | None = None
    reconciliation_path = phase1_dir / "reconciliation.md"
    if reconciliation_path.is_file():
        reconciliation_md = reconciliation_path.read_text(encoding="utf-8")

    registration = hypotheses.get("registration")
    if not isinstance(registration, Mapping):
        registration = {}
    hypotheses_map = hypotheses.get("hypotheses")
    if not isinstance(hypotheses_map, Mapping):
        hypotheses_map = {}
    summary_counts = hypotheses.get("summary_counts")
    if not isinstance(summary_counts, Mapping):
        summary_counts = {}

    lines: list[str] = [
        "# Voynich Lab — Phase 2 final report",
        "",
        "This report records the frozen Phase 1 descriptive baseline and the "
        "pre-registered Phase 2 hypothesis tests. It makes **no claim of "
        "decipherment**; its ledger (`LEDGER.md`) is separate from the "
        "Neuralese `CLAIMS.md` ledger and is not cross-validated with it.",
        "",
        "## 1. Objective and scope",
        "",
        "- Scope: P0–P5 of the Voynich Lab plan — data freeze and provenance "
        "(P0), transcription reconciliation and descriptive baseline (P1), "
        "seeded null models and known-language controls (P2), pre-registered "
        "hypothesis tests with BH correction (P3), the P4 candidate "
        "falsification gate, and the final report/reproduction package (P5).",
        "- Goal: test falsifiable statistical hypotheses about the Voynich "
        "Manuscript (Beinecke MS 408) text on frozen transcriptions. This "
        "project does not promise or claim a decipherment; failure to reject "
        "a null is not proof of its negation.",
        "",
        "## 2. Data and provenance",
        "",
        "### 2.1 Source manifest",
        "",
        *_manifest_lines(manifest),
        "",
        "### 2.2 Registration provenance",
        "",
        f"- Pre-registration file: `{registration.get('file', 'HYPOTHESES.md')}` "
        f"at commit `{registration.get('commit', 'n/a')}`.",
        f"- Pre-registration SHA-256: `{registration.get('sha256', 'n/a')}` "
        "(`HYPOTHESES.md` is committed before the real-data Phase 2 run; "
        "`make phase2` refuses if it is modified or untracked and records the "
        "exact commit hash in `data/processed/phase2/hypotheses.json`).",
        "",
        *_input_hash_lines(hypotheses),
        "## 3. Methods",
        "",
        "- **Ingestion and baseline (P0–P2):** IVTFF parsing of the frozen "
        "primary transcription `ZL3b-n` and replications `IT2a-n` and "
        "`RF1b-er`; locus-level reconciliation with normalized edit distance "
        "and unstable-loci flags; descriptive baseline (token/type counts, "
        "glyph/conditional/word entropy, index of coincidence, Zipf slope); "
        "six seeded null models; five UD treebanks (5 UD controls: Latin, "
        "Italian, German, Hebrew, Arabic) with upstream license caveats "
        "(glyph-level comparisons are descriptive only).",
        "- **Split:** deterministic stratified 80/20 folio/page split "
        "(`holdout_fraction = 0.2`, seed 1, dominant `(section, hand)` "
        "stratum, whole pages kept together). The held-out 20% is the primary "
        "decision split; the 80% development set is a direction/peak "
        "stability check only.",
        "- **Tests:** exact permutation tests with 10,000 permutations "
        "(`+1` correction), 1,000 bias-shifted page-block bootstrap replicates "
        "for 95% CIs, and standardized effects. The Benjamini–Hochberg (BH) "
        "FDR family contains exactly six primary p-values "
        "(`H01, H02, H03, H05, H06, H07`) at alpha 0.05; H07's hand statistic "
        "is secondary and excluded from BH.",
        "- **Replication and sensitivity:** `IT2a-n` and `RF1b-er` are "
        "partitioned with the same page map; only replication pages in the "
        "primary held-out split are used for replication checks, and pages "
        "absent from the primary map are excluded and counted as unmapped. "
        "Replication never enters BH. Sensitivity re-runs each test excluding "
        "`uncertain=1` tokens and is descriptive only (status unchanged). "
        "H04 and H08 are deferred (`tested: false`) and excluded from BH.",
        "",
        "## 4. Results",
        "",
        *_baseline_lines(baseline),
        *_reconciliation_section(phase1_dir, reconciliation_md),
        *_hypothesis_table(hypotheses_map),
        "Summary counts across all eight registry entries (deferred H04/H08 "
        "are counted as inconclusive): "
        + ", ".join(
            f"{key}={_format_number(summary_counts.get(key, 'n/a'))}"
            for key in STATUS_KEYS
        )
        + ".",
        "",
        "Primary standardized effects are charted in "
        "`reports/figures/hypotheses.svg` (deferred entries shown as `n/a`). "
        "Negative and inconclusive results are reported without reframing; "
        "even a `supported` status is not a claim of decipherment.",
        "",
        "## 5. Falsification gate (P4)",
        "",
        "- There is **no candidate** decipherment in this repository. The P4 "
        "gate is implemented in `scripts/falsification.py` and its seven "
        "criteria are specified in `FALSIFICATION.md`.",
        "- The seven criteria are: majority translation (not a few lines); "
        "cross-section and Currier A/B consistency; out-of-sample "
        "predictions; survival across at least two transcriptions; "
        "reproducible code/data; at least one independent expert review; "
        "and the negative-result rule (criterion 7).",
        "- Failing any criterion records a negative result and forbids "
        "calling the work deciphered; the only allowed labels are "
        "`decipherment candidate` or `not a decipherment`. No candidate has "
        "been evaluated or passed, and any claim without ledger artifact is "
        "unsupported.",
        "",
        "## 6. Limitations and caveats",
        "",
        "- **Transcription instability:** the replications disagree at "
        "unstable loci (see `reconciliation.md` and `unstable_loci.csv`); "
        "all statistics inherit transcription uncertainty, and uncertain "
        "tokens are only addressed in descriptive sensitivity checks.",
        "- **Controls are approximate:** control text retains orthographic "
        "punctuation/diacritics after CoNLL-U PUNCT removal and includes "
        "occasional foreign-script tokens; glyph inventories differ across "
        "scripts and languages, so glyph comparisons are descriptive only, "
        "not evidence of meaning or decipherment. Controls retain their "
        "upstream licenses and are not redistributed.",
        "- **Small held-out split:** the 20% held-out folio split has few "
        "pages per stratum, so permutation/bootstrap summaries have wide "
        "uncertainty and replication pages are limited to primary held-out "
        "page matches (unmapped pages are counted, not silently imputed).",
        "- **Bootstrap caveat:** page-block bias-shifted percentile CIs can "
        "miscover when page-level bias is noisy; CIs are reported with the "
        "full bias-shifted summary in the artifact and never alone prove a "
        "hypothesis.",
        "- **Approximate generators:** the `grille_generate` and "
        "`self_citation` nulls are approximations, not exact implementations "
        "of historical hoax/self-citation generators; null compatibility "
        "does not establish origin or meaning.",
        "- **No independent expert review** has been completed; external "
        "independent reproductions: 0. Until both exist, no candidate could "
        "pass the P4 gate.",
        "- **No claim from null compatibility:** failure to reject or a "
        "supported hypothesis is not proof of the opposite claim, and no "
        "physical analogy is used as evidence.",
        "",
        "## 7. Reproduction",
        "",
        "- Commands: `make test` (offline unit tests), `make phase1` "
        "(baseline/nulls/controls), `make phase2` (pre-registered tests, "
        "ledger, figure), `make report` (this report), and `make reproduce` "
        "(runs `fetch` → `phase1` → `phase2` → `report`; `./reproduce.sh` is "
        "an executable wrapper that runs `exec make reproduce`).",
        "- Environment: Python 3.14.10, NumPy 2.5.5 (stdlib + NumPy only). "
        "Seeds: split seed 1; permutation/bootstrap/null seed 1; 10,000 "
        "permutations and 1,000 bootstrap replicates.",
        "- Deterministic artifacts: `data/processed/phase2/split.json`, "
        "`data/processed/phase2/hypotheses.json`, "
        "`data/processed/phase2/hypotheses.md`, `LEDGER.md`, and "
        "`reports/final.md` contain no wall-clock timestamps and are "
        "byte-identical on rerun with the same frozen inputs and seed.",
        "- Pre-registration: `HYPOTHESES.md` must be clean in git; `make "
        "phase2` records its commit and SHA-256 in `hypotheses.json` and "
        "refuses modified or untracked pre-registration.",
        "- Ledger separation: the Voynich ledger is separate from Neuralese "
        "`CLAIMS.md`; entries are never mixed or cross-validated between "
        "projects.",
        "",
        "## 8. Ledger",
        "",
        "- Results are recorded in `LEDGER.md` (path `LEDGER.md`), separate "
        "from Neuralese `CLAIMS.md`.",
        "- Summary counts: "
        + ", ".join(
            f"{key}={_format_number(summary_counts.get(key, 'n/a'))}"
            for key in STATUS_KEYS
        )
        + " across 8 registry entries (H04/H08 deferred as inconclusive).",
        "- No claim is reported without a ledger entry and artifact path "
        "(`data/processed/phase2/hypotheses.json`). No claim of decipherment "
        "is made.",
        "",
    ]
    return "\n".join(lines)


def write_final_report(
    phase1_dir: Path,
    phase2_dir: Path,
    manifest_path: Path,
    out_path: Path,
) -> str:
    """Render and write the final report UTF-8; return the markdown text."""
    markdown = render_final_markdown(phase1_dir, phase2_dir, manifest_path)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(markdown, encoding="utf-8")
    return markdown


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render the Voynich Lab Phase 2 final report."
    )
    parser.add_argument(
        "--phase1-dir", type=Path, default=Path("data/processed")
    )
    parser.add_argument(
        "--phase2-dir", type=Path, default=Path("data/processed/phase2")
    )
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/manifest.json")
    )
    parser.add_argument("--out", type=Path, default=Path("reports/final.md"))
    args = parser.parse_args(argv)
    try:
        write_final_report(
            args.phase1_dir, args.phase2_dir, args.manifest, args.out
        )
    except Exception as exc:
        print(f"final report failed: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
