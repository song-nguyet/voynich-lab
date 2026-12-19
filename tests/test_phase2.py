import io
import json
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from scripts.fetch import sha256_file
from scripts.phase2 import PreregistrationError, main, registration_provenance, run_phase2

ROOT = Path(__file__).resolve().parent.parent
PHASE1_FIX = Path(__file__).parent / "fixtures" / "phase1"
PHASE2_FIX = Path(__file__).parent / "fixtures" / "phase2"
CONTROL_FIX = Path(__file__).parent / "fixtures" / "controls" / "sample.conllu"
HYPOTHESES_TEXT = "# Voynich Lab pre-registration fixture\n\nPre-registered text.\n"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _commit_hypotheses(repo: Path) -> tuple[Path, str]:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "tests@example.invalid")
    _git(repo, "config", "user.name", "Voynich Tests")
    hypotheses = repo / "HYPOTHESES.md"
    hypotheses.write_text(HYPOTHESES_TEXT, encoding="utf-8")
    _git(repo, "add", "HYPOTHESES.md")
    _git(repo, "commit", "-m", "pre-register")
    return hypotheses, _git(repo, "rev-parse", "HEAD")


def _run(
    out_dir: Path,
    *,
    hypotheses: Path,
    repo_root: Path,
    replications: list[Path] | None = None,
    n_perm: int = 49,
    n_boot: int = 10,
    ledger: Path | None = None,
    figure: Path | None = None,
) -> dict[str, object]:
    if replications is None:
        replications = [PHASE1_FIX / "IT2a-n.txt", PHASE1_FIX / "RF1b-er.txt"]
    return run_phase2(
        primary_path=PHASE1_FIX / "ZL3b-n.txt",
        replication_paths=replications,
        control_paths={"lat": CONTROL_FIX},
        phase1_dir=PHASE2_FIX,
        out_dir=out_dir,
        ledger_path=ledger or (out_dir.parent / "LEDGER.md"),
        figure_path=figure or (out_dir.parent / "reports" / "figures" / "hypotheses.svg"),
        hypotheses_path=hypotheses,
        repo_root=repo_root,
        n_perm=n_perm,
        n_boot=n_boot,
        seed=1,
        require_registration=False,
    )


