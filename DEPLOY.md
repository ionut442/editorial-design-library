# Deployment — Altare App Hosting

**Status:** M0 host checks deferred. Altare hosting was unavailable on
26 November 2026, so the owner asked for the application to be built and run
locally first. Nothing below has been verified on the host; the checklist is
retained for when hosting is restored. Local behaviour, including a server
restart with the library intact, is recorded in `PROGRESS.md`.

Sources read on 26 November 2026:

- <https://docs.altare.gg/apps> (App Hosting)
- <https://docs.altare.gg/platform/resources> (resources, backups, snapshots)
- <https://altare.gg/en/help/apps/sqlite-in-production> (SQLite guidance)
- <https://altare.gg/en/help/apps/host-web-app> (runtime/port model)

## What is verified about the host

These are documented platform behaviours, not yet observed in this project:

| Topic | Fact |
|---|---|
| Deployment | App Hosting builds a GitHub repository on every push to the app's branch; Altare detects the runtime and framework, including FastAPI |
| Python | 3.14, 3.13 (default), 3.12, 3.11 |
| Start command | A `Procfile` `web:` entry overrides detection; this repo ships one |
| Port | The app must listen on `0.0.0.0` and the value of `$PORT` |
| Health check | Configurable path; a new version goes live once it answers within 90 s. Use `/health` |
| Deploys | The new commit builds beside the running version; a failed build changes nothing; any earlier commit can be rolled back |
| Variables | Up to 200 per app (32 KB total), stored encrypted; saving them redeploys |
| Injected variables | `ALTARE`, `ALTARE_ENV`, `ALTARE_DEPLOY`, `ALTARE_GIT_REPO`, `ALTARE_GIT_BRANCH`, `ALTARE_GIT_COMMIT_SHA`, `ALTARE_URL`, `ALTARE_HEALTH_PATH`, `PORT` |
| HTTPS | Every app gets `<name>.go.altare.global` with a certificate; up to 5 custom domains via CNAME |
| Static caching | Edge-cached until the next deploy, except responses that set cookies or `no-store` |
| Free pool | 6 GB memory, 150% CPU, 10 GB disk, 4 server slots; 3 snapshot slots shared per team |
| Backups | Per-app backups (a copy of the app's files) and team-wide snapshots kept offsite |
| Database | No built-in SQL server; SQLite on the app's disk is the documented choice for a single app |

## What is NOT verified and blocks the M0 gate

1. **Whether the app's own filesystem survives a GitHub-triggered redeploy.**
   Docker Apps have an explicit "Data folder", but App Hosting does not document
   one. Altare's help pages about updating an app imply the app folder persists
   and only code files are replaced, while a deploy from GitHub may replace the
   whole directory.
2. Whether the request body limit and proxy timeout allow the intended uploads.
3. Whether a directory outside the deployed code root is writable and persistent.

Until (1) and (3) are answered, `DATA_DIR` must not hold real content. The app logs
a warning and shows a banner when `DATA_DIR` is inside the code root, so the check
cannot be missed.

## Owner actions to complete M0

1. In the Altare console, create an app from `ionut442/editorial-design-library`,
   branch `main`. Runtime: Python 3.13 (default). Build: none. Start command: the
   `Procfile` entry (`uvicorn app.main:app --host 0.0.0.0 --port $PORT
   --proxy-headers --forwarded-allow-ips="*"`).
2. Set variables:

   | Variable | Value |
   |---|---|
   | `AUTH_ENABLED` | `1` — **required on the host**; the local build defaults to off |
   | `APP_PASSWORD_HASH` | output of `python -m app.auth hash` |
   | `INGEST_TOKEN` | long random value; required when `AUTH_ENABLED=1` |
   | `SESSION_SECRET` | long random value (`python -c "import secrets;print(secrets.token_urlsafe(48))"`) |
   | `APP_ENV` | `production` |
   | `SECURE_COOKIES` | `1` |
   | `ENABLE_DIAGNOSTICS` | `1` (turn off after the gate) |
   | `DATA_DIR` | absolute path outside the deployed directory, e.g. `/home/<user>/edl-data` — confirm in step 4 |

   Do not publish with `AUTH_ENABLED` unset: pages, images and the browser API
   would be open, and ingestion would be limited to loopback only.

3. Set the health check path to `/health`.
4. Run the M0 verification checklist below.
5. Record the actual values, limits and results in this file, then stop for owner
   approval.

## M0 verification checklist

Sign in at `https://<app>.go.altare.global`, then on the persistence-check page:

| # | Action | Expected |
|---|---|---|
| 1 | Note the data directory and confirm it is **not** inside the code root | No storage warning banner |
| 2 | "Write record" | A 16-hex-character token and timestamp appear |
| 3 | Upload a real 1200 px AVIF spread | The image renders and its SHA-256 is shown |
| 4 | Restart the app (console restart) | The token and SHA-256 are unchanged; the banner shows the same data directory |
| 5 | Re-upload `tests/fixtures/sample-spread.avif` and compare | Page checksum equals `sha256sum` of the local file |
| 6 | Trigger a redeploy (push an empty commit, or deploy the same commit again) | Token and SHA-256 are still unchanged; `ALTARE_GIT_COMMIT_SHA` updates |
| 7 | Sign out, reload `/` | Redirected to `/login`; `GET /_diag/files/1` without a session returns 401 |
| 8 | Take a backup, download it outside the app | The archive contains `library.sqlite3` and the uploaded image |
| 9 | Record disk free space from the page | Enough for the planned library; note the number |

Report the results in `PROGRESS.md` and stop. If steps 2–6 do not survive, the
gate fails: propose a verified alternative (for example a persistent volume path
if Altare documents one, or moving images to U3 while keeping SQLite on a
verified path) before writing any ingestion code.

## Operating notes

- The start command trusts `X-Forwarded-*` headers from the platform proxy
  (`--proxy-headers --forwarded-allow-ips="*"`). The app is single-instance.
- With `AUTH_ENABLED=1`, images are served only through the authenticated route
  with `Cache-Control: private, no-store`, so the edge cache never holds them.
  The passwordless local mode must not be exposed publicly.
- SQLite runs in WAL mode with a 5 s busy timeout. The `-wal` and `-shm` files
  are part of the database and must be included in backups.
- Health check: `GET /health` returns `{"status": "ok"}`; it returns 503 when the
  database cannot be read.
- After M0 approval, set `ENABLE_DIAGNOSTICS=0` and delete this section's
  diagnostic endpoints in M1.

## Open questions for the owner

1. Which Altare team, region and app size should the library use?
2. Where should persistent data live once step 4 establishes the writable path?
3. Where should off-volume backups be stored, and with what retention?
