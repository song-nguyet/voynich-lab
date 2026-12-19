import io
import json
import os
import stat
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from scripts.final_report import main, render_final_markdown, write_final_report

ROOT = Path(__file__).resolve().parent.parent
MAKEFILE = ROOT / "Makefile"
REPRODUCE = ROOT / "reproduce.sh"
REQUIREMENTS = ROOT / "requirements.txt"


def _minimal_fixture(root: Path) -> tuple[Path, Path, Path]:
    phase1 = root / "phase1"
    phase2 = root / "phase2"
    phase1.mkdir(parents=True)
    phase2.mkdir(parents=True)
    baseline = {
        "n_tokens": 39026,
        "n_types": 8332,
        "entropy_glyph": 3.8818,
        "entropy_glyph_conditional": 2.1305,
        "entropy_word": 10.4389,
        "index_of_coincidence": 0.0767,
        "zipf_slope": -0.9000,
    }
    (phase1 / "baseline.json").write_text(
        json.dumps(baseline), encoding="utf-8"
    )
    (phase1 / "reconciliation.md").write_text(
        "# Transcription reconciliation\n\nIT2a-n and RF1b-er compared to ZL3b-n.\n",
        encoding="utf-8",
    )
    (phase1 / "reconciliation_IT2a-n.json").write_text(
        json.dumps(
            {
                "n_loci": 5386,
                "stable_loci": 2488,
                "unstable_loci": 2898,
                "missing_loci": 171,
                "extra_loci": 1,
                "normalized_edit_distance": 0.1701,
                "exact_match_rate": 0.8299,
            }
        ),
        encoding="utf-8",
    )
    hypotheses = {}
    for index, hypothesis_id in enumerate(
        ("H01", "H02", "H03", "H04", "H05", "H06", "H07", "H08")
    ):
        if hypothesis_id in ("H04", "H08"):
            hypotheses[hypothesis_id] = {
                "tested": False,
                "status": "inconclusive",
                "reason": "deferred: requires data not in frozen corpus",
                "artifact": "data/processed/phase2/hypotheses.json",
            }
        else:
            hypotheses[hypothesis_id] = {
                "tested": True,
                "status": "supported" if index % 2 == 0 else "inconclusive",
                "reason": "pre-registered decision rule",
                "artifact": "data/processed/phase2/hypotheses.json",
                "primary": {
                    "observed": 1.5 + index,
                    "p_value": 0.01 + index * 0.001,
                    "q_value": 0.02 + index * 0.001,
                    "effect_size": 1.2 + index * 0.1,
                    "bootstrap_ci": {"lo": 0.5, "hi": 2.5},
                },
                "replications": {
                    "IT2a-n": {"observed": 1.4, "p_value": 0.04, "criterion_met": True}
                },
            }
    (phase2 / "hypotheses.json").write_text(
        json.dumps(
            {
                "schema_version": "voynich-phase2/1.0",
                "registration": {
                    "commit": "a" * 40,
                    "file": "HYPOTHESES.md",
                    "sha256": "b" * 64,
                },
                "input_hashes": {
                    "ZL3b-n.txt": "c" * 64,
                    "sample.conllu": "d" * 64,
                },
                "phase1_nulls_sha256": "e" * 64,
                "hypotheses": hypotheses,
                "bh": {
                    "method": "benjamini-hochberg",
                    "alpha": 0.05,
                    "ids": ["H01", "H02", "H03", "H05", "H06", "H07"],
                },
                "summary_counts": {
                    "supported": 3,
                    "rejected": 0,
                    "inconclusive": 5,
                    "unstable": 0,
                },
            }
        ),
        encoding="utf-8",
    )
    sources = []
    for index in range(12):
        source = {
            "id": f"source-{index}",
            "kind": "transcription",
            "path": f"data/raw/file-{index}.txt",
            "status": "ok",
            "error": "",
            "sha256": f"{index:064x}",
        }
        if index == 11:
            source.update(
                {
                    "id": "yale_manifest",
                    "status": "error",
                    "error": "HTTP Error 403: Forbidden",
                }
            )
        sources.append(source)
    manifest = root / "manifest.json"
    manifest.write_text(
        json.dumps({"schema_version": "voynich-manifest/1.0", "sources": sources}),
        encoding="utf-8",
    )
    return phase1, phase2, manifest


