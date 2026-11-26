# API

Two independent credentials:

- **Website session** — single-user password login, cookie session, CSRF token on
  every mutation. Used by the pages and the private image route.
- **Ingestion bearer token** — `Authorization: Bearer <INGEST_TOKEN>`. Used only by
  `/api/stories`. It is never accepted from a query string and cannot open a page.

No library content is public: `/health` is the only unauthenticated JSON route.

## GET /health

```json
{"status": "ok", "version": "0.2.0"}
```

`503` with `{"status": "unavailable"}` when the database cannot be opened.

## GET /api/stories

Lists every known story, including tombstoned ones, so a client can upload
incrementally.

```bash
curl -H "Authorization: Bearer $INGEST_TOKEN" http://127.0.0.1:8000/api/stories
```

```json
{
  "stories": [
    {
      "id": "wired-uk_2021-03_story_001",
      "revision": 2,
      "content_hash": "6f1c…",
      "updated_at": "2026-11-26T10:04:11Z",
      "deleted": false
    }
  ]
}
```

## POST /api/stories

`multipart/form-data` with:

| Part | Contents |
|---|---|
| `metadata` | The story JSON as a text field (see `DATA_SCHEMA.md`) |
| `files` | One part per declared spread, filename matching `spreads[].file` |

```bash
curl -X POST http://127.0.0.1:8000/api/stories \
  -H "Authorization: Bearer $INGEST_TOKEN" \
  -F 'metadata=<story.json' \
  -F 'files=@spread_01.avif;type=image/avif' \
  -F 'files=@spread_02.avif;type=image/avif'
```

Responses:

| Status | Body | Meaning |
|---|---|---|
| `201` | `{"status": "added", …}` | New story |
| `200` | `{"status": "updated", …}` | Same id, new content, revision incremented |
| `200` | `{"status": "unchanged", …}` | Identical content; nothing written |
| `401` | `{"error": …}` | Missing or wrong bearer token |
| `413` | `{"error": …, "field": …}` | Image, story or request too large |
| `422` | `{"error": …, "field": …}` | Invalid metadata, files or image |

```json
{
  "status": "added",
  "id": "wired-uk_2021-03_story_001",
  "revision": 1,
  "content_hash": "6f1c…",
  "spreads": 2
}
```

Validation happens before anything is published: schema, safe identifiers, unique
and contiguous spread order, declared file set (no missing, no extra files),
file-name safety, AVIF container and decodable dimensions, per-image and per-story
size limits. A rejected upload writes no story row; a rejected update leaves the
previous revision in place.

## DELETE /api/stories/{id}

Tombstones the story and its active spreads. Saved collection references and
image files are retained.

```bash
curl -X DELETE -H "Authorization: Bearer $INGEST_TOKEN" \
  http://127.0.0.1:8000/api/stories/wired-uk_2021-03_story_001
```

```json
{"status": "deleted", "id": "wired-uk_2021-03_story_001", "spreads": 2}
```

Idempotent: a second call returns `{"status": "already_deleted", …}`. An unknown
id returns `404`.

## Push client

`tools/push.py` uploads one story or a whole issue, skips unchanged stories,
retries transient failures and prints a per-story result plus a summary.

```bash
export EDL_INGEST_TOKEN="…"          # or pass --token
python tools/push.py --story "/magazines/wired-uk_2021-03/story_001"
python tools/push.py --issue "/magazines/wired-uk_2021-03" --dry-run
python tools/push.py --issue "/magazines/wired-uk_2021-03" --url http://127.0.0.1:8000
```

| Flag | Purpose |
|---|---|
| `--story DIR` | Upload one folder containing `story.json` |
| `--issue DIR` | Upload every immediate subfolder containing `story.json` |
| `--dry-run` | Validate and hash locally; no requests, no upload |
| `--force` | Upload even when the server already has the same hash |
| `--url` | Base URL (default `http://127.0.0.1:8000`, or `EDL_URL`) |
| `--retries`, `--timeout` | Transient-failure retries and per-request timeout |

Exit code `1` when any story failed, `2` when the server cannot be reached or the
token is missing.

## Browser routes

| Route | Auth | Purpose |
|---|---|---|
| `GET /` | Session | Provisional gallery: first spread and spread count per story |
| `GET /item/{story_id}` | Session | Story details: metadata, keywords, all spreads |
| `GET /files/{story_id}/{spread_id}` | Session | Private image delivery (`private, no-store`) |
| `GET /login`, `POST /login`, `POST /logout` | CSRF on POST | Single-user sign-in |
| `GET /health` | None | Health check |

Every authenticated HTML and image response sets `Cache-Control: private, no-store`;
images also send `X-Content-Type-Options: nosniff` and an `ETag` of the content
hash.

Search, filters, similar layouts and collection routes are not implemented yet
(M4/M5) and are deliberately absent rather than stubbed.
