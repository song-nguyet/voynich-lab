import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from scripts.pipeline import main, run_phase1

FIX = Path(__file__).parent / "fixtures" / "phase1"

NULL_MODELS = {
    "shuffle_words",
    "shuffle_glyphs_within_words",
    "unigram_random",
    "bigram_markov",
    "self_citation",
    "grille_generate",
}


class PipelineTests(unittest.TestCase):
    def test_phase1_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            report = run_phase1(
                FIX / "ZL3b-n.txt",
                [FIX / "IT2a-n.txt", FIX / "RF1b-er.txt"],
                out,
            )
            self.assertIn("baseline", report)
            self.assertTrue((out / "tokens.csv").exists())
            self.assertTrue((out / "baseline.json").exists())
            self.assertTrue((out / "baseline.md").exists())
            self.assertTrue((out / "zipf.svg").exists())
            self.assertTrue((out / "reconciliation_IT2a-n.json").exists())
            self.assertTrue((out / "reconciliation_RF1b-er.json").exists())
            self.assertTrue((out / "reconciliation.md").exists())
            self.assertTrue((out / "unstable_loci.csv").exists())
            self.assertTrue((out / "nulls.json").exists())
            summary = (out / "reconciliation.md").read_text(encoding="utf-8")
            self.assertIn("IT2a-n", summary)
            self.assertIn("RF1b-er", summary)
            unstable = (out / "unstable_loci.csv").read_text(encoding="utf-8")
            self.assertIn("replication,page,locus", unstable)
            nulls = json.loads((out / "nulls.json").read_text(encoding="utf-8"))
            self.assertEqual(nulls["seed"], 1)
            self.assertEqual(set(nulls["models"]), NULL_MODELS)

    def test_main_success(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            code = main(
                [
                    "--primary",
                    str(FIX / "ZL3b-n.txt"),
                    "--replication",
                    str(FIX / "IT2a-n.txt"),
                    "--out",
                    str(out),
                ]
            )
            self.assertEqual(code, 0)
            self.assertTrue((out / "baseline.json").exists())

    def test_main_error_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            with redirect_stderr(io.StringIO()):
                code = main(
                    [
                        "--primary",
                        str(FIX / "missing.txt"),
                        "--out",
                        str(out),
                    ]
                )
            self.assertEqual(code, 1)
