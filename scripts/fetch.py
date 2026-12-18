from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = "voynich-manifest/1.0"
USER_AGENT = "voynich-lab/0.1 (research data fetcher)"


class HashMismatchError(RuntimeError):
    """Raised when an upstream source changed after it was frozen."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch_to_temp(url: str, dest_dir: Path, timeout: int = 30) -> tuple[Path, str]:
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".download-", suffix=".part", dir=dest_dir)
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = ""
            if response.headers is not None:
                content_type = response.headers.get_content_type()
            with tmp.open("wb") as out:
                shutil.copyfileobj(response, out)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return tmp, content_type


def download(url: str, dest: Path, timeout: int = 30) -> dict[str, object]:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp, content_type = _fetch_to_temp(url, dest.parent, timeout=timeout)
    os.replace(tmp, dest)
    return {
        "url": url,
        "path": str(dest),
        "sha256": sha256_file(dest),
        "bytes": dest.stat().st_size,
        "content_type": content_type,
    }


def load_manifest(path: Path) -> dict[str, object]:
    path = Path(path)
    if not path.exists():
        return {"schema_version": SCHEMA_VERSION, "sources": []}
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def save_manifest(path: Path, manifest: dict[str, object]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def upsert_entry(
    manifest: dict[str, object], entry: dict[str, object]
) -> dict[str, object]:
    sources = list(manifest.get("sources", []))
    for index, existing in enumerate(sources):
        if existing.get("id") == entry.get("id"):
            sources[index] = entry
            break
    else:
        sources.append(entry)
    manifest["sources"] = sources
    return manifest


def load_sources(path: Path) -> list[dict[str, object]]:
    with Path(path).open(encoding="utf-8") as handle:
        data = json.load(handle)
    return list(data.get("sources", []))


def _metadata(source: dict[str, object]) -> dict[str, str]:
    return {
        field: str(source.get(field, ""))
        for field in ("license", "notes", "attribution")
    }


def fetch_sources(
    sources: list[dict[str, object]],
    raw_dir: Path,
    manifest_path: Path,
    allow_fail: bool = False,
    force: bool = False,
) -> dict[str, object]:
    manifest = load_manifest(manifest_path)
    raw_dir = Path(raw_dir)
    for source in sources:
        source_id = source["id"]
        dest = raw_dir / source["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        prior = next(
            (item for item in manifest.get("sources", []) if item.get("id") == source_id),
            None,
        )
        try:
            tmp, content_type = _fetch_to_temp(source["url"], dest.parent)
            fresh_sha = sha256_file(tmp)
            fresh_bytes = tmp.stat().st_size
            if (
                prior is not None
                and prior.get("sha256")
                and prior["sha256"] != fresh_sha
                and not force
            ):
                tmp.unlink(missing_ok=True)
                raise HashMismatchError(
                    f"{source_id}: upstream hash changed "
                    f"({prior['sha256']} -> {fresh_sha})"
                )
            os.replace(tmp, dest)
            entry = {
                "id": source_id,
                "kind": source.get("kind", ""),
                "url": source["url"],
                "path": str(dest),
                "sha256": fresh_sha,
                "bytes": fresh_bytes,
                "content_type": content_type,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "status": "ok",
                "error": "",
                **_metadata(source),
            }
        except Exception as exc:
            if not allow_fail:
                if isinstance(exc, urllib.error.URLError) and isinstance(
                    exc.reason, OSError
                ):
                    raise exc.reason from exc
                raise
            prior_sha = (
                prior.get("sha256") if isinstance(prior, dict) else ""
            ) or ""
            entry = {
                "id": source_id,
                "kind": source.get("kind", ""),
                "url": source.get("url", ""),
                "path": str(dest),
                # Never erase a frozen hash on a failed/skipped fetch: a later
                # run must still detect that upstream content changed.
                "sha256": prior_sha,
                "bytes": int(prior.get("bytes", 0)) if prior_sha else 0,
                "content_type": "",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "status": "error",
                "error": str(exc),
                **_metadata(source),
            }
        manifest = upsert_entry(manifest, entry)
    save_manifest(manifest_path, manifest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch and hash Voynich Lab sources.")
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--allow-fail", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    try:
        fetch_sources(
            load_sources(args.sources),
            args.raw_dir,
            args.manifest,
            allow_fail=args.allow_fail,
            force=args.force,
        )
    except Exception as exc:
        print(f"fetch failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
