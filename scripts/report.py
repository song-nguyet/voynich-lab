from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape


def _format_metric(value: object) -> str:
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def _escape_md(value: str) -> str:
    return value.replace("|", "\\|")


def _render_counts_section(title: str, counts: Mapping[object, object]) -> list[str]:
    lines = ["", f"## {title}", ""]
    if not counts:
        lines.append("_(none)_")
        return lines
    lines.extend(["| Name | Tokens |", "| --- | --- |"])
    ordered = sorted(
        counts.items(),
        key=lambda item: (-int(item[1]), str(item[0])),
    )
    for name, count in ordered:
        label = str(name) if str(name) else "(unlabelled)"
        lines.append(f"| {_escape_md(label)} | {count} |")
    return lines


def render_baseline_markdown(report: dict[str, object]) -> str:
    lines = [
        "# Voynich baseline",
        "",
        "Descriptive measurements only; no decipherment claim is made.",
        "",
        "## Key metrics",
        "",
        "| Metric | Value |",
        "| --- | --- |",
    ]
    metrics = [
        ("Tokens", report.get("n_tokens", 0)),
        ("Types", report.get("n_types", 0)),
        ("Glyph entropy (bits)", report.get("entropy_glyph", 0.0)),
        (
            "Conditional glyph entropy (bits)",
            report.get("entropy_glyph_conditional", 0.0),
        ),
        ("Word entropy (bits)", report.get("entropy_word", 0.0)),
        (
            "Index of coincidence",
            report.get("index_of_coincidence", 0.0),
        ),
        ("Zipf slope", report.get("zipf_slope", 0.0)),
        (
            "Line-initial vs medial JS",
            report.get("line_initial_vs_medial_js", 0.0),
        ),
        (
            "Line-initial mean word length",
            report.get("line_initial_mean_word_length", 0.0),
        ),
        (
            "Line-medial mean word length",
            report.get("line_medial_mean_word_length", 0.0),
        ),
    ]
    for name, value in metrics:
        lines.append(f"| {name} | {_format_metric(value)} |")

    lines.extend(["", "## Top words", ""])
    top_words = report.get("top_words", []) or []
    if top_words:
        lines.extend(["| Word | Count |", "| --- | --- |"])
        for item in top_words:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                word, count = item[0], item[1]
                lines.append(f"| {_escape_md(str(word))} | {count} |")
    else:
        lines.append("_(none)_")

    sections = report.get("section_counts", {}) or {}
    hands = report.get("hand_counts", {}) or {}
    currier = report.get("currier_counts", {}) or {}
    currier_hands = report.get("currier_hand_counts", {}) or {}
    lines.extend(
        _render_counts_section(
            "Sections", sections if isinstance(sections, Mapping) else {}
        )
    )
    lines.extend(
        _render_counts_section("Hands", hands if isinstance(hands, Mapping) else {})
    )
    lines.extend(
        _render_counts_section(
            "Currier languages", currier if isinstance(currier, Mapping) else {}
        )
    )
    lines.extend(
        _render_counts_section(
            "Currier hands",
            currier_hands if isinstance(currier_hands, Mapping) else {},
        )
    )

    positions = report.get("glyph_position_counts", {})
    if isinstance(positions, Mapping) and positions:
        lines.extend(["", "## Glyph positions", ""])
        lines.extend(
            [
                "| Glyph | First | Middle | Last |",
                "| --- | --- | --- | --- |",
            ]
        )
        ordered = sorted(
            positions.items(),
            key=lambda item: (
                -(sum(item[1].values()) if isinstance(item[1], Mapping) else 0),
                str(item[0]),
            ),
        )
        for glyph, counts in ordered:
            if not isinstance(counts, Mapping):
                continue
            lines.append(
                f"| {_escape_md(str(glyph))} | {counts.get('first', 0)} | "
                f"{counts.get('middle', 0)} | {counts.get('last', 0)} |"
            )

    subsets = report.get("subset_summaries", {})
    if isinstance(subsets, Mapping) and subsets:
        lines.extend(["", "## Subset summaries", ""])
        lines.extend(
            [
                "| Group | Name | Tokens | Types | Word entropy | Zipf slope |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for group in ("section", "hand", "currier", "currier_hand"):
            group_values = subsets.get(group, {})
            if not isinstance(group_values, Mapping):
                continue
            for name, metrics in sorted(group_values.items()):
                if not isinstance(metrics, Mapping):
                    continue
                label = str(name) if str(name) else "(unlabelled)"
                lines.append(
                    f"| {_escape_md(group)} | {_escape_md(label)} | "
                    f"{metrics.get('n_tokens', 0)} | {metrics.get('n_types', 0)} | "
                    f"{_format_metric(metrics.get('entropy_word', 0.0))} | "
                    f"{_format_metric(metrics.get('zipf_slope', 0.0))} |"
                )
    return "\n".join(lines) + "\n"


def render_zipf_svg(
    counts: Mapping[str, int], width: int = 640, height: int = 400
) -> str:
    frequencies = sorted(
        (int(count) for count in counts.values() if int(count) > 0),
        reverse=True,
    )
    if len(frequencies) < 2:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}" viewBox="0 0 {width} {height}">\n'
            '  <rect width="100%" height="100%" fill="#ffffff"/>\n'
            f'  <text x="{width / 2:.1f}" y="{height / 2:.1f}" '
            'text-anchor="middle" font-family="sans-serif" font-size="14" '
            'fill="#333333">Not enough points for a Zipf plot '
            "(need at least 2 nonzero counts).</text>\n"
            "</svg>\n"
        )

    count = len(frequencies)
    log_ranks = [math.log10(rank) for rank in range(1, count + 1)]
    log_freqs = [math.log10(freq) for freq in frequencies]

    left, right, top, bottom = 64.0, 24.0, 36.0, 56.0
    plot_width = max(1.0, width - left - right)
    plot_height = max(1.0, height - top - bottom)

    x_min = min(log_ranks)
    x_max = max(log_ranks)
    if x_max == x_min:
        x_max = x_min + 1.0
    y_min = min(log_freqs)
    y_max = max(log_freqs)
    if y_max == y_min:
        y_min -= 0.5
        y_max += 0.5

    def sx(value: float) -> float:
        return left + (value - x_min) / (x_max - x_min) * plot_width

    def sy(value: float) -> float:
        return top + (y_max - value) / (y_max - y_min) * plot_height

    coordinates = [
        (sx(log_rank), sy(log_freq))
        for log_rank, log_freq in zip(log_ranks, log_freqs, strict=True)
    ]
    points_attr = " ".join(f"{x:.2f},{y:.2f}" for x, y in coordinates)
    baseline_y = top + plot_height

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        '  <rect width="100%" height="100%" fill="#ffffff"/>',
        f'  <text x="{width / 2:.1f}" y="22" text-anchor="middle" '
        'font-family="sans-serif" font-size="14" fill="#222222">'
        "Zipf plot (log10 rank vs log10 frequency)</text>",
        f'  <line x1="{left:.1f}" y1="{top:.1f}" x2="{left:.1f}" '
        f'y2="{baseline_y:.1f}" stroke="#333333" stroke-width="1"/>',
        f'  <line x1="{left:.1f}" y1="{baseline_y:.1f}" '
        f'x2="{left + plot_width:.1f}" y2="{baseline_y:.1f}" '
        'stroke="#333333" stroke-width="1"/>',
        f'  <text x="{left:.1f}" y="{baseline_y + 18:.1f}" text-anchor="middle" '
        'font-family="sans-serif" font-size="11" fill="#333333">1</text>',
        f'  <text x="{left + plot_width:.1f}" y="{baseline_y + 18:.1f}" '
        f'text-anchor="middle" font-family="sans-serif" font-size="11" '
        f'fill="#333333">{count}</text>',
        f'  <text x="{left + plot_width / 2:.1f}" y="{height - 12:.1f}" '
        'text-anchor="middle" font-family="sans-serif" font-size="12" '
        'fill="#333333">Rank (log10 scale)</text>',
        f'  <text x="18" y="{top + plot_height / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {top + plot_height / 2:.1f})" '
        'font-family="sans-serif" font-size="12" fill="#333333">'
        "Frequency (log10 scale)</text>",
        f'  <polyline points="{xml_escape(points_attr)}" fill="none" '
        'stroke="#1f4e79" stroke-width="2"/>',
    ]
    for x, y in coordinates:
        lines.append(
            f'  <circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="#1f4e79"/>'
        )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def write_baseline_report(
    report: dict[str, object], markdown_path: Path, svg_path: Path
) -> None:
    markdown_path = Path(markdown_path)
    svg_path = Path(svg_path)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.parent.mkdir(parents=True, exist_ok=True)

    markdown_path.write_text(render_baseline_markdown(report), encoding="utf-8")
    counts = report.get("word_counts", {})
    if not isinstance(counts, Mapping):
        counts = {}
    svg_path.write_text(render_zipf_svg(counts), encoding="utf-8")