class Phase2PipelineTests(unittest.TestCase):
    def test_registration_provenance_requires_clean_commit(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            hypotheses, commit = _commit_hypotheses(repo)
            provenance = registration_provenance(repo, hypotheses)
            self.assertEqual(provenance["commit"], commit)
            self.assertEqual(provenance["file"], "HYPOTHESES.md")
            self.assertEqual(provenance["sha256"], sha256_file(hypotheses))
            self.assertRegex(provenance["commit"], r"^[0-9a-f]{40}$")

            hypotheses.write_text(
                HYPOTHESES_TEXT + "\nmodified after registration\n",
                encoding="utf-8",
            )
            with self.assertRaises(PreregistrationError):
                registration_provenance(repo, hypotheses)

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _git(repo, "init")
            hypotheses = repo / "HYPOTHESES.md"
            hypotheses.write_text(HYPOTHESES_TEXT, encoding="utf-8")
            with self.assertRaises(PreregistrationError):
                registration_provenance(repo, hypotheses)

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            _git(repo, "init")
            outside = Path(td) / "HYPOTHESES.md"
            outside.write_text(HYPOTHESES_TEXT, encoding="utf-8")
            with self.assertRaises(PreregistrationError):
                registration_provenance(repo, outside)

    def test_run_phase2_writes_outputs_and_schema(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            hypotheses = root / "HYPOTHESES.md"
            hypotheses.write_text(HYPOTHESES_TEXT, encoding="utf-8")
            out = root / "out"
            ledger = root / "LEDGER.md"
            figure = root / "reports" / "figures" / "hypotheses.svg"
            result = _run(
                out,
                hypotheses=hypotheses,
                repo_root=root,
                ledger=ledger,
                figure=figure,
            )
            for path in (
                out / "split.json",
                out / "hypotheses.json",
                out / "hypotheses.md",
                ledger,
                figure,
            ):
                self.assertTrue(path.exists(), f"missing {path}")

            reloaded = json.loads(
                (out / "hypotheses.json").read_text(encoding="utf-8")
            )
            self.assertEqual(reloaded, result)
            self.assertEqual(reloaded["schema_version"], "voynich-phase2/1.0")
            self.assertEqual(
                set(reloaded["hypotheses"]),
                {"H01", "H02", "H03", "H04", "H05", "H06", "H07", "H08"},
            )
            self.assertIs(reloaded["hypotheses"]["H04"]["tested"], False)
            self.assertIs(reloaded["hypotheses"]["H08"]["tested"], False)
            self.assertEqual(
                reloaded["bh"]["ids"], ["H01", "H02", "H03", "H05", "H06", "H07"]
            )
            self.assertEqual(sum(reloaded["summary_counts"].values()), 8)
            self.assertTrue(
                all(
                    entry["tested"] is True and entry.get("artifact")
                    for key, entry in reloaded["hypotheses"].items()
                    if key not in {"H04", "H08"}
                )
            )

            ledger_text = ledger.read_text(encoding="utf-8")
            self.assertIn(
                "separate from the Neuralese CLAIMS.md ledger", ledger_text
            )
            self.assertIn("H04", ledger_text)
            self.assertIn("H08", ledger_text)
            self.assertIn("deferred (tested: false)", ledger_text)
            self.assertTrue(
                figure.read_text(encoding="utf-8").startswith("<svg")
            )
            split = json.loads((out / "split.json").read_text(encoding="utf-8"))
            self.assertEqual(split["schema_version"], "voynich-split/1.0")
            self.assertEqual(split["pages"]["f1v"]["split"], "heldout")

    def test_run_phase2_strict_json_and_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            hypotheses = root / "HYPOTHESES.md"
            hypotheses.write_text(HYPOTHESES_TEXT, encoding="utf-8")
            first = _run(root / "out1", hypotheses=hypotheses, repo_root=root)
            second = _run(root / "out2", hypotheses=hypotheses, repo_root=root)
            bytes_one = (root / "out1" / "hypotheses.json").read_bytes()
            bytes_two = (root / "out2" / "hypotheses.json").read_bytes()
            self.assertEqual(bytes_one, bytes_two)
            text = bytes_one.decode("utf-8")
            self.assertNotIn("NaN", text)
            self.assertNotIn("Infinity", text)
            self.assertEqual(first, second)
            strict = json.loads(
                text,
                parse_constant=lambda value: (_ for _ in ()).throw(
                    ValueError(f"non-standard constant {value}")
                ),
            )
            self.assertEqual(sum(strict["summary_counts"].values()), 8)
            self.assertEqual(
                set(strict["summary_counts"]),
                {"supported", "rejected", "inconclusive", "unstable"},
            )

    def test_run_phase2_missing_nulls_raises(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            hypotheses = root / "HYPOTHESES.md"
            hypotheses.write_text(HYPOTHESES_TEXT, encoding="utf-8")
            empty_phase1 = root / "phase1-empty"
            empty_phase1.mkdir()
            with self.assertRaises(ValueError):
                _run_with_phase1(
                    root, hypotheses, empty_phase1, root / "out1"
                )

            bad_phase1 = root / "phase1-bad"
            bad_phase1.mkdir()
            (bad_phase1 / "nulls.json").write_text(
                json.dumps({"models": {"grille_generate": {"summary": {}}}}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                _run_with_phase1(
                    root, hypotheses, bad_phase1, root / "out2"
                )

    def test_cli_success_and_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with redirect_stderr(io.StringIO()) as err:
                code = main(
                    [
                        "--primary",
                        str(PHASE1_FIX / "ZL3b-n.txt"),
                        "--replication",
                        str(PHASE1_FIX / "IT2a-n.txt"),
                        "--control",
                        "lat_without_equals",
                        "--out",
                        str(root / "bad-out"),
                    ]
                )
            self.assertEqual(code, 1)
            self.assertIn("phase2 failed:", err.getvalue())

            repo = root / "repo"
            hypotheses, commit = _commit_hypotheses(repo)
            out = root / "cli-out"
            ledger = root / "CLI_LEDGER.md"
            figure = root / "cli-figure.svg"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(
                    [
                        "--primary",
                        str(PHASE1_FIX / "ZL3b-n.txt"),
                        "--replication",
                        str(PHASE1_FIX / "IT2a-n.txt"),
                        "--replication",
                        str(PHASE1_FIX / "RF1b-er.txt"),
                        "--control",
                        f"lat={CONTROL_FIX}",
                        "--phase1-dir",
                        str(PHASE2_FIX),
                        "--out",
                        str(out),
                        "--ledger",
                        str(ledger),
                        "--figure",
                        str(figure),
                        "--hypotheses-file",
                        str(hypotheses),
                        "--repo-root",
                        str(repo),
                        "--n-perm",
                        "49",
                        "--n-boot",
                        "10",
                    ]
                )
            self.assertEqual(code, 0, stdout.getvalue())
            result = json.loads((out / "hypotheses.json").read_text(encoding="utf-8"))
            self.assertEqual(result["registration"]["commit"], commit)
            self.assertTrue((out / "split.json").exists())
            self.assertTrue(ledger.exists())
            self.assertTrue(figure.exists())

            hypotheses.write_text(HYPOTHESES_TEXT + "dirty\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()) as err:
                code = main(
                    [
                        "--primary",
                        str(PHASE1_FIX / "ZL3b-n.txt"),
                        "--replication",
                        str(PHASE1_FIX / "IT2a-n.txt"),
                        "--control",
                        f"lat={CONTROL_FIX}",
                        "--phase1-dir",
                        str(PHASE2_FIX),
                        "--out",
                        str(root / "dirty-out"),
                        "--ledger",
                        str(root / "dirty-ledger.md"),
                        "--figure",
                        str(root / "dirty-figure.svg"),
                        "--hypotheses-file",
                        str(hypotheses),
                        "--repo-root",
                        str(repo),
                        "--n-perm",
                        "49",
                        "--n-boot",
                        "10",
                    ]
                )
            self.assertEqual(code, 1)
            self.assertIn("phase2 failed:", err.getvalue())

    def test_input_hashes_and_registration_fields(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            hypotheses = root / "HYPOTHESES.md"
            hypotheses.write_text(HYPOTHESES_TEXT, encoding="utf-8")
            result = _run(root / "out", hypotheses=hypotheses, repo_root=root)
            registration = result["registration"]
            self.assertEqual(registration["commit"], "unverified")
            self.assertEqual(registration["sha256"], sha256_file(hypotheses))
            self.assertEqual(registration["file"], "HYPOTHESES.md")
            hashes = result["input_hashes"]
            for name, path in (
                ("ZL3b-n.txt", PHASE1_FIX / "ZL3b-n.txt"),
                ("IT2a-n.txt", PHASE1_FIX / "IT2a-n.txt"),
                ("RF1b-er.txt", PHASE1_FIX / "RF1b-er.txt"),
                ("sample.conllu", CONTROL_FIX),
            ):
                self.assertIn(name, hashes)
                self.assertRegex(hashes[name], HEX64)
                self.assertEqual(hashes[name], sha256_file(path))
            self.assertEqual(list(hashes), sorted(hashes))
            self.assertEqual(
                result["phase1_nulls_sha256"], sha256_file(PHASE2_FIX / "nulls.json")
            )
            self.assertRegex(result["phase1_nulls_sha256"], HEX64)

    def test_replication_unmapped_pages_counted(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            hypotheses = root / "HYPOTHESES.md"
            hypotheses.write_text(HYPOTHESES_TEXT, encoding="utf-8")
            result = _run(
                root / "out",
                hypotheses=hypotheses,
                repo_root=root,
                replications=[
                    PHASE2_FIX / "IT2a-n-partial.txt",
                    PHASE1_FIX / "RF1b-er.txt",
                ],
            )
            partial = result["split"]["replications"]["IT2a-n-partial"]
            self.assertEqual(partial["unmapped_tokens"], 3)
            self.assertEqual(partial["heldout_tokens"], 2)
            self.assertEqual(partial["dev_tokens"], 0)
            self.assertEqual(
                result["split"]["replications"]["RF1b-er"]["unmapped_tokens"], 0
            )
            for hypothesis_id in ("H01", "H02", "H03", "H05", "H06", "H07"):
                row = result["hypotheses"][hypothesis_id]
                self.assertEqual(
                    row["replications"]["IT2a-n-partial"]["unmapped_tokens"], 3
                )


def _run_with_phase1(
    root: Path, hypotheses: Path, phase1_dir: Path, out_dir: Path
) -> dict[str, object]:
    return run_phase2(
        primary_path=PHASE1_FIX / "ZL3b-n.txt",
        replication_paths=[
            PHASE1_FIX / "IT2a-n.txt",
            PHASE1_FIX / "RF1b-er.txt",
        ],
        control_paths={"lat": CONTROL_FIX},
        phase1_dir=phase1_dir,
        out_dir=out_dir,
        ledger_path=root / "LEDGER.md",
        figure_path=root / "figure.svg",
        hypotheses_path=hypotheses,
        repo_root=root,
        n_perm=49,
        n_boot=10,
        seed=1,
        require_registration=False,
    )


if __name__ == "__main__":
    unittest.main()
