# Progress

Status is reported against the gates in `DEVELOPMENT_PLAN.md`. A milestone is
complete only when its gate passes with recorded evidence. On 26 November 2026
the owner reported an Altare hosting problem and asked for the application to be
built and run locally first, so host checks are deferred rather than passed.

---

## M0 — Hosting feasibility and repository foundation

Status: In progress — host gate deferred by the owner (hosting unavailable);
local behaviour verified
Commit: `b7f5b1d` (scaffold), plus the local-build commits on `main`

### Tasks

- [x] Establish the repository and commit the approved plan, agent rules and
      progress template — `DEVELOPMENT_PLAN.md`, `AGENTS.md`, `PRODUCT_SPEC.md`,
      `PROGRESS.md`, `README.md`, `DEPLOY.md`, `.gitignore`, `.env.example`.
- [x] Determine Altare's documented deployment mechanism, Python support,
      port/start command, environment configuration, TLS and storage options —
      recorded in `DEPLOY.md`. **Documentation only, not observed.**
- [ ] Determine the request body limit, proxy/request timeout and usable
      persistent capacity from actual behaviour — blocked, requires a live app.
- [ ] Deploy the application from GitHub — blocked: no Altare access here.
- [x] Build the protected application locally — health check, single-user login
      with CSRF, SQLite storage, AVIF upload through the ingestion API and
      authenticated image delivery.
- [x] Create a test database and real AVIF spreads on a data directory, and
      verify the row contents and image checksums — see the M1 live run below.
- [x] Test a restart — same database rows, same image checksum, same session.
- [ ] Test a GitHub-triggered redeploy on the host — blocked.
- [x] Verify authenticated image delivery and upload limits locally — 401 without
      a session; 413 above the configured limits (integration tests).
- [ ] Confirm a backup can be taken outside the app's persistent volume on the
      host — blocked. (Locally the data directory is a normal directory.)
- [ ] Record production configuration and owner actions in `DEPLOY.md` — the
      procedure and variables are written; observed host values are not.

### Tests

| Test | Expected | Actual | Result | Evidence |
|------|----------|--------|--------|----------|
| `pytest` (93 tests) | All pass | 93 passed, 1 third-party deprecation warning | PASS | `93 passed, 1 warning in 12.76s` |
| Unauthenticated `GET /` | Redirect to `/login` | 303 to `/login` | PASS | live run + `test_index_requires_sign_in` |
| Unauthenticated `GET /files/...` | Refused | 401 | PASS | live run + `test_image_delivery_requires_a_session` |
| Wrong password / missing CSRF | 401 / 403, no session | 401 / 403 | PASS | `test_login_rejects_wrong_password`, `test_login_without_csrf_token_is_rejected` |
| Production without `SESSION_SECRET` | Startup refuses | `ConfigError` | PASS | `test_production_requires_a_session_secret` |
| Missing `INGEST_TOKEN` | Startup refuses | `ConfigError` | PASS | `test_missing_ingest_token_is_a_config_error` |
| Restart persistence (real server) | Same rows, checksum and session | 4 stories, identical SHA-256, session still valid | PASS | live run below |
| Restart persistence (in-process) | Same image bytes after a new app instance | Identical bytes | PASS | `test_stories_and_images_survive_a_restart` |
| Host restart / redeploy persistence | Row and checksum unchanged | Not run — hosting unavailable | NOT VERIFIED | — |

Live run (local, 26 Nov 2026), two uvicorn starts over one `DATA_DIR`:

```text
health: {"status":"ok","version":"0.2.0"}
login POST: 303   gallery cards: 4   story detail spreads: 3
image: 200 image/avif 4370 bytes
download sha: 102fe6eb03ed3585e45ec675aec32e0fbdaa524595cb84d8b02c6fd4a61a5471
source   sha: 102fe6eb03ed3585e45ec675aec32e0fbdaa524595cb84d8b02c6fd4a61a5471
unauthenticated image: 401   unauthenticated index: 303
--- restart (new process, same DATA_DIR) ---
gallery cards after restart: 4
image after restart: 200 4370 bytes
sha after restart: 102fe6eb03ed3585e45ec675aec32e0fbdaa524595cb84d8b02c6fd4a61a5471
api after restart: 4 stories
database: 110592 bytes   stored assets: 8 files, 44 KB
```

The M0 scaffold's throwaway tables were migrated away on the first start with the
new schema (`Dropped the M0 scaffold tables (diagnostic_assets, persistence_probe)`),
which also confirms the legacy-database path.

### Known issues / blockers

1. **Host access.** No Altare team or console access, so no deployment, restart or
   redeploy test has been performed. Every host claim in `DEPLOY.md` is
   documentation, not observation.