class FinalReportTests(unittest.TestCase):
    def test_final_report_sections_and_caveats(self):
        with tempfile.TemporaryDirectory() as td:
            phase1, phase2, manifest = _minimal_fixture(Path(td))
            markdown = render_final_markdown(phase1, phase2, manifest)
            headings = (
                "## 1. Objective and scope",
                "## 2. Data and provenance",
                "## 3. Methods",
                "## 4. Results",
                "## 5. Falsification gate (P4)",
                "## 6. Limitations and caveats",
                "## 7. Reproduction",
                "## 8. Ledger",
            )
            for heading in headings:
                self.assertIn(heading, markdown)
            for subheading in (
                "### 2.1 Source manifest",
                "### 2.2 Registration provenance",
                "### 2.3 Input hashes",
            ):
                self.assertIn(subheading, markdown)
            for token in (
                "H04",
                "H08",
                "deferred",
                "no candidate",
                "not a decipherment",
                "10,000",
                "1,000",
                "Neuralese",
                "LEDGER.md",
                "make reproduce",
                "reports/figures/hypotheses.svg",
                "39,026",
                "8,332",
                "11 ok",
                "HTTP Error 403",
                "IT2a-n",
                "Python 3.14",
                "NumPy 2.5.5",
                "external independent reproductions: 0",
            ):
                self.assertIn(token, markdown)
            lowered = markdown.lower()
            self.assertNotIn("we deciphered", lowered)
            self.assertNotIn("has been deciphered", lowered)
            self.assertNotIn("solved the voynich", lowered)

    def test_write_final_report_creates_dirs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            phase1, phase2, manifest = _minimal_fixture(root)
            out = root / "reports" / "nested" / "final.md"
            markdown = write_final_report(phase1, phase2, manifest, out)
            self.assertTrue(out.exists())
            self.assertEqual(out.read_text(encoding="utf-8"), markdown)
            self.assertIsInstance(markdown, str)

    def test_main_success_and_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            phase1, phase2, manifest = _minimal_fixture(root)
            out = root / "reports" / "final.md"
            code = main(
                [
                    "--phase1-dir",
                    str(phase1),
                    "--phase2-dir",
                    str(phase2),
                    "--manifest",
                    str(manifest),
                    "--out",
                    str(out),
                ]
            )
            self.assertEqual(code, 0)
            self.assertTrue(out.exists())
            self.assertIn(
                "## 8. Ledger", out.read_text(encoding="utf-8")
            )

            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = main(
                    [
                        "--phase1-dir",
                        str(phase1),
                        "--phase2-dir",
                        str(root / "missing-phase2"),
                        "--manifest",
                        str(manifest),
                        "--out",
                        str(root / "missing-final.md"),
                    ]
                )
            self.assertEqual(code, 1)
            self.assertIn("final report failed:", stderr.getvalue())

    def test_reproduce_package_files(self):
        makefile = MAKEFILE.read_text(encoding="utf-8")
        for fragment in (
            "phase2:",
            "report:",
            "reproduce:",
            "$(MAKE) fetch",
            "$(MAKE) phase1",
            "$(MAKE) phase2",
            "$(MAKE) report",
        ):
            self.assertIn(fragment, makefile)
        self.assertTrue(REPRODUCE.exists())
        mode = REPRODUCE.stat().st_mode
        self.assertTrue(mode & stat.S_IXUSR)
        self.assertTrue(os.access(REPRODUCE, os.X_OK))
        script = REPRODUCE.read_text(encoding="utf-8")
        self.assertTrue(script.startswith("#!/bin/sh"))
        self.assertIn("exec make reproduce", script)
        requirements = REQUIREMENTS.read_text(encoding="utf-8")
        self.assertIn("numpy==2.5.5", requirements)
        self.assertIn("# Python 3.14.10; stdlib + NumPy only", requirements)

    def test_makefile_targets_dry_run(self):
        result = subprocess.run(
            ["make", "-n", "phase2"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = result.stdout
        self.assertIn("scripts.phase2", output)
        self.assertEqual(output.count("--control "), 5)
        for language in ("lat", "ita", "deu", "heb", "arb"):
            self.assertIn(f"--control {language}=", output)
        self.assertIn("--hypotheses-file HYPOTHESES.md", output)


if __name__ == "__main__":
    unittest.main()
