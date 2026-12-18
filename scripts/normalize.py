from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

from scripts.ivtff import Transcription

_ILLEGIBLE_CODE_RE = re.compile(r"@\d+;")
_HAND_TAG_RE = re.compile(r"<@H=([^>]+)>")
_SECTIONS = (
    "herbal",
    "astronomical",
    "biological",
    "cosmological",
    "pharmaceutical",
    "recipes",
)
TOKEN_CSV_COLUMNS = (
    "source",
    "page",
    "locus",
    "line_no",
    "token_index",
    "raw",
    "normalized",
    "uncertain",
    "illegible",
    "section",
    "hand",
    "alphabet",
    "currier",
    "currier_hand",
)


@dataclass(frozen=True)
class Token:
    raw: str
    text: str
    uncertain: bool
    illegible: bool


@dataclass(frozen=True)
class TokenRecord:
    source: str
    page: str
    locus: str
    line_no: int
    token_index: int
    raw: str
    normalized: str
    uncertain: bool
    illegible: bool
    section: str
    hand: str
    alphabet: str
    currier: str = ""
    currier_hand: str = ""


def _find_bracket_end(text: str, start: int) -> int:
    """Return the index just past the matching ']' for '[' at start, or -1."""
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return -1


def _first_alternative(inner: str) -> str:
    bracket_depth = 0
    brace_depth = 0
    for index, char in enumerate(inner):
        if char == "[":
            bracket_depth += 1
        elif char == "]":
            bracket_depth = max(0, bracket_depth - 1)
        elif char == "{":
            brace_depth += 1
        elif char == "}":
            brace_depth = max(0, brace_depth - 1)
        elif char == ":" and bracket_depth == 0 and brace_depth == 0:
            return inner[:index]
    return inner


def _decode_option(text: str) -> tuple[str, bool, bool]:
    """Decode a chosen alternative: strip markup, keep ligature letters."""
    out: list[str] = []
    uncertain = False
    illegible = False
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char == "<":
            end = text.find(">", index + 1)
            if end == -1:
                out.append(char)
                index += 1
            else:
                index = end + 1
            continue
        if char in "{}":
            index += 1
            continue
        if char == "[":
            end = _find_bracket_end(text, index)
            if end == -1:
                index += 1
                continue
            sub_text, _, sub_illegible = _decode_option(
                _first_alternative(text[index + 1 : end - 1])
            )
            out.append(sub_text)
            uncertain = True
            illegible = illegible or sub_illegible
            index = end
            continue
        if char == "@":
            match = _ILLEGIBLE_CODE_RE.match(text, index)
            if match:
                out.append("?")
                illegible = True
                index = match.end()
                continue
        if char == "?":
            out.append("?")
            illegible = True
            index += 1
            continue
        out.append(char)
        index += 1
    return "".join(out), uncertain, illegible


def tokenize_locus(raw_text: str) -> list[Token]:
    tokens: list[Token] = []
    text_buf: list[str] = []
    raw_buf: list[str] = []
    uncertain = False
    illegible = False
    pending_uncertain = False

    def start_token_if_needed() -> None:
        nonlocal uncertain, pending_uncertain
        if not text_buf and pending_uncertain:
            uncertain = True
            pending_uncertain = False

    def add_text(text_piece: str, raw_piece: str | None = None) -> None:
        start_token_if_needed()
        text_buf.append(text_piece)
        raw_buf.append(text_piece if raw_piece is None else raw_piece)

    def flush() -> None:
        nonlocal uncertain, illegible
        text = "".join(text_buf).strip()
        raw_segment = "".join(raw_buf).strip()
        if text:
            tokens.append(
                Token(
                    raw=raw_segment or text,
                    text=text,
                    uncertain=uncertain,
                    illegible=illegible,
                )
            )
        text_buf.clear()
        raw_buf.clear()
        uncertain = False
        illegible = False

    index = 0
    length = len(raw_text)
    while index < length:
        char = raw_text[index]

        if char == "<":
            end = raw_text.find(">", index + 1)
            if end == -1:
                add_text("<")
                index += 1
                continue
            tag = raw_text[index : end + 1]
            # <-> and <~> are drawing intrusions and imply a word space.
            if tag in ("<->", "<~>"):
                flush()
            index = end + 1
            continue

        if char in "{}":
            # IVTFF ligature markers: keep contents, do not imply uncertainty.
            raw_buf.append(char)
            index += 1
            continue

        if char == "[":
            end = _find_bracket_end(raw_text, index)
            if end == -1:
                add_text("[")
                index += 1
                continue
            start_token_if_needed()
            inner = raw_text[index + 1 : end - 1]
            decoded, _, sub_illegible = _decode_option(
                _first_alternative(inner)
            )
            raw_buf.append(raw_text[index:end])
            if decoded:
                text_buf.append(decoded)
            uncertain = True
            illegible = illegible or sub_illegible
            index = end
            continue

        if char == "@":
            match = _ILLEGIBLE_CODE_RE.match(raw_text, index)
            if match:
                add_text("?", match.group(0))
                illegible = True
                index = match.end()
                continue

        if char == "?":
            add_text("?")
            illegible = True
            index += 1
            continue

        if char == ".":
            flush()
            index += 1
            continue

        if char == ",":
            if text_buf:
                uncertain = True
                flush()
            else:
                pending_uncertain = True
            index += 1
            continue

        if char.isspace() and not text_buf and not raw_buf:
            index += 1
            continue

        add_text(char)
        index += 1

    flush()
    return tokens


