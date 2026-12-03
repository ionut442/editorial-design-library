# Deployment — Cloady App Hosting

**Status:** live and verified on 29 November 2026.

```text
app      editorial-design-library
url      https://editorial-design-library-tpru6hzm-daniel-mcleland.cloady.io
app id   app_daniel-mcleland_editorial-design-library
region   eu1 · production · workspace daniel-mcleland
source   github.com/ionut442/editorial-design-library, branch main, auto-deploy on push
build    Dockerfile (Cloady: "building Dockerfile — railpack skipped")
storage  volume "library", 2 GB, mounted at /data
```

The Altare attempt of 27 November 2026 is recorded in `PROGRESS.md`; that host
never gave the app a public port, so the owner moved the app to Cloady.

## Deployment files

| File | Why it exists |
|---|---|
| `Dockerfile` | `python:3.13-slim`, installs `requirements.txt`, runs uvicorn on `0.0.0.0:3000` with proxy headers — the same command as `Procfile` |
| `docker-compose.yml` | Declares the one service: public port 3000, the `library` volume at `/data`, `DATA_DIR=/data`, `APP_ENV=production`, and the app variables passed as `${…}` |
| `.dockerignore` | Keeps `data/`, `magazines/`, `.venv`, `tests/` and `.env*` out of the image |
| `Procfile` | Kept for hosts that read it; Cloady uses the Dockerfile |

Cloady fixes an app's services and volumes when the app is created, with one
exception: **a GitHub-built app re-reads its compose file on every deploy**. That
is how the volume was attached to the already-created app — the first deploy
after `docker-compose.yml` landed replaced the service definition and created
`library` (2 GB, `/data`). `Settings → Volumes` showed `0 — set at creation`
before it and `library 2 GB /data · app` after.

## Variables

Set in the dashboard under Settings → Environment (imported from the local,
git-ignored `.env.production`; values never enter the repository or chat):

| Variable | Purpose |
|---|---|
| `AUTH_ENABLED=1` | Turns on sign-in for pages, images and the browser API |
| `APP_PASSWORD_HASH` | scrypt hash from `python -m app.auth hash` |
| `SESSION_SECRET` | Session signing key; production refuses to boot without it |
| `INGEST_TOKEN` | Bearer token for `tools/push.py` / `tools/import_magazines.py` |
| `SECURE_COOKIES=1` | Cookies only over HTTPS |

`DATA_DIR`, `APP_ENV` and `SECURE_COOKIES` are also set in the compose file, so a
deploy cannot silently fall back to development defaults.

### The one gotcha worth remembering

Compose's `env_file: [".env"]` did **not** deliver the dashboard variables: the
container booted without `SESSION_SECRET` and died with
`ConfigError: SESSION_SECRET must be set outside local development`. Listing each
variable in the service's `environment:` as `"${NAME}"` — the mechanism Cloady's
own templates use — fixed it. Any new variable the app reads must be added there.

## Importing the library

The database and images are user content and stay out of Git; the host receives
them through the ingestion API, which accepts only AVIF/JPEG spreads:

```bash
set -a; . ./.env.production; set +a
.venv/Scripts/python tools/import_magazines.py \
  --url https://editorial-design-library-tpru6hzm-daniel-mcleland.cloady.io \
  --token "$INGEST_TOKEN"
```

Re-running is safe: ids are `<issue-folder>_story_<n>`, so a repeat upload updates
the same stories instead of duplicating them.

## Verified on the host (29 November 2026)

| Check | Expected | Actual | Result |
|---|---|---|---|
| Health | 200 JSON | `{"status":"ok","version":"0.2.0"}` | PASS |
| Sign-in gate | Redirect | `/` → 303 `/login`; `/login` 200 | PASS |
| Browser API without session | 401 | 401 | PASS |
| Ingestion without token | 401 | 401 | PASS |
| Scripts/JS shipped | Newest build | Page HTML carries `edl-ui-scale` from `c737894` | PASS |
| Import | 915 stories, 2,797 spreads | 915 stories, 2,797 spreads, 0 failed | PASS |
| Images on disk | 2,702 AVIF | 2,702 files, `du -sh /data` = 549 MB | PASS |
| PDFs on disk | None | `find /data -name '*.pdf'` = 0 | PASS |
| Image delivery | `private, no-store` | Not exercised through a browser session | NOT VERIFIED |
| Sign-in with the real password | Session granted | Not exercised (password is the owner's) | NOT VERIFIED |
| Backup / restore on the host | Archive round-trips | Not run on the host | NOT VERIFIED |

Host facts observed in the container (`Terminal` on the service): the app runs as
root from `/app`, the database is `/data/library.sqlite3` with `media/`
beside it, and the counters match the local library exactly.

## Operating notes

- Free-tier workspace: 0.5 vCPU, 1 GB RAM, 5 GB SSD, 10 GB outbound per month.
  549 MB of AVIF and a 2 GB volume fit; a month of heavy browsing could approach
  the traffic allowance.
- Every push to `main` rebuilds and restarts; the volume keeps the library.
- SQLite runs in WAL mode with a 5 s busy timeout. The `-wal` and `-shm` files are
  part of the database and belong in any backup.
- `GET /health` returns 503 when the database cannot be read.
- Cloady can snapshot volumes (`Settings → Backups`); the app's own
  `tools/backup.py` remains the way to take a portable archive.

## Second host — Nodaroo free container (3 December 2026)

```text
panel    panel.nodaroo.com (Pterodactyl), server "design-library"
uuid     66c51459-76b6-4a5d-ba9b-e1895684d635
url      http://us5.nodaroo.fun:25886  (plain HTTP; the panel exposes one TCP port)
runtime  Python 3.12 egg, /home/container, 6 GiB RAM, 200% CPU, 50 GiB disk
start    start.py sets APP_ENV=development, DATA_DIR=/home/container/data and
         INGEST_TOKEN, then runs uvicorn on 0.0.0.0:25886 with 4 workers
```

The egg has no shell and no Docker Compose; files arrive through the panel file
manager or API, and the library arrives through the ingestion API exactly as on
Cloady:

```bash
EDL_INGEST_TOKEN="<token from start.py>" .venv/Scripts/python tools/import_magazines.py \
  --url http://us5.nodaroo.fun:25886
```

Re-running is safe (ids are stable); a second importer walking the folder list in
reverse halves the wall time, because each story POST costs about 2.5 s. The
container has no TLS, so `SECURE_COOKIES` must stay off and sign-in is currently
disabled (`AUTH_ENABLED` unset) — enabling it later means adding
`SESSION_SECRET`/`APP_PASSWORD_HASH` to `start.py`.
