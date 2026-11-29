# Editorial Design Library

A private library of finished magazine stories for visual editorial inspiration.
Stories arrive as final AVIF or JPEG spreads plus metadata through an ingestion
API and are browsed in the web UI.

**Current state:** the application is complete, runs locally, and is hosted:
<https://editorial-design-library-tpru6hzm-daniel-mcleland.cloady.io> serves the
whole library — 915 stories, 2,797 spreads, 549 MB of AVIF on a persistent 2 GB
volume — behind password sign-in. Locally it runs against the processed issues in
`magazines/`. The build covers: library schema, content-addressed image storage,
ingestion API and push/importer clients, ranked keyword search with synonyms and
filters, Explore with infinite scroll and a card-size slider, story details with a
full-screen viewer, Similar layouts, nested collections with move/copy/reorder and
ZIP export, and verified backup/restore tools. Sign-in is off by default for local
work and on for the host; `AUTH_ENABLED=1` enables it.

Planning documents:

| File | Contents |
|---|---|
| `DEVELOPMENT_PLAN.md` | Approved plan, milestones and gates (authoritative) |
| `PRODUCT_SPEC.md` | Approved scope and exclusions |
| `PROGRESS.md` | Milestone status with real test evidence |
| `DATA_SCHEMA.md` | Canonical input, identity rules, tables, storage, limits |
| `API.md` | Ingestion API, browser API and push-client reference |
| `DESIGN_SYSTEM.md` | Design tokens, components, layout and interaction rules |
| `DEPLOY.md` | Cloady hosting facts, deployment files and the verified live state |
| `AGENTS.md` | Working rules for development agents |

## Requirements

- Python 3.11+ (the host defaults to 3.13; developed against 3.14)
- No database server: SQLite ships with Python; Pillow reads AVIF and JPEG headers

## Local setup

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows
.venv/bin/python -m pip install -r requirements-dev.txt        # Unix
```

No credentials are needed for local use: sign-in is off, ingestion accepts uploads
from this machine only, and a temporary session key is generated. When you enable
sign-in for a hosted instance, generate the credentials and keep them out of Git:

```bash
python -m app.auth hash                                          # APP_PASSWORD_HASH
python -c "import secrets; print(secrets.token_urlsafe(32))"     # INGEST_TOKEN
```

## Run

```bash
APP_ENV=development \
DATA_DIR=./data \
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On PowerShell set the same values with `$env:NAME="value"`. Open
<http://127.0.0.1:8000>; the gallery shows whatever has been ingested.

`SESSION_SECRET` may be omitted locally (a temporary key is generated, so the CSRF
token resets on restart). Outside development it is required. To require a
password, set `AUTH_ENABLED=1` with `APP_PASSWORD`/`APP_PASSWORD_HASH` and
`INGEST_TOKEN`; the app then refuses to start without them. With
`AUTH_ENABLED=1`, pages, images and the browser API require a session.

## Import content

The processed magazine tree is imported as it is; the importer derives stable ids
from the folder names and page ranges from `spread_pages`:

```bash
python tools/import_magazines.py --dry-run
python tools/import_magazines.py --url http://127.0.0.1:8000
```

It reads `magazines/<issue>/<story>/story.json` plus the spread images and uploads
each story through the ingestion API. Spreads are AVIF (the pipeline's output
format since November 2026); JPEG is still accepted. Re-running updates the same
ids and reports `unchanged` when nothing changed.

Canonical folders (with an explicit `id` and `spreads` list) use the push client:

```bash
export EDL_INGEST_TOKEN="the-generated-token"   # omit for a local, tokenless instance
python tools/push.py --story "path/to/story_001"
python tools/push.py --issue "path/to/wired-uk_2021-03"
```

New content appears in the gallery immediately; no restart or redeploy. Identical
uploads report `unchanged` and write nothing. See `API.md` for the HTTP contract
and `DATA_SCHEMA.md` for the `story.json` format.

## What the app does

| Page | What it provides |
|---|---|
| Explore | Masonry gallery of first spreads, ranked keyword search with phrases and synonyms, magazine/issue filters, shuffle, card-size slider (100–1500px), infinite scroll, save dialog |

Every page header carries a − / + interface-size control (100%–250%) next to the
theme toggle; it scales type, padding, controls and cards together and remembers
the choice.
| Story | Metadata, clickable keywords, all spreads in reading order, full-screen viewer with zoom and keyboard navigation, per-spread and whole-story ZIP download, Similar layouts |
| My Library | Nested collections with cover mosaics, item counts, rename, delete, subcollections, move/copy, manual reorder, collection-scoped search, ZIP export, missing-source placeholders |

## Backup and restore

```bash
python tools/backup.py --data-dir ./data --output ./backups/2026-11-26
python tools/restore.py --backup ./backups/2026-11-26 --data-dir ./restore-test --confirm
```

A backup contains a consistent SQLite copy, every referenced image and a manifest
with counts and SHA-256 checksums. Restore refuses a non-empty target, verifies
every checksum and compares the restored schema version and row counts.

## Tests

```bash
.venv/Scripts/python -m pytest
```

`tests/unit` covers configuration, password hashing, CSRF, text normalisation,
metadata validation, content hashing and the ranking/similarity rules.
`tests/integration` drives the real ASGI app: sign-in and the passwordless mode,
gallery and story pages, private image bytes, AVIF and JPEG ingestion,
add/update/no-op/delete, rejection cases, limits, restart survival, ranked search
and filters, pagination, collections and their nesting, save/reorder/transfer,
missing items, ZIP exports and a backup/restore round trip.

## Configuration

Every variable is documented in `.env.example`.

| Variable | Purpose |
|---|---|
| `AUTH_ENABLED` | `1` turns password sign-in on; off by default locally |
| `APP_PASSWORD_HASH` | scrypt hash of the password; required when sign-in is on |
| `APP_PASSWORD` | Plaintext password, hashed at startup; local convenience only |
| `SESSION_SECRET` | Cookie signing key; required outside development |
| `INGEST_TOKEN` | Bearer token for ingestion; required when sign-in is on, optional locally (tokenless uploads then only from this machine) |
| `DATA_DIR` | Database and image storage; must be persistent and outside the code directory |
| `APP_ENV` | `development` or `production` |
| `SECURE_COOKIES` | HTTPS-only cookies; on by default outside development |
| `MAX_UPLOAD_BYTES` | Largest single image (default 8 MiB) |
| `MAX_STORY_BYTES` | Largest total image payload per story (default 64 MiB) |
| `MAX_SPREADS` | Most spreads in one story (default 200) |
| `MAX_IMAGE_PIXELS` | Decompression-bomb guard (default 40M pixels) |

## Layout

```text
app/
  main.py            app factory, pages, private image route
  config.py          environment -> Settings
  db.py              connections, transactions, migration runner
  auth.py            scrypt hashing, session and CSRF helpers
  models.py          ingestion value objects
  repositories/      story and collection SQL
  routes/            pages, ingestion API, browser JSON API
  services/          storage, ingestion, hashing, text, search, exports
  templates/         Jinja pages and shared partials
  static/css/        design tokens and components
  static/js/         gallery, save dialog, viewer, page behaviour
migrations/          forward-only SQL migrations
tools/               push, backup and restore clients
tests/               unit and integration tests
```

## Deployment

Deployment is GitHub → Cloady App Hosting: every push to `main` builds
`Dockerfile` and restarts the service, and `docker-compose.yml` supplies the
persistent volume and the variables. Read `DEPLOY.md` before deploying — it lists
the required dashboard variables, the compose rules this app depends on, and what
has actually been verified on the host.