def normalize_token(raw: str) -> Token:
    tokens = tokenize_locus(raw)
    if not tokens:
        return Token(raw=raw, text="", uncertain=False, illegible=False)
    if len(tokens) == 1:
        return tokens[0]
    return Token(
        raw=raw,
        text="".join(token.text for token in tokens),
        uncertain=any(token.uncertain for token in tokens),
        illegible=any(token.illegible for token in tokens),
    )


def _normalize_section_comment(comment: str) -> str:
    return comment.casefold().replace("phamaceut", "pharmaceut")


def infer_section(comments: tuple[str, ...] | list[str]) -> str:
    lowered = [_normalize_section_comment(comment) for comment in comments]
    for section in _SECTIONS:
        if any(section in comment for comment in lowered):
            return section
    return ""


def _split_by_hand(
    raw_text: str, current_hand: str
) -> tuple[list[tuple[str, str]], str]:
    if not _HAND_TAG_RE.search(raw_text):
        return [(current_hand, raw_text)], current_hand
    segments: list[tuple[str, str]] = []
    position = 0
    for match in _HAND_TAG_RE.finditer(raw_text):
        if match.start() > position:
            segments.append((current_hand, raw_text[position : match.start()]))
        current_hand = match.group(1)
        position = match.end()
    if position < len(raw_text):
        segments.append((current_hand, raw_text[position:]))
    return segments, current_hand


def iter_token_records(
    transcription: Transcription, source: str
) -> Iterator[TokenRecord]:
    pages = {page.page_id: page for page in transcription.pages}
    alphabet = transcription.header.get("alphabet", "")
    hand_state: dict[str, str] = {}
    for locus in transcription.loci:
        page = pages.get(locus.page_id)
        comments = page.comments if page is not None else ()
        section = infer_section(comments)
        page_hand = page.vars.get("$H", "") if page is not None else ""
        page_currier = page.vars.get("$L", "") if page is not None else ""
        page_currier_hand = page.vars.get("$C", "") if page is not None else ""
        current_hand = hand_state.get(locus.page_id, page_hand)
        token_index = 0
        segments, current_hand = _split_by_hand(locus.raw_text, current_hand)
        hand_state[locus.page_id] = current_hand
        for hand, segment in segments:
            for token in tokenize_locus(segment):
                yield TokenRecord(
                    source=source,
                    page=locus.page_id,
                    locus=locus.locus_id,
                    line_no=locus.line_no,
                    token_index=token_index,
                    raw=token.raw,
                    normalized=token.text,
                    uncertain=token.uncertain,
                    illegible=token.illegible,
                    section=section,
                    hand=hand,
                    alphabet=alphabet,
                    currier=page_currier,
                    currier_hand=page_currier_hand,
                )
                token_index += 1


def write_token_csv(records: Iterable[TokenRecord], path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(TOKEN_CSV_COLUMNS))
        writer.writeheader()
        for record in records:
            writer.writerow(
                {
                    "source": record.source,
                    "page": record.page,
                    "locus": record.locus,
                    "line_no": record.line_no,
                    "token_index": record.token_index,
                    "raw": record.raw,
                    "normalized": record.normalized,
                    "uncertain": 1 if record.uncertain else 0,
                    "illegible": 1 if record.illegible else 0,
                    "section": record.section,
                    "hand": record.hand,
                    "alphabet": record.alphabet,
                    "currier": record.currier,
                    "currier_hand": record.currier_hand,
                }
            )


def read_token_csv(path: Path) -> list[TokenRecord]:
    records: list[TokenRecord] = []
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            records.append(
                TokenRecord(
                    source=row["source"],
                    page=row["page"],
                    locus=row["locus"],
                    line_no=int(row["line_no"]),
                    token_index=int(row["token_index"]),
                    raw=row["raw"],
                    normalized=row["normalized"],
                    uncertain=row["uncertain"] == "1",
                    illegible=row["illegible"] == "1",
                    section=row["section"],
                    hand=row["hand"],
                    alphabet=row["alphabet"],
                    currier=row.get("currier", ""),
                    currier_hand=row.get("currier_hand", ""),
                )
            )
    return records
