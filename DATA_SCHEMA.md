# Data schema and storage contract

**Status:** implemented in the local build (M1); not yet exercised against a
hosted volume. The DDL lives in `migrations/001_library.sql`.

## 1. Canonical input

One story is one folder with `story.json` and its final AVIF or JPEG spreads:

```text
wired-uk_2021-03/
  story_001/
    story.json
    spread_01.avif
    spread_02.avif
```

```json
{
  "schema_version": 1,
  "id": "wired-uk_2021-03_story_001",
  "magazine": "WIRED UK",
  "issue": "2021-03",
  "title": "Example story",
  "summary": "Optional short description.",
  "byline": "Optional byline.",
  "section": "Optional section.",
  "spreads": [
    {"id": "spread_01", "file": "spread_01.avif", "order": 1, "pages": [12, 13]},
    {"id": "spread_02", "file": "spread_02.avif", "order": 2, "pages": [14, 15]}
  ],
  "keywords": {
    "format": ["feature"],
    "subject": ["technology"],
    "imagery": ["portrait", "photography"],
    "colour": ["black and white"],
    "typography": ["oversized", "serif"],
    "layout": ["asymmetric"],
    "composition": ["negative space"],
    "elements": ["pull quotes"],
    "mood": ["dramatic"]
  }
}
```

| Field | Required | Rules |
|---|---|---|
| `schema_version` | no | Must be `1` when present |
| `id` | yes | `[a-z0-9]` plus `.`, `_`, `-`; 1-100 chars; immutable identity |
| `magazine` | yes | Display name, max 300 chars; slug is derived |
| `issue` | yes | Display label, max 300 chars; key is derived per magazine |
| `title` | yes | Max 300 chars |
| `summary` | no | Max 4000 chars |
| `byline`, `section` | no | Max 300 chars each |
| `spreads` | yes | 1-200 entries; ids unique; `order` unique and contiguous from 1 |
| `spreads[].file` | yes | Plain file name only; no directories or traversal |
| `spreads[].pages` | no | Up to 20 integers 0-9999, source page numbers |
| `keywords` | no | Object of category → list of terms; ≤50 categories, ≤100 terms each, ≤400 total |

Unknown fields are ignored. Keyword categories are slugged and terms are stored
both normalised (`black and white`) and original (`Black and White`); the
category list is open, so new values need no code change.

Both AVIF and JPEG images are accepted; the extension is chosen from the detected
format when the bytes are stored, not from the uploaded file name.

### 1.1 Processed pipeline layout

The processing pipeline currently produces a leaner folder that this project
imports with `tools/import_magazines.py`:

```text
magazines/
  british-gq_2021-09/
    story_01_details-style/
      story.json        # magazine, issue, title, section, byline, pages,
                        # spread_pages, confidence, summary, keywords
      spread_01.jpg
      spread_02.jpg
```

It has no `id`, no file list and no `schema_version`. The importer derives
`<issue-folder>_story_<number>` as the permanent id, orders images by file name,
and turns each `spread_pages` pair into the spread's `pages`. A mismatch between
the image count and `spread_pages` is rejected rather than guessed. The six real
issues under `magazines/` import cleanly with this mapping.

## 2. Identity and update rules

- `stories.id` is the permanent identity. Titles, metadata and images can change
  without changing it.
- `spreads.spread_id` is permanent within a story. `position` is reading order
  and may change; it is never used as a reference.
- A re-upload whose content hash matches the active revision is a no-op: no new
  rows, no new revision, HTTP `200` with `status: "unchanged"`.
- A changed upload updates the same id and increments `revision`. Spread rows for
  unchanged spread ids keep their `spread_id`, so saved collection references
  survive reordering and image replacement.
- Spreads removed from a story are tombstoned (`deleted_at`), not deleted, so a
  saved reference becomes visibly missing instead of silently pointing at a
  different image.
- Re-uploading a tombstoned story restores it under the same id.

## 3. Content hash

`app/services/hashing.py` hashes:

