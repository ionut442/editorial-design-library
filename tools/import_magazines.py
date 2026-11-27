#!/usr/bin/env python
"""Import processed magazine issues from the `magazines/` tree.

The processing pipeline writes this layout, which omits ids and a spread list:

    magazines/british-gq_2021-09/story_01_details-style/
        story.json
        spread_01.avif
        spread_02.avif

`story.json` carries magazine, issue, title, section, byline, pages,
spread_pages and keywords. Spreads are AVIF, the pipeline's final format since
November 2026; JPEG files in the same folder are still accepted. This tool
derives the canonical ingestion payload
(stable story and spread ids, ordered files, page numbers per spread) and uploads
it through the same API as `tools/push.py`.

    python tools/import_magazines.py --dry-run
    python tools/import_magazines.py --url http://127.0.0.1:8765

Ids are `<issue-folder>_story_<number>` (for example
`british-gq_2021-09_story_01`), so re-importing the same folder updates the same
story instead of duplicating it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.push import PushError, call, encode_multipart  # noqa: E402

MAX_KEYWORDS_TOTAL = 400
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".avif"}
STORY_FOLDER = re.compile(r"story[_-](\d+)")


def spread_images(directory: Path) -> list[Path]:
    """Spread images in file-name order; the order is the reading order."""
    return sorted(
        (
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        ),
        key=lambda path: path.name,
    )


def canonical(directory: Path) -> tuple[dict, list[Path]]:
    """Build the canonical metadata for one processed story folder."""
    metadata_path = directory / "story.json"
    if not metadata_path.is_file():
        raise PushError(f"{directory} has no story.json")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PushError(f"{metadata_path} is not valid JSON: {exc}") from exc

    match = STORY_FOLDER.match(directory.name)
    if not match:
        raise PushError(f"{directory.name} does not start with story_<number>")
    story_id = f"{directory.parent.name}_story_{match.group(1)}"

    images = spread_images(directory)
    if not images:
        raise PushError(f"{directory} has no spread images")

    spread_pages = metadata.get("spread_pages") or []
    if spread_pages and len(spread_pages) != len(images):
        raise PushError(
            f"{directory}: {len(images)} images but {len(spread_pages)} spread_pages"
        )

    spreads = []
    for index, path in enumerate(images, start=1):
        pages = spread_pages[index - 1] if index <= len(spread_pages) else []
        spreads.append(
            {
                "id": f"spread_{index:02d}",
                "order": index,
                "file": path.name,
                "pages": [int(page) for page in pages],
            }
        )

    keywords: dict[str, list[str]] = {}
    total = 0
    for category, terms in (metadata.get("keywords") or {}).items():
        if not isinstance(terms, list):
            continue
        kept = []
        for term in terms:
            text = str(term).strip()
            if not text or total >= MAX_KEYWORDS_TOTAL:
                continue
            kept.append(text)
            total += 1
        if kept:
            keywords[str(category)] = kept

    payload = {
        "schema_version": 1,
        "id": story_id,
        "magazine": metadata.get("magazine"),
        "issue": metadata.get("issue"),
        "title": metadata.get("title"),
        "summary": metadata.get("summary"),
        "byline": metadata.get("byline"),
        "section": metadata.get("section"),
        "spreads": spreads,
        "keywords": keywords,
    }
    return payload, images


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import processed magazine issues.")
    parser.add_argument("--source", type=Path, default=ROOT / "magazines")
    parser.add_argument(
        "--url",
        default=os.environ.get("EDL_URL", "http://127.0.0.1:8765"),
        help="Application base URL",
    )
    parser.add_argument(
        "--token", default=os.environ.get("EDL_INGEST_TOKEN", ""), help="Optional bearer token"
    )
    parser.add_argument("--issue", default="", help="Only import issue folders containing this")
    parser.add_argument("--limit", type=int, default=0, help="Stop after this many stories")
    parser.add_argument("--dry-run", action="store_true", help="Build payloads, upload nothing")
    parser.add_argument("--timeout", type=float, default=180)
    args = parser.parse_args(argv)

    if not args.source.is_dir():
        parser.error(f"{args.source} is not a directory")
    directories = sorted(path.parent for path in args.source.glob("*/*/story.json"))
    if args.issue:
        directories = [path for path in directories if args.issue in path.parent.name]
    if args.limit:
        directories = directories[: args.limit]
    if not directories:
        parser.error(f"no story folders with story.json under {args.source}")

    base = args.url.rstrip("/")
    counts = {"added": 0, "updated": 0, "unchanged": 0, "failed": 0, "spreads": 0}
    for index, directory in enumerate(directories, start=1):
        try:
            metadata, images = canonical(directory)
        except PushError as exc:
            counts["failed"] += 1
            print(f"failed    {directory}: {exc}", file=sys.stderr)
            continue

        label = f"[{index}/{len(directories)}] {metadata['id']}"
        if args.dry_run:
            print(
                f"{label}: {metadata['title']!r} — {len(images)} spread(s), "
                f"{sum(path.stat().st_size for path in images)} bytes"
            )
            counts["added"] += 1
            counts["spreads"] += len(images)
            continue

        body, content_type = encode_multipart(
            {"metadata": json.dumps(metadata, ensure_ascii=False)}, images
        )
        status, payload = call(
            f"{base}/api/stories",
            token=args.token,
            method="POST",
            body=body,
            content_type=content_type,
            timeout=args.timeout,
        )
        if status in {200, 201}:
            outcome = str(payload.get("status", "ok"))
            counts[outcome] = counts.get(outcome, 0) + 1
            counts["spreads"] += int(payload.get("spreads") or 0)
            print(
                f"{outcome:<9} {label} revision {payload.get('revision')} "
                f"({payload.get('spreads')} spreads)"
            )
        else:
            counts["failed"] += 1
            print(
                f"failed    {label} [{status}] {payload.get('error', payload)}",
                file=sys.stderr,
            )

    print(
        f"summary: {counts['added']} added, {counts['updated']} updated, "
        f"{counts['unchanged']} unchanged, {counts['failed']} failed, "
        f"{counts['spreads']} spreads"
    )
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
