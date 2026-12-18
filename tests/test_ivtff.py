import tempfile
import unittest
from pathlib import Path

from scripts.ivtff import IvtffParseError, parse_ivtff, parse_ivtff_file

SAMPLE = """#=IVTFF Eva- 2.0 M 5
# ZL transliteration file
#
<f1r>      <! $Q=A $P=A $F=a $B=1 $I=T $L=A $H=1 $C=1 $X=V>
# page 1
# herbal
# Currier's Language A, hand 1
#
<f1r.1,@P0>       <%>fachys.ykal.ar
<f1r.2,+P0>       sory.ckhar
<f1r.3,=Pt>       dain<$>
<f1v>      <! $Q=A $P=B $F=a $B=1 $I=H $L=A $H=2 $C=1 $X=C>
# page 2
# astronomical
<f1v.1,@Lp>       ytoail
"""


class IvtffTests(unittest.TestCase):
    def test_header_and_pages(self):
        t = parse_ivtff(SAMPLE, source="sample")
        self.assertEqual(t.header["format"], "IVTFF")
        self.assertEqual(t.header["alphabet"], "Eva-")
        self.assertEqual(t.header["version"], "2.0")
        self.assertEqual(len(t.pages), 2)
        self.assertEqual(t.pages[0].page_id, "f1r")
        self.assertEqual(t.pages[0].vars["$H"], "1")
        self.assertEqual(t.pages[0].comments[0], "page 1")
        self.assertIn("herbal", t.pages[0].comments)

    def test_loci(self):
        t = parse_ivtff(SAMPLE)
        self.assertEqual(len(t.loci), 4)
        first = t.loci[0]
        self.assertEqual(first.locus_id, "f1r.1")
        self.assertEqual(first.page_id, "f1r")
        self.assertEqual(first.line_no, 1)
        self.assertEqual(first.marker, "@")
        self.assertEqual(first.locus_type, "P0")
        self.assertEqual(first.raw_text, "<%>fachys.ykal.ar")
        self.assertEqual(t.loci[3].locus_type, "Lp")

    def test_extended_locus_markers(self):
        text = (
            "#=IVTFF Eva- 2.0 M 5\n"
            "<f1r> <! $H=1>\n"
            "<f1r.1,@P0> a\n"
            "<f1r.2,+P0> b\n"
            "<f1r.3,=Pt> c\n"
            "<f1r.4,*P0> d\n"
            "<f67r2.2,&L0> e\n"
            "<f67r2.3,~L0> f\n"
            "<fRos.110,/L0> g\n"
            "<f89v2.26,!Lf> h\n"
        )
        t = parse_ivtff(text)
        self.assertEqual(
            [(l.locus_id, l.marker, l.locus_type) for l in t.loci],
            [
                ("f1r.1", "@", "P0"),
                ("f1r.2", "+", "P0"),
                ("f1r.3", "=", "Pt"),
                ("f1r.4", "*", "P0"),
                ("f67r2.2", "&", "L0"),
                ("f67r2.3", "~", "L0"),
                ("fRos.110", "/", "L0"),
                ("f89v2.26", "!", "Lf"),
            ],
        )

    def test_malformed_locus_raises_with_line_number(self):
        with self.assertRaises(IvtffParseError) as ctx:
            parse_ivtff("#=IVTFF Eva- 2.0 M 5\n<f1r.1> missing spec\n")
        self.assertIn("line 2", str(ctx.exception))

    def test_file_parser(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sample.ivtff"
            path.write_text(SAMPLE, encoding="utf-8")
            t = parse_ivtff_file(path)
            self.assertEqual(len(t.loci), 4)
