import tempfile
import unittest
from pathlib import Path

from scripts.ivtff import parse_ivtff
from scripts.normalize import (
    Token,
    infer_section,
    iter_token_records,
    normalize_token,
    read_token_csv,
    tokenize_locus,
    write_token_csv,
)

SAMPLE = """#=IVTFF Eva- 2.0 M 5
<f1r> <! $Q=A $H=1>
# herbal
<f1r.1,@P0> <%>fachys.ykal<->sory.ckhar<$>
<f1r.2,+P0> {c'y}.o,@252;dain.?
"""


class NormalizeTests(unittest.TestCase):
    def test_tokenize_markup_and_line_break(self):
        tokens = tokenize_locus("<%>fachys.ykal<->sory.ckhar<$>")
        self.assertEqual([t.text for t in tokens], ["fachys", "ykal", "sory", "ckhar"])
        self.assertFalse(any(t.uncertain or t.illegible for t in tokens))

    def test_uncertain_and_illegible_flags(self):
        tokens = tokenize_locus("{c'y}.o,@252;dain.?")
        self.assertEqual(tokens[0].text, "c'y")
        self.assertTrue(tokens[0].uncertain)
        self.assertEqual(tokens[1].text, "o")
        self.assertTrue(tokens[1].uncertain)
        self.assertTrue(tokens[2].illegible)
        self.assertTrue(tokens[3].illegible)

    def test_high_ascii_preserved(self):
        tokens = tokenize_locus("daiin.\u00e9")
        self.assertEqual(tokens[1].text, "\u00e9")

    def test_infer_section(self):
        self.assertEqual(infer_section(["page 1", "herbal"]), "herbal")
        self.assertEqual(infer_section(["astronomical"]), "astronomical")
        self.assertEqual(infer_section(["unknown"]), "")

    def test_iter_and_csv_roundtrip(self):
        t = parse_ivtff(SAMPLE, source="sample")
        records = list(iter_token_records(t, "sample"))
        self.assertTrue(records)
        self.assertEqual(records[0].section, "herbal")
        self.assertEqual(records[0].hand, "1")
        self.assertEqual(records[0].alphabet, "Eva-")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "tokens.csv"
            write_token_csv(records, path)
            back = read_token_csv(path)
            self.assertEqual([r.normalized for r in back], [r.normalized for r in records])
            self.assertEqual([r.uncertain for r in back], [r.uncertain for r in records])
