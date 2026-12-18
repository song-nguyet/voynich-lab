from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from scripts.ivtff import parse_ivtff_file
from scripts.normalize import iter_token_records, write_token_csv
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
    index_of_coincidence,
    shannon_entropy,
    word_length_histogram,
    write_baseline_json,
    zipf_slope,
)


def _null_summary(tokens: Sequence[str]) -> dict[str, object]:
    glyph_counts = Counter(char for token in tokens for char in token)
    word_counts = Counter(tokens)
    return {
        "n_tokens": len(tokens),
        "n_types": len(word_counts),
        "entropy_glyph": shannon_entropy(glyph_counts),
        "entropy_word": shannon_entropy(word_counts),
        "index_of_coincidence": index_of_coincidence("".join(tokens)),
        "zipf_slope": zipf_slope(word_counts),
        "word_length_histogram": word_length_histogram(tokens),
    }


def run_phase1(
    primary_path: Path,
    replication_paths: Sequence[Path],
    out_dir: Path,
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
    for replication_path in replication_paths:
        replication_path = Path(replication_path)
        replication_transcription = parse_ivtff_file(replication_path)
        replication_records = list(
            iter_token_records(
                replication_transcription, source=replication_path.name
            )
        )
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
    token_count = len(primary_tokens)
    generated_tokens = {
        "shuffle_words": shuffle_words(primary_tokens, seed=1),
        "shuffle_glyphs_within_words": shuffle_glyphs_within_words(
            primary_tokens, seed=1
        ),
        "unigram_random": unigram_random(
            primary_tokens, seed=1, n=token_count
        ),
        "bigram_markov": bigram_markov(
            primary_tokens, seed=1, n=token_count
        ),
        "self_citation": self_citation(primary_tokens, seed=1),
        "grille_generate": grille_generate(
            primary_tokens, seed=1, n=token_count
        ),
    }
    null_models = {
        name: _null_summary(tokens)
        for name, tokens in generated_tokens.items()
    }
    nulls_report = {"seed": 1, "models": null_models}
    (out / "nulls.json").write_text(
        json.dumps(nulls_report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    return {
        "baseline": baseline,
        "reconciliations": reconciliations,
        "null_models": null_models,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Voynich Lab Phase 1 pipeline."
    )
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument(
        "--replication", type=Path, action="append", default=[]
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        run_phase1(args.primary, args.replication, args.out)
    except Exception as exc:
        print(f"phase1 failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