1. canonical metadata — trimmed strings, spreads sorted by `order` (id, order,
   pages only), keyword categories sorted and terms normalised/deduplicated, and
2. the SHA-256 of each spread image, sorted by spread id.

Timestamps, revisions and storage paths are excluded. `tools/push.py` imports
the same function, so client and server cannot disagree about "unchanged".

## 4. Tables

| Table | Purpose and constraints |
|---|---|
| `schema_migrations` | Applied migration versions |
| `magazines` | `name`, unique `slug` |
| `issues` | `magazine_id`, `label`, `issue_key`; unique per magazine |
| `stories` | `id` PK, `issue_id`, title/summary/byline/section, `content_hash`, `revision`, timestamps, `deleted_at` |
| `spreads` | PK (`story_id`, `spread_id`), `position`, `storage_key`, `sha256`, measured `width`/`height`, `size_bytes`, `pages`, `deleted_at`; unique active `(story_id, position)` |
| `story_keywords` | PK (`story_id`, `category`, `term`) plus `original` |
| `collections` | `parent_id` (nullable), `name`, `name_key`, `sort_order`; unique case-insensitive name per parent |
| `collection_items` | `collection_id`, `story_id`, nullable `spread_id`, `sort_order`; one row per whole story or per spread per collection |

`collections` and `collection_items` are created now so collection work (M5) needs
no destructive migration; no collection routes exist yet.

## 5. Storage layout and publication order

```text
DATA_DIR/
  library.sqlite3            (+ -wal, -shm)
  media/
    staging/                 temporary upload files
    assets/ab/abcd….avif     content-addressed, immutable
```

- Storage keys are derived from the image bytes, so identical images are stored
  once and a client-supplied filename never reaches the filesystem.
- Upload flow: stream to `staging` (size-capped, hashed) → AVIF/JPEG signature
  check → decode header for real dimensions and pixel limit → move into `assets`
  → commit the database transaction.
- Files are published before the database commit. A crash between the two leaves
  unreferenced image files (harmless, reused by a retry), never a row whose image
  is missing. A failed upload leaves the previous revision fully available.
- The image route resolves `storage_key` inside `media/`, refuses anything that
  escapes it, and requires a session before serving bytes.

## 6. Deletion

`DELETE /api/stories/{id}` tombstones the story and its active spreads, increments
the revision and leaves keywords, image files and saved collection references in
place. Nothing in the app deletes image files or user collections. Reclaiming
unreferenced assets is a maintenance task for M6, not automatic.

## 7. Migrations

- `db.initialise()` runs every unapplied `migrations/*.sql` in filename order and
  records it in `schema_migrations`.
- A database whose newest version is above the application's `SCHEMA_VERSION`
  refuses to start instead of running against a newer schema.
- The M0 scaffold tables (`persistence_probe`, `diagnostic_assets`, `schema_meta`)
  held throwaway test data; a database containing them is upgraded by dropping
  them and applying migration 001.

## 8. Limits (defaults, configurable)

| Limit | Variable | Default |
|---|---|---|
| Single image | `MAX_UPLOAD_BYTES` | 8 MiB |
| Images per story | `MAX_STORY_BYTES` | 64 MiB |
| Spreads per story | `MAX_SPREADS` | 200 |
| Image pixels | `MAX_IMAGE_PIXELS` | 40,000,000 |
| Request body (early refusal) | derived | `MAX_STORY_BYTES` + 1 MiB |

## 9. Known gaps

- No thumbnails; gallery cards load the full first spread. Thumbnails would be
  produced externally if performance measurements justify them.
- Writes are serialised by SQLite (`BEGIN IMMEDIATE`, 5 s busy timeout). Concurrent
  uploads of the same story are therefore sequential; the last one wins and is
  visible in its revision. There is no `If-Match` conflict response yet.
- Image validation checks the AVIF container or JPEG marker, decodes the header
  for dimensions, and relies on Pillow's AVIF support; it does not verify the
  preparation quality or that the spread is really 1200 px wide.
- Dimension and byte measurements are recorded per spread, but search and
  similarity indexes are not built yet (M4).
