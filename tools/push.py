#!/usr/bin/env python
"""Upload finished stories or whole issues to the ingestion API.

Examples:

    python tools/push.py --story "/magazines/wired-uk_2021-03/story_001"
    python tools/push.py --issue "/magazines/wired-uk_2021-03" --dry-run

The token comes from --token or EDL_INGEST_TOKEN, and may be omitted against a
local instance that runs without one; it is never put in a URL or a log line.
The client computes the same content hash as the server, so an unchanged story
is skipped instead of re-uploaded.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.hashing import content_hash, file_sha256  # noqa: E402

DEFAULT_URL = os.environ.get("EDL_URL", "http://127.0.0.1:8000")
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
CONTENT_TYPES = {
    ".avif": "image/avif",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


class PushError(Exception):
    """A story folder or the server response cannot be used."""


def _json(payload: bytes) -> dict:
    try:
        decoded = json.loads(payload or b"{}")
    except json.JSONDecodeError:
        return {"error": payload[:500].decode("utf-8", "replace")}
    return decoded if isinstance(decoded, dict) else {"error": "unexpected response"}


def load_story(directory: Path) -> tuple[dict, list[Path], str]:
    """Read story.json, resolve its spread files and compute the content hash."""
    metadata_path = directory / "story.json"
    if not metadata_path.is_file():
        raise PushError(f"{directory} has no story.json")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PushError(f"{metadata_path} is not valid JSON: {exc}") from exc
    if not isinstance(metadata, dict):
        raise PushError(f"{metadata_path} must contain a JSON object")

    for field in ("id", "magazine", "issue", "title"):
        if not str(metadata.get(field) or "").strip():
            raise PushError(f"{metadata_path} is missing {field}")

    spreads = metadata.get("spreads")
    if not isinstance(spreads, list) or not spreads:
        raise PushError(f"{metadata_path} has no spreads")

    files: list[Path] = []
    hashes: list[tuple[str, str]] = []
    for index, spread in enumerate(spreads):
        if not isinstance(spread, dict):
            raise PushError(f"spreads[{index}] must be an object")
        spread.setdefault("order", index + 1)
        name = str(spread.get("file") or "")
        path = (directory / name).resolve()
        if path.parent != directory.resolve():
            raise PushError(f"spread file {name!r} is outside {directory}")
        if not path.is_file():
            raise PushError(f"missing spread file {path}")
        files.append(path)
        hashes.append((str(spread.get("id") or ""), file_sha256(path)))

    return metadata, files, content_hash(metadata, hashes)


def encode_multipart(fields: dict[str, str], files: list[Path]) -> tuple[bytes, str]:
    boundary = f"----edl{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.append(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n'
                f"Content-Type: text/plain; charset=utf-8\r\n\r\n"
            ).encode("utf-8")
            + value.encode("utf-8")
            + b"\r\n"
        )
    for path in files:
        content_type = CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")
        chunks.append(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="files"; '
                f'filename="{path.name}"\r\nContent-Type: {content_type}\r\n\r\n'
            ).encode("utf-8")
            + path.read_bytes()
            + b"\r\n"
        )
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def call(
    url: str,
    *,
    token: str = "",
    method: str = "GET",
    body: bytes | None = None,
    content_type: str | None = None,
    timeout: float = 120,
    retries: int = 3,
) -> tuple[int, dict]:
    """Perform one API call, retrying transient failures with backoff."""
    attempt = 0
    while True:
        attempt += 1
        request = urllib.request.Request(url, data=body, method=method)
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        if content_type:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, _json(response.read())
        except urllib.error.HTTPError as exc:
            status = exc.code
            payload = _json(exc.read())
            if status in RETRYABLE_STATUSES and attempt <= retries:
                time.sleep(min(2**attempt, 10))
                continue
            return status, payload
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt <= retries:
                time.sleep(min(2**attempt, 10))
                continue
            raise PushError(f"{url} is unreachable: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Upload stories to the library.")
    parser.add_argument("--url", default=DEFAULT_URL, help="Application base URL")
    parser.add_argument(
        "--token",
        default=os.environ.get("EDL_INGEST_TOKEN", ""),
        help="Ingestion bearer token (default: EDL_INGEST_TOKEN)",
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--story", type=Path, help="One story folder containing story.json")
    target.add_argument("--issue", type=Path, help="A folder of story folders")
    parser.add_argument("--dry-run", action="store_true", help="Validate and hash only")
    parser.add_argument("--force", action="store_true", help="Upload even when unchanged")
    parser.add_argument("--retries", type=int, default=3, help="Retries for transient errors")
    parser.add_argument("--timeout", type=float, default=120, help="Per-request timeout")
    args = parser.parse_args(argv)

    base = args.url.rstrip("/")

    if args.story is not None:
        directories = [args.story]
    else:
        if not args.issue.is_dir():
            parser.error(f"{args.issue} is not a directory")
        directories = sorted(path.parent for path in args.issue.glob("*/story.json"))
        if not directories:
            parser.error(f"no story folders with story.json under {args.issue}")

    known: dict[str, str] = {}
    if not args.dry_run:
        status, payload = call(
            f"{base}/api/stories",
            token=args.token,
            timeout=args.timeout,
            retries=args.retries,
        )
        if status != 200:
            print(
                f"error: cannot list stories [{status}] {payload.get('error', payload)}",
                file=sys.stderr,
            )
            return 2
        known = {
            row["id"]: row.get("content_hash", "")
            for row in payload.get("stories", [])
            if not row.get("deleted")
        }

    counts = {"added": 0, "updated": 0, "unchanged": 0, "failed": 0}
    for directory in directories:
        try:
            metadata, files, digest = load_story(directory)
        except PushError as exc:
            counts["failed"] += 1
            print(f"failed    {directory}: {exc}", file=sys.stderr)
            continue

        story_id = metadata["id"]
        if not args.force and known.get(story_id) == digest:
            counts["unchanged"] += 1
            print(f"unchanged {story_id}")
            continue

        total = sum(path.stat().st_size for path in files)
        if args.dry_run:
            print(
                f"would upload {story_id}: {len(files)} spread(s), "
                f"{total} bytes, hash {digest[:12]}"
            )
            continue

        body, content_type = encode_multipart(
            {"metadata": json.dumps(metadata, ensure_ascii=False)}, files
        )
        status, payload = call(
            f"{base}/api/stories",
            token=args.token,
            method="POST",
            body=body,
            content_type=content_type,
            timeout=args.timeout,
            retries=args.retries,
        )
        if status in {200, 201}:
            outcome = str(payload.get("status", "ok"))
            counts[outcome] = counts.get(outcome, 0) + 1
            print(
                f"{outcome:<9} {story_id} revision {payload.get('revision')} "
                f"({payload.get('spreads')} spreads, {total} bytes)"
            )
        else:
            counts["failed"] += 1
            print(
                f"failed    {story_id} [{status}] {payload.get('error', payload)}",
                file=sys.stderr,
            )

    print(
        f"summary: {counts['added']} added, {counts['updated']} updated, "
        f"{counts['unchanged']} unchanged, {counts['failed']} failed"
    )
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
