# Progress

Status is reported against the gates in `DEVELOPMENT_PLAN.md`. A milestone is
complete only when its gate passes on the target host with recorded evidence.

---

## M0 — Hosting feasibility and repository foundation

Status: In progress — blocked on Altare access for the host checks
Commit: see the first commit on `main` (repository scaffold)

### Tasks

- [x] Establish the repository and commit the approved plan, agent rules and
      progress template — `DEVELOPMENT_PLAN.md`, `AGENTS.md`, `PRODUCT_SPEC.md`,
      `PROGRESS.md`, `README.md`, `DEPLOY.md`, `.gitignore`, `.env.example`.
- [x] Determine Altare's deployment mechanism, Python support, port/start
      command, environment configuration, TLS and storage options from the
      vendor documentation — recorded in `DEPLOY.md`. **Not yet verified by
      deployment.**
- [ ] Determine the request body limit, proxy/request timeout, usable persistent
      capacity and backup options from actual behaviour — blocked, requires a
      live app.
- [ ] Deploy the minimal FastAPI app from GitHub — blocked: the Altare team and
      console access belong to the owner; `altr` is not installed on this machine.
- [x] Build the minimal protected application to test with — health check,
      single-user login with CSRF, SQLite record, AVIF upload and authenticated
      image delivery (`app/`).
- [ ] Create the test database and test AVIF on the host's persistent volume.
- [ ] Test a restart and a GitHub-triggered redeploy, and confirm the row and
      checksum survive both.
- [ ] Verify authenticated image delivery, upload limits and usable capacity on
      the host.
- [ ] Confirm a backup can be taken outside the app's persistent volume.
- [ ] Record production configuration and owner actions in `DEPLOY.md` — the
      procedure and required variables are written; the observed values are not.

### Tests

| Test | Expected | Actual | Result | Evidence |
|------|----------|--------|--------|----------|
| `pytest` (39 tests) | All pass | 39 passed, 1 third-party deprecation warning | PASS | `39 passed, 1 warning in 7.53s` |
| Unauthenticated `GET /` | Redirect to `/login` | 303 to `/login` | PASS | integration test + live run |
| Unauthenticated `GET /_diag/files/1` | Refused | 401 | PASS | live run |
| Wrong password | 401, no session | 401 | PASS | `test_login_rejects_wrong_password` |
| POST without CSRF token | 403 | 403 | PASS | `test_login_without_csrf_token_is_rejected`, `test_upload_requires_csrf` |
| Restart persistence (in-process) | Same probe token after a new app instance | Same token | PASS | `test_probe_token_survives_a_restart` |
| Restart persistence (real server) | Same token after stopping and starting uvicorn | `e213beaeba48a571` before and after | PASS | live run below |
| AVIF upload and delivery | Bytes identical to the source file | `538a7f38…1ffa098`, 1223 bytes, `image/avif`, `no-store` | PASS | live run below |
| Non-AVIF upload | Rejected, no record or file | 422, page shows no asset | PASS | `test_upload_rejects_a_non_avif_file`, `test_failed_upload_leaves_no_record_or_file` |
| Oversized upload | 413 | 413 | PASS | `test_upload_rejects_a_file_over_the_limit` |
| Production without `SESSION_SECRET` | Startup refuses | `ConfigError` | PASS | `test_production_requires_a_session_secret` |
| Host restart / redeploy persistence | Row and checksum unchanged | Not run — no Altare access | NOT VERIFIED | — |

Live run (local, 26 Nov 2026), two uvicorn starts over one `DATA_DIR`:

```text
health: {"status":"ok","version":"0.1.0"}
login status: 303   probe status: 303   upload status: 303
token1=e213beaeba48a571
sha1=538a7f385e9c99168eb3abc53e7f03db8f9d1cade83e78c0fba7941531ffa098
local sha256: 538a7f385e9c99168eb3abc53e7f03db8f9d1cade83e78c0fba7941531ffa098
--- restart ---
token2=e213beaeba48a571
sha2=538a7f385e9c99168eb3abc53e7f03db8f9d1cade83e78c0fba7941531ffa098
download status=200 bytes=1223
unauthenticated file status: 401
unauthenticated index status: 303
TOKEN PERSISTED: yes
CHECKSUM STABLE: yes
```

### Files changed

```text
.gitignore  .env.example  Procfile  pytest.ini  requirements.txt  requirements-dev.txt
README.md  AGENTS.md  PRODUCT_SPEC.md  DEPLOY.md  PROGRESS.md
app/__init__.py  app/main.py  app/config.py  app/db.py  app/auth.py  app/diagnostics.py
app/templates/base.html  app/templates/login.html  app/templates/index.html
app/static/css/app.css
tests/conftest.py  tests/unit/test_auth.py  tests/unit/test_config.py
tests/integration/test_app.py  tests/fixtures/sample-spread.avif
```

### Known issues / blockers

1. **Host access.** The M0 gate requires an Altare team and console (or `altr`
   signed in). Neither is available here, so no deployment, restart or redeploy
   test has been performed. Every host claim in `DEPLOY.md` is documentation, not
   observation.
2. **Persistence is undocumented for App Hosting.** Altare documents a kept
   "Data folder" for Docker Apps but not for GitHub-deployed apps, and its help
   pages imply the app folder persists while only code is replaced. This is the
   single most important open question; `DATA_DIR` must stay empty of real
   content until it is answered.
3. **Upload limits and timeouts are unknown.** No documented request body limit
   or proxy timeout was found. `MAX_UPLOAD_BYTES` defaults to 8 MB and is
   provisional.
4. **Image dimensions are not recorded.** AVIF validation checks structure only;
   reading real dimensions needs a decoder decision in M1 (the plan requires
   server-measured width/height).
5. **Diagnostics are temporary.** `/_diag/*` exists only for the M0 gate and is
   switched off with `ENABLE_DIAGNOSTICS=0` after approval; it is not an
   ingestion API.

### Decisions requiring owner approval

1. Confirm the Altare app name, team, region and size.
2. Approve the persistent path for `DATA_DIR` once the persistence question is
   answered (or approve an alternative such as images in U3 with SQLite on a
   verified path).
3. Approve backup destination and retention.

### Reproduction / run commands

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
python -m app.auth hash                       # APP_PASSWORD_HASH
APP_ENV=development APP_PASSWORD=local-gate-password DATA_DIR=./data \
  .venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
.venv/Scripts/python -m pytest
```

### Gate outcome: NOT VERIFIED

Local behaviour is verified. The M0 gate itself (record and image surviving a
restart **and a full redeploy on Altare**) has not been tested because the host
is not accessible from this environment. M1 must not start until the owner runs
the checklist in `DEPLOY.md` and it passes.
