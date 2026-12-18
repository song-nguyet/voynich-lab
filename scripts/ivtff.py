from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_PAGE_RE = re.compile(r"^<([^,>]+)>\s*(.*)$")
_LOCUS_RE = re.compile(r"^<([^>]+)>\s*(.*)$")
_SPEC_RE = re.compile(r"^([@+=*&~!/])([A-Za-z0-9]+)$")
_VAR_RE = re.compile(r"(\$[A-Z])=([^\s>]+)")


class IvtffParseError(ValueError):
    """Raised when an IVTFF line cannot be parsed."""


@dataclass(frozen=True)
class Page:
    page_id: str
    vars: dict[str, str]
    comments: tuple[str, ...] = ()


@dataclass(frozen=True)
class Locus:
    locus_id: str
    page_id: str
    line_no: int
    marker: str
    locus_type: str
    raw_text: str


@dataclass(frozen=True)
class Transcription:
    source: str
    header: dict[str, str]
    pages: tuple[Page, ...]
    loci: tuple[Locus, ...]
    warnings: tuple[str, ...] = ()


def parse_ivtff(text: str, source: str = "<memory>") -> Transcription:
    header: dict[str, str] = {}
    pages: list[Page] = []
    loci: list[Locus] = []
    warnings: list[str] = []

    for line_no, line in enumerate(text.splitlines(), start=1):
        if line.startswith("#="):
            parts = line[2:].split()
            if not parts or parts[0] != "IVTFF":
                raise IvtffParseError(f"line {line_no}: invalid IVTFF header")
            header = {"format": parts[0]}
            if len(parts) > 1:
                header["alphabet"] = parts[1]
            if len(parts) > 2:
                header["version"] = parts[2]
            if len(parts) > 3:
                header["flags"] = " ".join(parts[3:])
            continue

        if line.startswith("#"):
            content = line[1:].strip()
            if content and pages:
                previous = pages[-1]
                pages[-1] = Page(
                    previous.page_id,
                    previous.vars,
                    previous.comments + (content,),
                )
            continue

        if not line.strip():
            continue

        if line.startswith("<"):
            page_match = _PAGE_RE.match(line)
            if page_match and page_match.group(2).startswith("<!"):
                page_id = page_match.group(1)
                rest = page_match.group(2)
                page_vars = dict(_VAR_RE.findall(rest))
                pages.append(Page(page_id, page_vars, ()))
                continue

            locus_match = _LOCUS_RE.match(line)
            if not locus_match:
                raise IvtffParseError(f"line {line_no}: invalid line")

            full_id = locus_match.group(1)
            raw_text = locus_match.group(2)
            if "," not in full_id:
                raise IvtffParseError(
                    f"line {line_no}: invalid locus spec (missing comma): <{full_id}>"
                )
            locus_id, spec = full_id.split(",", 1)
            spec_match = _SPEC_RE.match(spec)
            if not spec_match:
                raise IvtffParseError(
                    f"line {line_no}: invalid locus spec {spec!r} in <{full_id}>"
                )
            if "." not in locus_id:
                raise IvtffParseError(
                    f"line {line_no}: locus missing line number: {locus_id!r}"
                )
            page_id, _, line_part = locus_id.rpartition(".")
            try:
                parsed_line_no = int(line_part)
            except ValueError as exc:
                raise IvtffParseError(
                    f"line {line_no}: invalid locus line number: {line_part!r}"
                ) from exc
            if not page_id:
                raise IvtffParseError(
                    f"line {line_no}: locus missing page: {locus_id!r}"
                )
            loci.append(
                Locus(
                    locus_id=locus_id,
                    page_id=page_id,
                    line_no=parsed_line_no,
                    marker=spec_match.group(1),
                    locus_type=spec_match.group(2),
                    raw_text=raw_text,
                )
            )
            continue

        warnings.append(f"line {line_no}: unrecognized line: {line}")

    return Transcription(
        source=source,
        header=header,
        pages=tuple(pages),
        loci=tuple(loci),
        warnings=tuple(warnings),
    )


def parse_ivtff_file(path: Path) -> Transcription:
    path = Path(path)
    return parse_ivtff(path.read_text(encoding="utf-8"), source=str(path))
