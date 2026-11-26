# Agent rules — Editorial Design Library

Read `DEVELOPMENT_PLAN.md` first. It is the approved baseline; this file only
turns it into working conventions.

## Milestone discipline

- Execute **one milestone at a time** and stop at its gate. The plan assigns M0
  to the development agent; do not start M1+ until the owner approves M0.
- The owner controls approvals. Never mark a milestone complete because code
  compiles or a route exists.
- Update `PROGRESS.md` at every checkpoint using its template, with real
  evidence. Report what was **not** verified as clearly as what was.
- Record assumptions and open questions instead of inventing product decisions.

## Non-negotiable constraints

- Private, single-user application. No public listings, images or downloads.
- The database and image storage are user content: never reset them on startup
  or deploy, never commit them, never delete them to "fix" a state.
- No PDF rendering, OCR, image conversion, thumbnailing, embeddings, vector
  search or cloud AI in the app. Images arrive as final AVIF.
- No new product features, framework swaps or UI redesigns without approval.
- No magazine content, credentials or backups in Git, logs or static files.

## Code conventions

- Python 3.11+ syntax (the host defaults to 3.13). FastAPI + Jinja2 + vanilla
  JS + CSS. Small, explicit modules; no framework layers that are not used.
- Configuration only through `app.config.load_settings`; never read `os.environ`
  in business logic.
- All browser mutations are POST with a CSRF token; all HTML/JSON routes except
  `/health` and `/login` require a session.
- Authenticated responses set `Cache-Control: private, no-store`.
- SQL goes through `app.db`; use bound parameters and explicit transactions.
- Server-generated storage names only; never a client-supplied filename on disk.
- Timestamps are UTC ISO 8601 with a `Z` suffix.

## Commands

```bash
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt  # Windows
.venv/bin/python -m pip install -r requirements-dev.txt                             # Unix

python -m app.auth hash          # produce APP_PASSWORD_HASH
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
pytest
```

Run the app locally with `APP_PASSWORD` (or `APP_PASSWORD_HASH`) and
`APP_ENV=development`; `.env.example` lists every variable.

## Tests

- `tests/unit` covers pure logic (config, hashing, CSRF).
- `tests/integration` drives the real ASGI app, including restart persistence.
- Fixtures are synthetic and committed; real magazine data stays private.
- A failing test blocks a gate. Fix the cause, never weaken the assertion.
