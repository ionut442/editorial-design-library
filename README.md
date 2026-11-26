# Editorial Design Library

A private, single-user library of finished magazine stories for visual editorial
inspiration. Stories arrive as final AVIF spreads plus metadata through an
authenticated API and are browsed, searched and collected in the web UI.

**Current state:** M0 — hosting feasibility and repository foundation. The
application is a minimal, protected scaffold whose job is to prove that the
database and image files survive a restart and a redeploy on Altare. Explore,
search and collections do not exist yet; see `DEVELOPMENT_PLAN.md` for the
milestones.

Planning documents:

| File | Contents |
|---|---|
| `DEVELOPMENT_PLAN.md` | Approved plan, milestones and gates (authoritative) |
| `PRODUCT_SPEC.md` | Approved scope and exclusions |
| `PROGRESS.md` | Milestone status with real test evidence |
| `DEPLOY.md` | Hosting facts, deployment steps and the M0 verification checklist |
| `AGENTS.md` | Working rules for development agents |

## Requirements

- Python 3.11+ (the host defaults to 3.13; developed against 3.14)
- No database server: SQLite ships with Python

## Local setup

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows
.venv/bin/python -m pip install -r requirements-dev.txt        # Unix
```

Generate a password hash and keep it out of Git:

```bash
python -m app.auth hash          # prints APP_PASSWORD_HASH
```

Run the app:

```bash
# Windows PowerShell, for example
$env:APP_ENV="development"; $env:APP_PASSWORD_HASH="scrypt$..."; $env:DATA_DIR="./data"
.venv/Scripts/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>, sign in, then use the persistence-check page to
write a database record and upload an AVIF.

For local work `APP_PASSWORD` is accepted instead of `APP_PASSWORD_HASH`, and
`SESSION_SECRET` may be omitted (a temporary key is generated, so sessions end on
restart). Outside development both are required and the app refuses to start
without them.

## Tests

```bash
.venv/Scripts/python -m pytest
```

`tests/unit` covers configuration, password hashing and CSRF; `tests/integration`
drives the real app over ASGI, including a simulated restart and authenticated
AVIF delivery.

## Configuration

Every variable is documented in `.env.example`. The important ones:

| Variable | Purpose |
|---|---|
| `APP_PASSWORD_HASH` | scrypt hash of the single-user password (preferred) |
| `APP_PASSWORD` | Plaintext password, hashed at startup; local convenience only |
| `SESSION_SECRET` | Cookie signing key; required outside development |
| `DATA_DIR` | Database and image storage; must be persistent and outside the code directory |
| `APP_ENV` | `development` or `production` |
| `SECURE_COOKIES` | Forces HTTPS-only cookies; on by default outside development |
| `ENABLE_DIAGNOSTICS` | Temporary M0 persistence/AVIF endpoints; set `0` after the gate |
| `MAX_UPLOAD_BYTES` | Upload size limit for the diagnostic endpoint |

## Layout

```text
app/
  main.py          application factory, health, login, protected index
  config.py        environment -> Settings
  db.py            SQLite connection, schema and M0 queries
  auth.py          scrypt hashing, session and CSRF helpers
  diagnostics.py   temporary M0 persistence and AVIF endpoints
  templates/       Jinja pages
  static/css/      shared styles and tokens
tests/             unit and integration tests
```

## Deployment

Deployment is from GitHub to Altare App Hosting (Python runtime, `Procfile`
start command, HTTPS domain). Read `DEPLOY.md` before deploying; it lists the
verified host behaviour, the required variables and the M0 gate checklist.
