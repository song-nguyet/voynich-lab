"""Voynich Lab Phase 2 pipeline: provenance guard, hypotheses, ledger, CLI.

Strict-JSON schema written to ``out_dir / "hypotheses.json"``
(``schema_version = "voynich-phase2/1.0"``)::

    {
      "schema_version": "voynich-phase2/1.0",
      "registration": {"commit": "<40-hex or 'unverified'>",
                        "file": "<repo-relative HYPOTHESES.md>",
                        "sha256": "<64-hex>"},
      "input_hashes": {"<input filename>": "<64-hex>", ...},
      "phase1_nulls_sha256": "<64-hex>",
      "split": {
        "primary": {"pages": {...}, "tokens": {...}, "strata": {...}},
        "replications": {name: {"heldout_tokens": int,
                                "dev_tokens": int,
                                "unmapped_tokens": int}}
      },
      "hypotheses": {"H01": {...}, ..., "H08": {...}},
      "bh": {"method": "benjamini-hochberg", "alpha": 0.05,
             "ids": ["H01","H02","H03","H05","H06","H07"],
             "p_values": {...}, "q_values": {...}},
      "summary_counts": {"supported": int, "rejected": int,
                         "inconclusive": int, "unstable": int}
    }

``summary_counts`` counts all eight registry entries, so deferred H04/H08
appear as ``inconclusive`` and the four counts sum to eight.  No wall-clock
timestamps or nondeterministic ordering enter the JSON, so identical inputs,
seed and registration produce byte-identical output.  ``run_phase2`` routes
through the pre-registered suite in ``scripts.hypotheses`` with 10,000
permutations and 1,000 page-block bootstrap replicates by default.  H04/H08
are deferred (``tested: false``) and never enter the BH family.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from scripts.controls import read_control_tokens
from scripts.fetch import sha256_file
from scripts.hypotheses import (
    DEFERRED_IDS,
    HYPOTHESIS_IDS,
    N_BOOT,
    N_PERM,
    SEED,
    render_effect_svg,
    render_hypotheses_markdown,
    render_ledger_markdown,
    run_hypothesis_suite,
)
from scripts.ivtff import parse_ivtff_file
from scripts.normalize import TokenRecord, iter_token_records
from scripts.splits import stratified_page_split, write_split_manifest

SCHEMA_VERSION = "voynich-phase2/1.0"
HOLDOUT_FRACTION = 0.2
STATUS_KEYS = ("supported", "rejected", "inconclusive", "unstable")
GENERATOR_NAMES = ("grille_generate", "self_citation")


class PreregistrationError(RuntimeError):
    """Raised when HYPOTHESES.md is missing, dirty, or not committed."""


def _relative_to_repo(repo_root: Path, path: Path) -> Path:
    try:
        return path.resolve().relative_to(repo_root.resolve())
    except ValueError as exc:
        raise PreregistrationError(
            f"{path} is outside repository root {repo_root}"
        ) from exc


def registration_provenance(
    repo_root: Path, hypotheses_path: Path
) -> dict[str, object]:
    """Return commit/file/sha256 for a clean, committed HYPOTHESES.md."""
    repo_root = Path(repo_root)
    hypotheses_path = Path(hypotheses_path)
    relative = _relative_to_repo(repo_root, hypotheses_path)
    if not hypotheses_path.is_file():
        raise PreregistrationError(f"hypotheses file not found: {hypotheses_path}")
    relative_text = relative.as_posix()
    try:
        status = subprocess.run(
            [
                "git",
                "-C",
                str(repo_root),
                "status",
                "--porcelain",
                "--",
                relative_text,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise PreregistrationError(f"git unavailable: {exc}") from exc
    if status.returncode != 0:
        raise PreregistrationError(
            "git status failed: " + (status.stderr.strip() or "unknown error")
        )
    if status.stdout.strip():
        raise PreregistrationError(
            f"pre-registration file {relative_text!r} is not clean in git: "
            + status.stdout.strip()
        )
    try:
        log = subprocess.run(
            [
                "git",
                "-C",
                str(repo_root),
                "log",
                "-1",
                "--format=%H",
                "--",
                relative_text,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise PreregistrationError(f"git unavailable: {exc}") from exc
    if log.returncode != 0:
        raise PreregistrationError(
            "git log failed: " + (log.stderr.strip() or "unknown error")
        )
    commit = log.stdout.strip()
    if not commit:
        raise PreregistrationError(
            f"pre-registration file {relative_text!r} has no commit"
        )
    return {
        "commit": commit,
        "file": relative_text,
        "sha256": sha256_file(hypotheses_path),
    }


def _load_nulls(phase1_dir: Path) -> dict[str, object]:
    path = Path(phase1_dir) / "nulls.json"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read Phase 1 nulls report {path}: {exc}") from exc
    try:
        report = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(report, dict):
        raise ValueError(f"{path} must contain a JSON object")
    models = report.get("models")
    if not isinstance(models, Mapping):
        raise ValueError(f"{path} missing models mapping")
    for name in GENERATOR_NAMES:
        model = models.get(name)
        if not isinstance(model, Mapping):
            raise ValueError(f"{path} missing null model {name!r}")
        summary = model.get("summary")
        if not isinstance(summary, Mapping):
            raise ValueError(f"{path} model {name!r} missing summary")
        metrics = summary.get("metrics")
        if not isinstance(metrics, Mapping):
            raise ValueError(f"{path} model {name!r} missing summary.metrics")
        metric = metrics.get("entropy_glyph_conditional")
        if not isinstance(metric, Mapping):
            raise ValueError(
                f"{path} model {name!r} missing entropy_glyph_conditional"
            )
        mean = metric.get("mean")
        if (
            isinstance(mean, bool)
            or not isinstance(mean, (int, float))
            or not math.isfinite(float(mean))
        ):
            raise ValueError(
                f"{path} model {name!r} missing finite entropy_glyph_conditional.mean"
            )
    return report if isinstance(report, dict) else dict(report)


def _strict_json(payload: object) -> str:
    return (
        json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


def _write_strict_json(path: Path, payload: object) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_strict_json(payload), encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _parse_control_specs(specs: Sequence[str]) -> dict[str, Path]:
    controls: dict[str, Path] = {}
    for spec in specs:
        if "=" not in spec:
            raise ValueError(
                f"invalid --control value {spec!r}; expected LANG=PATH"
            )
        language, _, raw_path = spec.partition("=")
        language = language.strip()
        raw_path = raw_path.strip()
        if not language or not raw_path:
            raise ValueError(
                f"invalid --control value {spec!r}; expected LANG=PATH"
            )
        controls[language] = Path(raw_path)
    return controls


def run_phase2(
    *,
    primary_path: Path,
    replication_paths: Sequence[Path],
    control_paths: Mapping[str, Path],
    phase1_dir: Path,
    out_dir: Path,
    ledger_path: Path,
    figure_path: Path,
    hypotheses_path: Path,
    repo_root: Path,
    n_perm: int = N_PERM,
    n_boot: int = N_BOOT,
    seed: int = SEED,
    require_registration: bool = True,
) -> dict[str, object]:
    """Run Phase 2, write deterministic artifacts, and return strict JSON."""
    primary_path = Path(primary_path)
    replication_paths = [Path(path) for path in replication_paths]
    control_paths = {str(key): Path(value) for key, value in control_paths.items()}
    phase1_dir = Path(phase1_dir)
    out_dir = Path(out_dir)
    ledger_path = Path(ledger_path)
    figure_path = Path(figure_path)
    hypotheses_path = Path(hypotheses_path)
    repo_root = Path(repo_root)
    n_perm = int(n_perm)
    n_boot = int(n_boot)
    seed = int(seed)
    if n_perm < 1 or n_boot < 1:
        raise ValueError("n_perm and n_boot must be positive")

    if require_registration:
        registration = registration_provenance(repo_root, hypotheses_path)
    else:
        try:
            display_file = _relative_to_repo(repo_root, hypotheses_path).as_posix()
        except PreregistrationError:
            display_file = str(hypotheses_path)
        registration = {
            "commit": "unverified",
            "file": display_file,
            "sha256": sha256_file(hypotheses_path),
        }

    if not control_paths:
        raise ValueError("at least one control is required")
    if not replication_paths:
        raise ValueError("at least one replication is required")

    primary_records: list[TokenRecord] = list(
        iter_token_records(parse_ivtff_file(primary_path), source=primary_path.name)
    )
    if not primary_records:
        raise ValueError(f"primary transcription has no tokens: {primary_path}")

    replication_records: dict[str, list[TokenRecord]] = {}
    for path in replication_paths:
        stem = path.stem
        if stem in replication_records:
            raise ValueError(f"duplicate replication name: {stem!r}")
        replication_records[stem] = list(
            iter_token_records(parse_ivtff_file(path), source=path.name)
        )

    control_tokens: dict[str, list[str]] = {}
    for language in sorted(control_paths):
        tokens = read_control_tokens(control_paths[language])
        if not tokens:
            raise ValueError(
                f"control {language!r} has no tokens: {control_paths[language]}"
            )
        control_tokens[language] = tokens

    nulls_report = _load_nulls(phase1_dir)
    nulls_path = phase1_dir / "nulls.json"
    phase1_nulls_sha256 = sha256_file(nulls_path)

    input_hashes: dict[str, str] = {}
    input_paths = [primary_path, *replication_paths, *control_paths.values()]
    for path in input_paths:
        if path.name in input_hashes:
            raise ValueError(f"duplicate input filename in hashes: {path.name!r}")
        input_hashes[path.name] = sha256_file(path)
    input_hashes = {
        name: input_hashes[name] for name in sorted(input_hashes)
    }

    page_split = stratified_page_split(primary_records, HOLDOUT_FRACTION, seed)
    write_split_manifest(
        primary_records,
        page_split,
        out_dir / "split.json",
        seed=seed,
        holdout_fraction=HOLDOUT_FRACTION,
    )

    suite = run_hypothesis_suite(
        primary_records=primary_records,
        replication_records=replication_records,
        page_split=page_split,
        control_tokens=control_tokens,
        nulls_report=nulls_report,
        n_perm=n_perm,
        n_boot=n_boot,
        seed=seed,
        include_sensitivity=True,
    )

    hypotheses_raw = suite["hypotheses"]
    assert isinstance(hypotheses_raw, Mapping)
    hypotheses: dict[str, object] = dict(hypotheses_raw)
    summary_counts = {key: 0 for key in STATUS_KEYS}
    for hypothesis_id in sorted(hypotheses):
        row = hypotheses[hypothesis_id]
        assert isinstance(row, Mapping)
        status = row.get("status")
        if status not in summary_counts:
            raise ValueError(
                f"unexpected status {status!r} for {hypothesis_id}"
            )
        summary_counts[str(status)] += 1
    if set(hypotheses) != set(HYPOTHESIS_IDS) | set(DEFERRED_IDS):
        raise ValueError("hypothesis suite did not return all eight registry IDs")

    result: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "registration": registration,
        "input_hashes": input_hashes,
        "phase1_nulls_sha256": phase1_nulls_sha256,
        "split": suite["split"],
        "hypotheses": hypotheses,
        "bh": suite["bh"],
        "summary_counts": summary_counts,
    }

    _write_strict_json(out_dir / "hypotheses.json", result)
    _write_text(out_dir / "hypotheses.md", render_hypotheses_markdown(result))
    _write_text(ledger_path, render_ledger_markdown(result))
    _write_text(figure_path, render_effect_svg(result))
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Voynich Lab Phase 2 hypothesis pipeline."
    )
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument(
        "--replication",
        type=Path,
        action="append",
        default=[],
        help="Replication transcription (IVTFF); repeat at least once",
    )
    parser.add_argument(
        "--control",
        action="append",
        default=[],
        metavar="LANG=PATH",
        help="Known-language control text (CoNLL-U or plain text); repeat",
    )
    parser.add_argument(
        "--phase1-dir",
        type=Path,
        default=Path("data/processed"),
        help="Directory containing the Phase 1 nulls.json report",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, default=Path("LEDGER.md"))
    parser.add_argument(
        "--figure",
        type=Path,
        default=Path("reports/figures/hypotheses.svg"),
    )
    parser.add_argument(
        "--hypotheses-file",
        type=Path,
        default=Path("HYPOTHESES.md"),
    )
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--n-perm", type=int, default=N_PERM)
    parser.add_argument("--n-boot", type=int, default=N_BOOT)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args(argv)
    try:
        controls = _parse_control_specs(args.control)
        if not args.replication:
            raise ValueError("at least one --replication is required")
        if not controls:
            raise ValueError("at least one --control is required")
        result = run_phase2(
            primary_path=args.primary,
            replication_paths=args.replication,
            control_paths=controls,
            phase1_dir=args.phase1_dir,
            out_dir=args.out,
            ledger_path=args.ledger,
            figure_path=args.figure,
            hypotheses_path=args.hypotheses_file,
            repo_root=args.repo_root,
            n_perm=args.n_perm,
            n_boot=args.n_boot,
            seed=args.seed,
            require_registration=True,
        )
    except Exception as exc:
        print(f"phase2 failed: {exc}", file=sys.stderr)
        return 1
    counts = result.get("summary_counts", {})
    print(f"phase2 wrote {args.out} (summary_counts={counts})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
