from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from scripts.compare import (
    bootstrap_records_ci,
    compare_with_controls,
    distribution_divergences,
    feature_stability,
    permutation_test_mean_difference,
    render_comparison_markdown,
    sample_tokens,
    summarize_null,
    token_metrics,
    word_length_js,
)
from scripts.controls import read_control_tokens
from scripts.ivtff import parse_ivtff_file
from scripts.normalize import TokenRecord, iter_token_records, write_token_csv
from scripts.nulls import (
    bigram_markov,
    grille_generate,
    self_citation,
    shuffle_glyphs_within_words,
    shuffle_words,
    unigram_random,
)
from scripts.reconcile import (
    reconcile_records,
    render_reconciliation_markdown,
    write_reconciliation_json,
    write_unstable_loci_csv,
)
from scripts.report import write_baseline_report
from scripts.stats import (
    baseline_report,
    benjamini_hochberg,
    write_baseline_json,
)

NULL_SEEDS = tuple(range(1, 21))
BALANCED_SAMPLE_SEED = 1
BOOTSTRAP_REPLICATES = 1000
PERMUTATION_REPLICATES = 10000


def _null_generators() -> dict[str, Callable[[Sequence[str], int, int], list[str]]]:
    return {
        "shuffle_words": lambda tokens, seed, n: shuffle_words(tokens, seed),
        "shuffle_glyphs_within_words": (
            lambda tokens, seed, n: shuffle_glyphs_within_words(tokens, seed)
        ),
        "unigram_random": (
            lambda tokens, seed, n: unigram_random(tokens, seed, n=n)
        ),
        "bigram_markov": (
            lambda tokens, seed, n: bigram_markov(tokens, seed, n=n)
        ),
        "self_citation": (
            lambda tokens, seed, n: self_citation(tokens, seed)
        ),
        "grille_generate": (
            lambda tokens, seed, n: grille_generate(tokens, seed, n=n)
        ),
    }


def run_nulls(
    primary_tokens: Sequence[str],
    baseline_metrics: Mapping[str, float],
    seeds: Sequence[int] = NULL_SEEDS,
    include_per_seed: bool = True,
) -> dict[str, object]:
    """Run all seeded null models and summarize them against the baseline."""
    tokens = list(primary_tokens)
    count = len(tokens)
    models: dict[str, object] = {}
    for name, generator in _null_generators().items():
        per_seed: list[dict[str, object]] = []
        values: list[dict[str, float]] = []
        js_values: list[float] = []
        for seed in seeds:
            generated = generator(tokens, int(seed), count)
            metrics = token_metrics(generated)
            js_word_length = word_length_js(tokens, generated)
            per_seed.append(
                {
                    "seed": int(seed),
                    "metrics": metrics,
                    "js_word_length": js_word_length,
                }
            )
            values.append(metrics)
            js_values.append(js_word_length)
        payload: dict[str, object] = {
            "seeds": [int(seed) for seed in seeds],
            "summary": summarize_null(values, baseline_metrics, js_values),
        }
        if include_per_seed:
            payload["per_seed"] = per_seed
        models[name] = payload
    return {
        "schema_version": "voynich-nulls/1.0",
        "seeds": [int(seed) for seed in seeds],
        "baseline": dict(baseline_metrics),
        "models": models,
    }


def _word_lengths(records: Sequence[TokenRecord]) -> list[float]:
    return [float(len(record.normalized)) for record in records]


def _run_permutation_suite(
    records: Sequence[TokenRecord],
    n_perm: int = PERMUTATION_REPLICATES,
    seed: int = 1,
) -> dict[str, object]:
    tests: dict[str, dict[str, object]] = {}

    initial = [
        float(len(record.normalized))
        for record in records
        if record.token_index == 0
    ]
    medial = [
        float(len(record.normalized))
        for record in records
        if record.token_index != 0
    ]
    if initial and medial:
        tests["line_initial_vs_medial_word_length"] = (
            permutation_test_mean_difference(
                initial, medial, n_perm=n_perm, seed=seed
            )
        )

    for label, field, values in (
        ("currier", "currier", ("A", "B")),
        ("hand", "hand", ()),
        ("section", "section", ()),
    ):
        if values:
            groups = {
                value: _word_lengths(
                    [record for record in records if getattr(record, field) == value]
                )
                for value in values
            }
            if groups[values[0]] and groups[values[1]]:
                tests[f"{label}_{values[0]}_vs_{values[1]}_word_length"] = (
                    permutation_test_mean_difference(
                        groups[values[0]],
                        groups[values[1]],
                        n_perm=n_perm,
                        seed=seed,
                    )
                )
            continue

        counts = Counter(getattr(record, field) for record in records)
        present = [
            (value, count)
            for value, count in counts.most_common()
            if value and count > 0
        ]
        if len(present) >= 2:
            first, second = present[0][0], present[1][0]
            first_values = _word_lengths(
                [record for record in records if getattr(record, field) == first]
            )
            second_values = _word_lengths(
                [record for record in records if getattr(record, field) == second]
            )
            if first_values and second_values:
                tests[f"{label}_{first}_vs_{second}_word_length"] = (
                    permutation_test_mean_difference(
                        first_values,
                        second_values,
                        n_perm=n_perm,
                        seed=seed,
                    )
                )

    ordered_names = list(tests)
    q_values = benjamini_hochberg(
        [float(tests[name]["p_value"]) for name in ordered_names]
    )
    for name, q_value in zip(ordered_names, q_values, strict=True):
        tests[name]["q_value"] = q_value
    return {
        "n_perm": int(n_perm),
        "seed": int(seed),
        "correction": "benjamini-hochberg",
        "tests": tests,
    }


