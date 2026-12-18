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
        # Braces are IVTFF ligature markers, not uncertainty markers.
        self.assertFalse(tokens[0].uncertain)
        self.assertEqual(tokens[1].text, "o")
        self.assertTrue(tokens[1].uncertain)
        self.assertEqual(tokens[2].text, "?dain")
        self.assertTrue(tokens[2].illegible)
        self.assertTrue(tokens[3].illegible)

    def test_bracket_alternatives_choose_first(self):
        tokens = tokenize_locus(
            "dai[{cto}:@194;]y.ok[a:o]in.[sh:{@209;h}]ody.[y:?]a.x[?:a]"
        )
        self.assertEqual(
            [t.text for t in tokens],
            ["daictoy", "okain", "shody", "ya", "x?"],
        )
        self.assertTrue(all(t.uncertain for t in tokens))
        self.assertEqual([t.illegible for t in tokens], [False, False, False, False, True])

    def test_drawing_intrusion_variants(self):
        tokens = tokenize_locus("aiin<->shy<~>ol.chckhy")
        self.assertEqual([t.text for t in tokens], ["aiin", "shy", "ol", "chckhy"])
        self.assertFalse(any(t.uncertain or t.illegible for t in tokens))

    def test_ligature_braces_keep_contents(self):
        tokens = tokenize_locus("{ck}eo.{@209;h}")
        self.assertEqual(tokens[0].text, "ckeo")
        self.assertFalse(tokens[0].uncertain)
        self.assertEqual(tokens[1].text, "?h")
        self.assertTrue(tokens[1].illegible)
        self.assertFalse(tokens[1].uncertain)

    def test_bang_is_literal_glyph(self):
        tokens = tokenize_locus("ab!c.d")
        self.assertEqual([t.text for t in tokens], ["ab!c", "d"])
        self.assertFalse(tokens[0].uncertain)

    def test_high_ascii_preserved(self):
        tokens = tokenize_locus("daiin.\u00e9")
        self.assertEqual(tokens[1].text, "\u00e9")

    def test_infer_section(self):
        self.assertEqual(infer_section(["page 1", "herbal"]), "herbal")
        self.assertEqual(infer_section(["astronomical"]), "astronomical")
        self.assertEqual(infer_section(["phamaceutical"]), "pharmaceutical")
        self.assertEqual(infer_section(["unknown"]), "")

    def test_inline_hand_markers_override_page_hand(self):
        sample = """#=IVTFF Eva- 2.0 M 5
<f115r> <! $H=@>
<f115r.1,@P0> <%><@H=2>fachys.ykal
<f115r.2,+P0> <@H=3>daiin.shol
"""
        t = parse_ivtff(sample, source="sample")
        records = list(iter_token_records(t, "sample"))
        self.assertEqual(
            [(r.locus, r.token_index, r.normalized, r.hand) for r in records],
            [
                ("f115r.1", 0, "fachys", "2"),
                ("f115r.1", 1, "ykal", "2"),
                ("f115r.2", 0, "daiin", "3"),
                ("f115r.2", 1, "shol", "3"),
            ],
        )

    def test_inline_hand_markers_persist_within_page(self):
        sample = """#=IVTFF Eva- 2.0 M 5
<f115r> <! $H=@>
<f115r.1,@P0> <%><@H=2>alpha.beta
<f115r.2,+P0> gamma.delta
<f115r.3,+P0> epsilon<@H=3>zeta.eta
<f115r.4,+P0> theta
<f116r> <! $H=1>
<f116r.1,@P0> iota
"""
        t = parse_ivtff(sample, source="sample")
        records = list(iter_token_records(t, "sample"))
        self.assertEqual(
            [(r.normalized, r.hand) for r in records],
            [
                ("alpha", "2"),
                ("beta", "2"),
                ("gamma", "2"),
                ("delta", "2"),
                ("epsilon", "2"),
                ("zeta", "3"),
                ("eta", "3"),
                ("theta", "3"),
                ("iota", "1"),
            ],
        )

    def test_normalized_preserves_case(self):
        sample = "#=IVTFF v101 2.0 M 1\n<f1r> <! $H=1>\n<f1r.1,@P0> Daiin.CHOL\n"
        t = parse_ivtff(sample, source="sample")
        records = list(iter_token_records(t, "sample"))
        self.assertEqual([r.normalized for r in records], ["Daiin", "CHOL"])

    def test_currier_language_from_page_vars_and_roundtrip(self):
        sample = (
            "#=IVTFF Eva- 2.0 M 5\n"
            "<f1r> <! $L=A $H=1>\n"
            "<f1r.1,@P0> alpha\n"
            "<f1v> <! $L=B $H=2>\n"
            "<f1v.1,@P0> beta\n"
        )
        t = parse_ivtff(sample, source="sample")
        records = list(iter_token_records(t, "sample"))
        self.assertEqual([r.currier for r in records], ["A", "B"])
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "tokens.csv"
            write_token_csv(records, path)
            header = path.read_text(encoding="utf-8").splitlines()[0]
            self.assertIn("currier", header)
            back = read_token_csv(path)
            self.assertEqual([r.currier for r in back], ["A", "B"])

    def test_currier_hand_from_page_vars_and_roundtrip(self):
        sample = (
            "#=IVTFF Eva- 2.0 M 5\n"
            "<f1r> <! $L=A $H=1 $C=1>\n"
            "<f1r.1,@P0> alpha\n"
            "<f1v> <! $L=B $H=2 $C=X>\n"
            "<f1v.1,@P0> beta\n"
        )
        t = parse_ivtff(sample, source="sample")
        records = list(iter_token_records(t, "sample"))
        self.assertEqual([r.currier_hand for r in records], ["1", "X"])
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "tokens.csv"
            write_token_csv(records, path)
            header = path.read_text(encoding="utf-8").splitlines()[0]
            self.assertIn("currier_hand", header)
            back = read_token_csv(path)
            self.assertEqual([r.currier_hand for r in back], ["1", "X"])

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
