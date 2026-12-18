import hashlib
import io
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from scripts.fetch import (
    HashMismatchError,
    download,
    fetch_sources,
    load_manifest,
    main,
    save_manifest,
    sha256_file,
    upsert_entry,
)


class FetchTests(unittest.TestCase):
    def test_sha256_file_known_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "hello.txt"
            p.write_bytes(b"hello\n")
            self.assertEqual(
                sha256_file(p),
                hashlib.sha256(b"hello\n").hexdigest(),
            )

    def test_download_file_uri(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "hello.txt"
            src.write_bytes(b"hello\n")
            dest = Path(td) / "copy.txt"
            entry = download(src.as_uri(), dest)
            self.assertEqual(entry["bytes"], 6)
            self.assertEqual(entry["sha256"], hashlib.sha256(b"hello\n").hexdigest())
            self.assertEqual(dest.read_bytes(), b"hello\n")

    def test_manifest_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "manifest.json"
            manifest = {"schema_version": "voynich-manifest/1.0", "sources": []}
            save_manifest(path, manifest)
            self.assertEqual(load_manifest(path), manifest)

    def test_upsert_entry_replaces_same_id(self):
        manifest = {"schema_version": "voynich-manifest/1.0", "sources": [{"id": "a", "sha256": "1"}]}
        manifest = upsert_entry(manifest, {"id": "a", "sha256": "2"})
        self.assertEqual(len(manifest["sources"]), 1)
        self.assertEqual(manifest["sources"][0]["sha256"], "2")

    def test_fetch_sources_preserves_bibliographic_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "hello.txt"
            src.write_bytes(b"hi\n")
            sources = [
                {
                    "id": "hello",
                    "kind": "test",
                    "url": src.as_uri(),
                    "path": "hello.txt",
                    "license": "CC0-1.0",
                    "notes": "sample source",
                    "attribution": "Example Author",
                }
            ]
            manifest = fetch_sources(sources, td / "raw", td / "manifest.json")
            entry = manifest["sources"][0]
            self.assertEqual(entry["license"], "CC0-1.0")
            self.assertEqual(entry["notes"], "sample source")
            self.assertEqual(entry["attribution"], "Example Author")

    def test_fetch_sources_defaults_metadata_to_empty_strings(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "hello.txt"
            src.write_bytes(b"hi\n")
            sources = [
                {"id": "hello", "kind": "test", "url": src.as_uri(), "path": "hello.txt"}
            ]
            manifest = fetch_sources(sources, td / "raw", td / "manifest.json")
            entry = manifest["sources"][0]
            self.assertEqual(entry["license"], "")
            self.assertEqual(entry["notes"], "")
            self.assertEqual(entry["attribution"], "")

    def test_fetch_sources_records_error_when_allow_fail(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            manifest_path = td / "manifest.json"
            sources = [{"id": "missing", "url": (td / "nope.txt").as_uri(), "path": "raw/nope.txt"}]
            manifest = fetch_sources(sources, td / "raw", manifest_path, allow_fail=True)
            self.assertEqual(manifest["sources"][0]["status"], "error")
            self.assertIn("error", manifest["sources"][0])

    def test_fetch_sources_raises_without_allow_fail(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            sources = [{"id": "missing", "url": (td / "nope.txt").as_uri(), "path": "raw/nope.txt"}]
            with self.assertRaises(FileNotFoundError):
                fetch_sources(sources, td / "raw", td / "manifest.json", allow_fail=False)

    def test_hash_mismatch_detected(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "hello.txt"
            src.write_bytes(b"one")
            dest = td / "raw" / "hello.txt"
            sources = [{"id": "hello", "url": src.as_uri(), "path": "raw/hello.txt"}]
            manifest = fetch_sources(sources, td / "raw", td / "manifest.json")
            src.write_bytes(b"two")
            with self.assertRaises(HashMismatchError):
                fetch_sources(sources, td / "raw", td / "manifest.json", allow_fail=False)

    def test_main_fetches_configured_sources(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "hello.txt"
            src.write_bytes(b"hi\n")
            sources_path = td / "sources.json"
            sources_path.write_text(
                json.dumps(
                    {
                        "schema_version": "voynich-sources/1.0",
                        "sources": [
                            {
                                "id": "hello",
                                "kind": "test",
                                "url": src.as_uri(),
                                "path": "hello.txt",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            rc = main(
                [
                    "--sources",
                    str(sources_path),
                    "--raw-dir",
                    str(td / "raw"),
                    "--manifest",
                    str(td / "manifest.json"),
                ]
            )
            self.assertEqual(rc, 0)
            manifest = load_manifest(td / "manifest.json")
            self.assertEqual(manifest["sources"][0]["status"], "ok")

    def test_download_sends_descriptive_user_agent(self):
        captured = {}

        class FakeResponse(io.BytesIO):
            headers = None

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()
                return False

        def fake_urlopen(request, timeout=30):
            captured["request"] = request
            captured["timeout"] = timeout
            return FakeResponse(b"abc")

        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "x.bin"
            with mock.patch(
                "scripts.fetch.urllib.request.urlopen", side_effect=fake_urlopen
            ):
                download("https://example.invalid/x.bin", dest, timeout=5)
            self.assertEqual(dest.read_bytes(), b"abc")
        request = captured["request"]
        self.assertIsInstance(request, urllib.request.Request)
        user_agent = request.get_header("User-agent") or ""
        self.assertTrue(user_agent.startswith("voynich-lab/"), user_agent)
        self.assertEqual(captured["timeout"], 5)

    def test_allow_fail_preserves_prior_hash_for_future_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src = td / "hello.txt"
            src.write_bytes(b"one")
            sources = [
                {"id": "hello", "url": src.as_uri(), "path": "hello.txt"}
            ]
            fetch_sources(sources, td / "raw", td / "manifest.json")
            src.write_bytes(b"two")
            failed = fetch_sources(
                sources, td / "raw", td / "manifest.json", allow_fail=True
            )
            self.assertEqual(failed["sources"][0]["status"], "error")
            with self.assertRaises(HashMismatchError):
                fetch_sources(
                    sources, td / "raw", td / "manifest.json", allow_fail=False
                )