def _null_summary_view(nulls_report: Mapping[str, object]) -> dict[str, object]:
    models = nulls_report.get("models", {})
    if not isinstance(models, Mapping):
        models = {}
    transcriptions = nulls_report.get("transcriptions", {})
    if not isinstance(transcriptions, Mapping):
        transcriptions = {}
    return {
        "seeds": nulls_report.get("seeds", []),
        "models": {
            name: {
                "seeds": payload.get("seeds", []),
                "summary": payload.get("summary", {}),
            }
            for name, payload in models.items()
            if isinstance(payload, Mapping)
        },
        "transcriptions": {
            str(name): {
                "baseline": payload.get("baseline", {}),
                "models": {
                    model_name: {"summary": model_payload.get("summary", {})}
                    for model_name, model_payload in payload.get(
                        "models", {}
                    ).items()
                    if isinstance(model_payload, Mapping)
                },
            }
            for name, payload in transcriptions.items()
            if isinstance(payload, Mapping)
        },
    }


def build_comparison(
    primary_name: str,
    primary_records: Sequence[TokenRecord],
    replication_tokens: Mapping[str, Sequence[str]],
    control_paths: Mapping[str, Path] | None,
    baseline_metrics: Mapping[str, float],
    nulls_report: Mapping[str, object],
    n_boot: int = BOOTSTRAP_REPLICATES,
    n_perm: int = PERMUTATION_REPLICATES,
    sample_seed: int = BALANCED_SAMPLE_SEED,
) -> dict[str, object]:
    primary_tokens = [record.normalized for record in primary_records]
    transcriptions_raw: dict[str, list[str]] = {primary_name: primary_tokens}
    for name, tokens in replication_tokens.items():
        transcriptions_raw[str(name)] = list(tokens)
    controls_raw: dict[str, list[str]] = {}
    for language, path in sorted((control_paths or {}).items()):
        controls_raw[str(language)] = read_control_tokens(Path(path))

    lengths = [len(tokens) for tokens in transcriptions_raw.values()]
    lengths.extend(len(tokens) for tokens in controls_raw.values())
    balanced_n = min(lengths) if lengths else 0

    balanced_tokens: dict[str, dict[str, list[str]]] = {
        "transcriptions": {},
        "controls": {},
    }
    for name, tokens in transcriptions_raw.items():
        balanced_tokens["transcriptions"][name] = sample_tokens(
            tokens, balanced_n, seed=sample_seed
        )
    for language, tokens in controls_raw.items():
        balanced_tokens["controls"][language] = sample_tokens(
            tokens, balanced_n, seed=sample_seed
        )

    transcriptions_balanced = {
        name: token_metrics(tokens)
        for name, tokens in balanced_tokens["transcriptions"].items()
    }
    controls_balanced = {
        language: token_metrics(tokens)
        for language, tokens in balanced_tokens["controls"].items()
    }

    control_comparison: dict[str, object] = {}
    distribution_vs_controls: dict[str, object] = {}
    if controls_balanced:
        control_comparison = compare_with_controls(
            transcriptions_balanced, controls_balanced
        )["metrics"]
        primary_balanced = balanced_tokens["transcriptions"][primary_name]
        for language, tokens in balanced_tokens["controls"].items():
            distribution_vs_controls[language] = distribution_divergences(
                primary_balanced, tokens
            )

    distribution_vs_transcriptions: dict[str, object] = {}
    primary_balanced = balanced_tokens["transcriptions"][primary_name]
    for name, tokens in balanced_tokens["transcriptions"].items():
        if name == primary_name:
            continue
        distribution_vs_transcriptions[name] = distribution_divergences(
            primary_balanced, tokens
        )

    bootstrap_ci = bootstrap_records_ci(
        primary_records, n_boot=n_boot, seed=1
    )
    permutation_tests = _run_permutation_suite(
        primary_records, n_perm=n_perm, seed=1
    )
    null_view = _null_summary_view(nulls_report)
    stability = feature_stability(control_comparison, null_view)

    return {
        "schema_version": "voynich-comparison/1.0",
        "balanced_sample_tokens": balanced_n,
        "balanced_sample_seed": sample_seed,
        "transcriptions": sorted(transcriptions_raw),
        "controls": sorted(controls_raw),
        "transcriptions_balanced": transcriptions_balanced,
        "controls_balanced": controls_balanced,
        "control_comparison": control_comparison,
        "distribution_comparison": {
            "vs_controls": distribution_vs_controls,
            "vs_transcriptions": distribution_vs_transcriptions,
        },
        "null_summary": null_view,
        "bootstrap_ci": bootstrap_ci,
        "permutation_tests": permutation_tests,
        "feature_stability": stability,
        "baseline_metrics": dict(baseline_metrics),
    }