2. **App-folder persistence is undocumented for App Hosting.** Altare documents a
   kept "Data folder" for Docker Apps but not for GitHub-deployed apps. This is
   still the decisive question; `DATA_DIR` holds only test content.
3. **Host request limits and timeouts are unknown.** Local limits are enforced
   (`MAX_UPLOAD_BYTES` 8 MiB, `MAX_STORY_BYTES` 64 MiB, `MAX_SPREADS` 200,
   `MAX_IMAGE_PIXELS` 40M) but the proxy's own limit is unverified.
4. **`DATA_DIR` is inside the code directory locally.** That is intentional for a
   local run; the app logs a warning and shows a banner.

### Decisions requiring owner approval

1. Whether to keep developing locally through the milestones while hosting is
   unavailable (this checkpoint assumes yes, per the owner's instruction).
2. Approve the persistent path for `DATA_DIR` once hosting is restored.
3. Approve backup destination and retention.

### Gate outcome: NOT VERIFIED (host half deferred)

Local behaviour is verified, including persistence across a process restart. The
M0 gate itself requires a record and image surviving a **restart and a full
redeploy on Altare**; that has not been tested because the host is unavailable.

---

## M1 — Data model, storage and ingestion API

Status: In progress — implemented and verified locally with synthetic spreads;
real magazine ingestion and owner review pending
Commit: see the local-build commits on `main`

### Tasks

- [ ] Inspect existing processed story folders and produce a compatibility report
      — pending: no real magazine folder has been supplied. The canonical schema
      follows the plan's proposed contract; it has not been reconciled with real
      inputs, and no quality/dimension claim about real spreads has been made.
- [x] Finalise the canonical JSON schema, required/optional fields, identifier
      strategy, metadata adaptation and update/delete semantics —
      `DATA_SCHEMA.md`, `migrations/001_library.sql`.
- [x] Implement SQLite migrations, constraints and repository layer; separate the
      database and image storage from the deployment directory via `DATA_DIR` —
      `app/db.py` (forward-only migrations, version guard, legacy scaffold
      migration), `app/repositories/stories.py`.
- [x] Implement the protected upload/list/delete API, staging, validation,
      deterministic content hash, content-addressed asset publication and failure
      behaviour — `app/routes/ingestion_api.py`, `app/services/ingestion.py`,
      `app/services/storage.py`, `app/services/hashing.py`.
- [x] Build `tools/push.py` for a story or whole issue with dry-run, progress,
      incremental upload, retries and an error summary; token from the
      environment, no image optimisation.
- [x] Write unit/integration tests for input validation, duplicates, metadata
      updates, image replacement, limits, rejection cases, delete behaviour,
      restart persistence and concurrent-safe publication — 93 tests.
- [ ] Upload at least one actual complete magazine and verify counts, order,
      metadata and checksums against the source folders — pending: no real
      magazine is available. Four synthetic demo stories were ingested and the
      delivered bytes were compared with the sources.
- [x] Exercise a metadata correction and an unchanged retry without redeploying —
      covered by tests and by the live double push.

### Tests

| Test | Expected | Actual | Result | Evidence |
|------|----------|--------|--------|----------|
| Full suite | All pass | 93 passed, 1 third-party warning | PASS | `93 passed, 1 warning in 12.76s` |
| First issue push | 4 stories added | `4 added, 0 updated, 0 unchanged, 0 failed` | PASS | live run |
| Second identical push | Nothing written | `0 added, 0 updated, 4 unchanged, 0 failed` | PASS | live run |
| Idempotency at row level | No new story/spread rows | Rows unchanged | PASS | `test_identical_push_is_unchanged_and_adds_no_rows` |
| Metadata update | Same id, revision + 1 | revision 2, title/keywords updated | PASS | `test_metadata_update_keeps_identity_and_increments_revision` |
| Image replacement | Same spread id, new bytes | revision 2, delivered bytes match the new file | PASS | `test_changed_image_updates_the_same_story` |
| Invalid upload | 422, no published record | 422, story list empty | PASS | `test_invalid_identifier_is_rejected`, `test_non_avif_file_is_rejected`, `test_missing_spread_file_is_rejected`, `test_undeclared_file_is_rejected`, `test_unsafe_file_name_is_rejected` |
| Oversized image / story / request | 413 | 413 in all three cases | PASS | `test_oversized_image_is_rejected`, `test_story_byte_limit_is_enforced`, `test_oversized_request_body_is_refused_before_parsing` |
| Wrong or missing token | 401 | 401 for header, query string and delete | PASS | `test_requests_without_a_valid_token_are_rejected` |
| Token as browser session | Cannot open pages | 303 to `/login` | PASS | `test_bearer_token_does_not_open_pages` |
| Delete | Tombstone, images 404, saved ids kept | `deleted`, then `already_deleted`, pages 404 | PASS | `test_delete_tombstones_the_story_and_its_images` |
| Restore after delete | Same id, revision + 1 | revision 3, story visible again | PASS | `test_deleted_story_can_be_uploaded_again` |
| Private image bytes | Byte-identical, `private, no-store` | SHA-256 matches source, 200 | PASS | live run + `test_image_delivery_returns_the_exact_stored_bytes` |
| Restart | Stories and image bytes persist | 4 stories, identical SHA-256 | PASS | live run + `test_stories_and_images_survive_a_restart` |
| Gallery content | First spread only, no source caption | 1 card per story, spread count shown, no magazine/issue text | PASS | `test_gallery_shows_only_the_first_spread` |
| Story page | All spreads in reading order | 3 URLs in order, metadata and keywords shown | PASS | `test_story_page_lists_every_spread_in_order` |
| Real magazine ingestion | Counts and checksums match sources | Not run — no real magazine available | NOT VERIFIED | — |

### Files changed

```text
migrations/001_library.sql          app/db.py (migration runner, version guard)
app/models.py                       app/services/storage.py
app/services/ingestion.py           app/services/hashing.py
app/services/text.py                app/repositories/stories.py
app/routes/ingestion_api.py         app/main.py (pages, image route, size guard)
app/config.py (INGEST_TOKEN, limits)  app/__init__.py (0.2.0)
app/templates/index.html            app/templates/story.html
app/templates/not_found.html        app/templates/base.html
app/static/css/app.css              tools/push.py
tests/conftest.py                   tests/integration/test_app.py
tests/integration/test_ingestion_api.py
tests/unit/test_config.py           tests/unit/test_ingestion.py
tests/unit/test_hashing.py          tests/unit/test_text.py
DATA_SCHEMA.md                      API.md
README.md                           .env.example
requirements.txt                    requirements-dev.txt
```

Removed: `app/diagnostics.py` and its `/_diag/*` routes, `ENABLE_DIAGNOSTICS`,
and the M0 probe/asset tables (test data only).

### Known issues / blockers

1. **No real magazine content yet.** Ingestion, ordering, hashing and delivery are
   verified with synthetic AVIF spreads and demo metadata. The plan requires real
   spreads for the M1 gate and for the visual quality check.
2. **Schema compatibility unconfirmed.** Real `story.json` files may use different
   field names; an adapter can be added once real inputs exist, without changing
   the database model.
3. **No thumbnails.** Gallery cards load the full first spread (as approved for
   the first implementation). Performance is unmeasured.
4. **Writes are serialised.** SQLite with `BEGIN IMMEDIATE` and a 5 s busy
   timeout; concurrent updates of one story are sequential (last wins), and there
   is no `If-Match` conflict response yet.
5. **Pillow is now a runtime dependency** for AVIF dimension measurement; no
   server-side conversion, resizing or quality validation is performed.
6. **Unreferenced assets accumulate** after failed or superseded uploads; they are
   content-addressed and reused by retries. Reclaiming them belongs to M6.
7. **UI is provisional.** Gallery and story pages are functional but were not
   designed; M2 approval is still required before the real UI work.

### Decisions requiring owner approval

1. Confirm the canonical field names against real processed story folders (or
   approve the adapter approach once those folders are inspected).
2. Confirm the ingestion limits (8 MiB per image, 64 MiB per story, 200 spreads,
   40M pixels) after the first real magazine upload.
3. Confirm that the local build may continue into the UI milestones while hosting
   remains unavailable.

### Reproduction / run commands

```bash
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest

APP_ENV=development \
APP_PASSWORD=library-local-2026 \
SESSION_SECRET=local-session-secret-0123456789abcdef \
INGEST_TOKEN=local-dev-ingest-token-please-change \
DATA_DIR=./data \
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8765

EDL_INGEST_TOKEN=local-dev-ingest-token-please-change \
  .venv/Scripts/python tools/push.py --issue data/demo-issue --url http://127.0.0.1:8765
```

`data/` is ignored by Git; the demo issue under `data/demo-issue` is generated
locally and is not repository content.

### Gate outcome: NOT VERIFIED

The implemented workflow is verified locally: real AVIF bytes round-trip
unchanged, identical uploads are no-ops, invalid uploads publish nothing, updates
keep identity, deletes tombstone, and data survives a restart. The M1 gate also
requires at least one **actual** complete magazine ingested and reconciled with
its source folder, which needs real content from the owner.
