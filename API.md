# API

Two independent credentials, both optional in the local phase:

- **Website session** — when `AUTH_ENABLED=1`, a single-user password login, cookie
  session and CSRF token on every mutation, used by the pages and image route.
  With sign-in disabled (the default), pages, images and the browser API are open
  and the CSRF token is issued to an anonymous session, so mutations still need it.
- **Ingestion bearer token** — `Authorization: Bearer <INGEST_TOKEN>`. Used only by
  `/api/stories`; never accepted from a query string and cannot open a page. If no
  token is configured, ingestion is accepted from loopback addresses only.

With `AUTH_ENABLED=1`, no library content is public: `/health` is the only
unauthenticated JSON route. With auth off, the instance must stay on this machine
or a private network.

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
file-name safety, an AVIF or JPEG signature and decodable dimensions, per-image
and per-story size limits. A rejected upload writes no story row; a rejected update
leaves the previous revision in place.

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

Exit code `1` when any story failed, `2` when the server cannot be reached.

For the processed `magazines/` tree, whose `story.json` has no ids or file list,
use `tools/import_magazines.py`. It derives `<issue-folder>_story_<n>` ids, maps
`spread_pages` onto the ordered images and uploads through the same endpoint.

```bash
python tools/import_magazines.py --dry-run
python tools/import_magazines.py --issue wired-uk_2021-05
```

## Browser routes

`Auth` below means a session is required only when `AUTH_ENABLED=1`; otherwise
the route is open and `/login` redirects to the gallery.

| Route | Auth | Purpose |
|---|---|---|
| `GET /` | Session if enabled | Explore: gallery, search, filters, shuffle, card size |
| `GET /item/{story_id}` | Session if enabled | Story details, viewer, downloads, Similar layouts |
| `GET /collections` | Session if enabled | My Library |
| `GET /collections/{id}` | Session if enabled | Collection contents and subcollections |
| `GET /files/{story_id}/{spread_id}` | Session if enabled | Image delivery (`private, no-store`) |
| `GET /login`, `POST /login`, `POST /logout` | CSRF on POST | Sign-in; disabled mode redirects to `/` |
| `GET /health` | None | Health check |

Every authenticated HTML and image response sets `Cache-Control: private, no-store`;
images also send `X-Content-Type-Options: nosniff` and an `ETag` of the content
hash.

## Browser JSON API

A session is required when sign-in is enabled (otherwise the routes are open).
Mutations (`POST`, `PATCH`, `DELETE`) always require the session CSRF token in
`X-CSRF-Token`, which pages expose in a `<meta name="csrf-token">` tag. The
ingestion bearer token is not accepted here.

| Method and route | Purpose |
|---|---|
| `GET /api/items?q=&seed=&magazine=&issue=&limit=&offset=` | Ranked library page: cards, total, `has_more` |
| `GET /api/items/{id}/similar?seed=&limit=&offset=` | Similar layouts, current story excluded |
| `GET /api/magazines` | Magazines and issues that contain active stories |
| `GET /api/saved?story_id=&spread_id=` | Collections containing that story or spread, with item ids |
| `GET /api/collections` | Flat collection list with paths, counts and covers |
| `POST /api/collections` | Create `{name, parent_id?}` (409 for a duplicate sibling name) |
| `PATCH /api/collections/{id}` | Rename `{name}` |
| `DELETE /api/collections/{id}?confirm=subtree` | Delete a subtree; without `confirm` returns 409 with counts |
| `GET /api/collections/{id}` | Collection, breadcrumb, children and saved items |
| `POST /api/collections/{id}/items` | Save `{story_id, spread_id?}`; idempotent |
| `DELETE /api/collections/{id}/items/{item_id}` | Remove one saved reference |
| `POST /api/collections/{id}/items/reorder` | Persist `{item_ids}` in display order |
| `POST /api/collections/{id}/items/transfer` | `{target_id, item_ids, mode: move|copy}` |
| `GET /api/collections/{id}/export` | ZIP of the collection's images plus manifest |
| `GET /api/items/{id}/download` | ZIP of every active spread plus manifest |

Ranking rules and weights live in `app/services/search.py` and are described in
`DEVELOPMENT_PLAN.md` section 4.1. Similarity is a weighted Jaccard score over
design, format and subject keyword sets; a story with no shared design keyword is
never presented as similar.

## Backup and restore

Operator tools, not HTTP routes: `tools/backup.py` copies the database with the
SQLite online backup API and every referenced image, verifying SHA-256 checksums,
and `tools/restore.py` restores into an empty directory after verifying the
manifest, schema version and row counts. A remotely callable destructive restore
is deliberately not exposed.
