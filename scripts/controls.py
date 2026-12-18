from __future__ import annotations

from pathlib import Path

CONTROL_LANGUAGES = {
    "lat": "Latin",
    "ita": "Italian",
    "deu": "German",
    "heb": "Hebrew",
    "arb": "Arabic",
}


def extract_conllu_tokens(text: str) -> list[str]:
    """Extract lowercased word forms from CoNLL-U, skipping punctuation."""
    tokens: list[str] = []
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) < 4:
            continue
        token_id = fields[0]
        if "-" in token_id or "." in token_id:
            continue
        if fields[3] == "PUNCT":
            continue
        form = fields[1].strip()
        if not form or not any(char.isalnum() for char in form):
            continue
        tokens.append(form.casefold())
    return tokens


def read_control_tokens(path: Path) -> list[str]:
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".conllu":
        return extract_conllu_tokens(text)
    return [
        token.casefold()
        for token in text.split()
        if any(char.isalnum() for char in token)
    ]
