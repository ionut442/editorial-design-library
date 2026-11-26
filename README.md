# Editorial Design Library

A private, single-user library of finished magazine stories for visual editorial
inspiration. Stories arrive as final AVIF spreads plus metadata through an
authenticated API and are browsed in the web UI.

**Current state:** the application runs locally. M0's host checks on Altare were
deferred by the owner (hosting issue), so the local build continues: the library
schema, content-addressed image storage, the bearer-token ingestion API, the push
client and a provisional gallery and story page are implemented and tested.
Explore search, collections, the image viewer and the approved design system are
later milestones; see `DEVELOPMENT_PLAN.md` and `PROGRESS.md`.

Planning documents:

| File | Contents |
|---|---|
| `DEVELOPMENT_PLAN.md` | Approved plan, milestones and gates (authoritative) |
| `PRODUCT_SPEC.md` | Approved scope and exclusions |
| `PROGRESS.md` | Milestone status with real test evidence |
| `DATA_SCHEMA.md` | Canonical input, identity rules, tables, storage, limits |
| `API.md` | Ingestion API and push-client reference |
| `DEPLOY.md` | Altare hosting facts and the persistence checklist (deferred) |
| `AGENTS.md` | Working rules for development agents |

## Requirements

- Python 3.11+ (the host defaults to 3.13; developed against 3.14)
- No database server: SQLite ships with Python; Pillow decodes AVIF headers

## Local setup

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows
.venv/bin/python -m pip install -r requirements-dev.txt        # Unix
```

Generate the two credentials and keep them out of Git:

```bash
python -m app.auth hash                                          # APP_PASSWORD_HASH
python -c "import secrets; print(secrets.token_urlsafe(32))"     # INGEST_TOKEN
```

## Run

```bash
APP_ENV=development \
APP_PASSWORD=choose-a-password \
INGEST_TOKEN=the-generated-token \
DATA_DIR=./data \
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On PowerShell set the same values with `$env:NAME="value"`. Open
<http://127.0.0.1:8000>, sign in, and the gallery shows whatever has been ingested.

For local work `APP_PASSWORD` is accepted instead of `APP_PASSWORD_HASH`, and
`SESSION_SECRET` may be omitted (a temporary key is generated, so sessions end on
restart). Outside development both are required, as is `INGEST_TOKEN`, and the app
refuses to start without them.

## Upload a story

```bash
export EDL_INGEST_TOKEN="the-generated-token"
python tools/push.py --story "path/to/story_001"
python tools/push.py --issue "path/to/wired-uk_2021-03"
```

New content appears in the gallery immediately; no restart or redeploy. Identical
uploads report `unchanged` and write nothing. See `API.md` for the HTTP contract
and `DATA_SCHEMA.md` for the `story.json` format.

## Tests

```bash
.venv/Scripts/python -m pytest
```

`tests/unit` covers configuration, password hashing, CSRF, text normalisation,
metadata validation and content hashing. `tests/integration` drives the real ASGI
app: sign-in, gallery and story pages, private image bytes, ingestion add/update/
no-op/delete, rejection cases, limits, and survival of a simulated restart.

## Configuration

Every variable is documented in `.env.example`.

| Variable | Purpose |
|---|---|
| `APP_PASSWORD_HASH` | scrypt hash of the single-user password (preferred) |
| `APP_PASSWORD` | Plaintext password, hashed at startup; local convenience only |
| `SESSION_SECRET` | Cookie signing key; required outside development |
| `INGEST_TOKEN` | Bearer token for the ingestion API (required, ≥16 chars) |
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
  repositories/      story SQL (upsert, tombstone, card and detail queries)
  routes/            ingestion API (bearer token)
  services/          storage, ingestion validation, hashing, text normalisation
  templates/         Jinja pages
  static/css/        shared styles (provisional until M2)
migrations/          forward-only SQL migrations
tools/push.py        operator upload client
tests/               unit and integration tests
```

## Deployment

Deployment target is GitHub → Altare App Hosting. Read `DEPLOY.md` before
deploying: it lists the documented host behaviour, the required variables and the
persistence checklist that is still unverified because hosting is currently
unavailable.