def run_phase1(
    primary_path: Path,
    replication_paths: Sequence[Path],
    out_dir: Path,
    control_paths: Mapping[str, Path] | None = None,
    n_boot: int = BOOTSTRAP_REPLICATES,
    n_perm: int = PERMUTATION_REPLICATES,
) -> dict[str, object]:
    primary_path = Path(primary_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    primary_transcription = parse_ivtff_file(primary_path)
    primary_records = list(
        iter_token_records(primary_transcription, source=primary_path.name)
    )
    write_token_csv(primary_records, out / "tokens.csv")

    reconciliations: dict[str, object] = {}
    replication_tokens: dict[str, list[str]] = {}
    for replication_path in replication_paths:
        replication_path = Path(replication_path)
        replication_transcription = parse_ivtff_file(replication_path)
        replication_records = list(
            iter_token_records(
                replication_transcription, source=replication_path.name
            )
        )
        replication_tokens[replication_path.stem] = [
            record.normalized for record in replication_records
        ]
        reconciliation = reconcile_records(primary_records, replication_records)
        write_reconciliation_json(
            reconciliation,
            out / f"reconciliation_{replication_path.stem}.json",
        )
        reconciliations[replication_path.stem] = reconciliation

    (out / "reconciliation.md").write_text(
        render_reconciliation_markdown(reconciliations), encoding="utf-8"
    )
    write_unstable_loci_csv(reconciliations, out / "unstable_loci.csv")

    baseline = baseline_report(primary_records)
    write_baseline_json(baseline, out / "baseline.json")
    write_baseline_report(
        baseline,
        out / "baseline.md",
        out / "zipf.svg",
    )

    primary_tokens = [record.normalized for record in primary_records]
    baseline_metrics = token_metrics(primary_tokens)
    nulls_report = run_nulls(primary_tokens, baseline_metrics)
    transcriptions_nulls: dict[str, object] = {
        primary_path.stem: {
            "baseline": baseline_metrics,
            "models": {
                name: {"summary": payload["summary"]}
                for name, payload in nulls_report["models"].items()
            },
        }
    }
    for name, tokens in replication_tokens.items():
        replication_baseline = token_metrics(tokens)
        replication_nulls = run_nulls(
            tokens, replication_baseline, include_per_seed=False
        )
        transcriptions_nulls[name] = {
            "baseline": replication_baseline,
            "models": {
                model_name: {"summary": payload["summary"]}
                for model_name, payload in replication_nulls["models"].items()
            },
        }
    nulls_report["transcriptions"] = transcriptions_nulls
    (out / "nulls.json").write_text(
        json.dumps(nulls_report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    comparison = build_comparison(
        primary_path.stem,
        primary_records,
        replication_tokens,
        control_paths,
        baseline_metrics,
        nulls_report,
        n_boot=n_boot,
        n_perm=n_perm,
    )
    (out / "comparison.json").write_text(
        json.dumps(comparison, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out / "comparison.md").write_text(
        render_comparison_markdown(comparison), encoding="utf-8"
    )

    return {
        "baseline": baseline,
        "reconciliations": reconciliations,
        "null_models": nulls_report["models"],
        "comparison": comparison,
    }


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


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Voynich Lab Phase 1 pipeline."
    )
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument(
        "--replication", type=Path, action="append", default=[]
    )
    parser.add_argument(
        "--control",
        action="append",
        default=[],
        metavar="LANG=PATH",
        help="Known-language control text (CoNLL-U or plain text)",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        controls = _parse_control_specs(args.control)
        run_phase1(
            args.primary,
            args.replication,
            args.out,
            control_paths=controls,
        )
    except Exception as exc:
        print(f"phase1 failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
