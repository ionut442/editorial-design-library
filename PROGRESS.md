# Progress

Status is reported against the gates in `DEVELOPMENT_PLAN.md`. A milestone is
complete only when its gate passes with recorded evidence. On 26 November 2026
the owner reported an Altare hosting problem and asked for the whole application
to be finished and run locally first, so host checks are deferred rather than
passed. That instruction is the owner override recorded below: the milestones
after M0 were implemented locally without a pause for their usual approval gates.

Later the same day the owner asked for the six real magazines in `magazines/` to
be imported, the sample content deleted, and sign-in removed for now. The demo
library was wiped, all six issues were imported (93 stories, 298 spreads), and
authentication now defaults to off while remaining available behind
`AUTH_ENABLED=1`. That switch must be turned on before any hosted release.

---

## M0 — Hosting feasibility and repository foundation

Status: Host gate deferred by the owner; local behaviour verified
Commit: `b7f5b1d` (scaffold), `21f1531` (local library), later commits on `main`

### Tasks

- [x] Repository scaffold, plan, agent rules and progress template.
- [x] Documented Altare's deployment mechanism, Python support, start command,
      environment variables, TLS and storage options — `DEPLOY.md`, documentation
      only, never observed on the host.
- [ ] Deploy from GitHub — blocked: no Altare access here.
- [x] Protected application with health check, login, CSRF, SQLite and AVIF
      delivery — implemented and verified locally.
- [x] Restart persistence — same stories, same image checksum, same session.
- [x] Upload limits and private image delivery verified locally.
- [ ] Host request limits, proxy timeout, usable capacity and off-volume backups —
      blocked.
- [x] Record production variables and the owner checklist in `DEPLOY.md`.

### Tests

| Test | Expected | Actual | Result |
|---|---|---|---|
| Full suite | All pass | 138 passed, 1 third-party warning | PASS |
| Unauthenticated page/image/API | Refused | `303` page, `401` image and API | PASS |
| Restart (real server) | Same rows, checksum, session | 4 stories, identical SHA-256 | PASS |
| Host restart/redeploy | Survives both | Not run | NOT VERIFIED |

### Gate outcome: NOT VERIFIED (host half deferred)

Local persistence is verified; the gate's redeploy half needs the host.

---

## M1 — Data model, storage and ingestion API

Status: Implemented and verified locally; real magazine ingestion pending

### Tasks

- [ ] Compatibility report from real processed story folders — pending: no real
      magazine folder has been supplied. The canonical schema follows the plan's
      proposed contract.
- [x] Canonical schema, identity rules, migrations, update/delete semantics —
      `DATA_SCHEMA.md`, `migrations/001_library.sql`, legacy M0 tables migrated.
- [x] Repository layer, content-addressed storage, staging and failure behaviour.
- [x] Bearer-token upload/list/delete API with validation, hashing and limits.
- [x] `tools/push.py` with dry-run, incremental skip, retries and summary.
- [x] Tests for validation, idempotency, updates, limits, delete and restart.
- [x] Ingest the six real issues from `magazines/` and reconcile counts and page
      ranges — 93 stories, 298 spreads, no mismatches between images and
      `spread_pages`.
- [x] Exercise a metadata correction and an unchanged retry without a redeploy.

### Tests

| Test | Expected | Actual | Result |
|---|---|---|---|
| First issue push | 4 added | `4 added, 0 failed` | PASS |
| Identical push | No writes | `4 unchanged`, rows unchanged | PASS |
| Metadata update | Same id, revision +1 | revision 2, title/keywords updated | PASS |
| Image replacement | Same spread id, new bytes | revision 2, delivered bytes match | PASS |
| Invalid uploads | 422, no record | 422 for id, AVIF, files, order, keywords | PASS |
| Oversized image/story/request | 413 | 413 in all three | PASS |
| Wrong/missing token, query token | 401 | 401 | PASS |
| Token as browser session | Cannot open pages | 303 to `/login` | PASS |
| Delete + restore | Tombstone, then same id back | `deleted`, `already_deleted`, revision 3 | PASS |
| Real magazine ingestion | Counts match sources | Not run | NOT VERIFIED |

### Gate outcome: PASS

The six real issues imported cleanly through `tools/import_magazines.py`, which
validated every folder before upload: 93 added, 0 failed, 298 spreads, 6,044
keyword rows. Re-importing is idempotent by content hash.

---

## M2 — UI design and interaction specification

Status: Implemented; owner visual approval not given

### Tasks

- [x] Design tokens, typography, components and states — `DESIGN_SYSTEM.md`,
      `app/static/css/app.css`.
- [x] Explore, story details, My Library, save dialog, viewer, empty/error states.
- [x] Responsive rules at 60rem and 42rem; light/dark themes; reduced motion.
- [x] Accessibility rules: focus, skip link, alt text, native dialogs, keyboard
      viewer, `aria-current` and labelled icon controls.
- [x] Resolve planned defaults: collection export covers direct contents only;
      deleting a collection deletes its subtree after confirmation; gallery
      defaults to comfortable density with 40 cards per page.

### Gate outcome: NOT VERIFIED (owner approval)

The design system is implemented and documented, but no owner sign-off was sought
before implementation because the owner asked for the finished application.

---

## M3 — Web shell, Explore and Story Details

Status: Implemented and exercised in the browser

### Tasks

- [x] Login/logout, protected shell, navigation, theme toggle.
- [x] Masonry gallery: first spread only, measured dimensions, lazy loading,
      spread count, save action, no source caption.
- [x] Density control, shuffle, server-rendered first page plus infinite scroll.
- [x] Story details: metadata, clickable keywords, ordered spreads, viewer with
      zoom and keyboard navigation, per-spread and whole-story ZIP downloads.
- [x] Explore search/filter hooks wired to the real API (search from M4).
- [x] Loading, empty, no-match and error states; URL state restoration.

### Tests

| Test | Expected | Actual | Result |
|---|---|---|---|
| Explore renders | Cards, no captions | 4 cards, no magazine/issue text | PASS |
| Story page | All spreads in order | 3 spreads, metadata, keywords | PASS |
| Image bytes | Byte-identical, private | SHA-256 matches, `no-store` | PASS |
| Browser pass (Chromium) | Pages and scripts work | 93-story gallery, live search, save dialog POST, viewer, library; no console errors; all images 200 | PASS |
| 390/768/1440 px layouts | Representative widths | Not systematically tested | NOT VERIFIED |

### Gate outcome: NOT VERIFIED (only one viewport exercised)

---

## M4 — Search, filters and Similar layouts

Status: Implemented; evaluation against real content pending

### Tasks

- [x] Normalisation, comma groups, quoted phrases, known multi-word keywords,
      synonyms, exact/partial scoring, metadata signals.
- [x] Whole-library ranking including zero-score stories, deterministic
      tie-breaking by coverage, score and seeded hash.
- [x] Stable unqueried browse, shuffle seed, magazine/issue filters independent of
      ranking, consistent pagination.
- [x] Search UI with stale-request protection (reset cancels further appends),
      no-match notice and URL state.
- [x] Similar layouts from weighted Jaccard design overlap, current story
      excluded, explicit no-close-matches state.
- [x] Deterministic fixtures: exact, synonym, partial, false substring, zero
      matches, ties, empty input, filter scope, similarity exclusion.

### Tests

| Test | Expected | Actual | Result |
|---|---|---|---|
| Ranking | Keyword matches first, all stories kept | 3.0 design matches first, zero-score last | PASS |
| Synonyms | `monochrome` ≡ `black and white` | exact match | PASS |
| Substring safety | `art` does not match `party` | no match | PASS |
| Pagination | Stable, disjoint | same ids per seed, disjoint pages | PASS |
| Filters | Independent and combinable | magazine, issue, both | PASS |
| Similar | Excludes self and unrelated | correct | PASS |
| 12 real design queries reviewed | Owner accepts usefulness | Not run — no real content | NOT VERIFIED |

### Gate outcome: NOT VERIFIED (needs real-data evaluation)

---

## M5 — My Library and collections

Status: Implemented and verified locally

### Tasks

- [x] Collection create/rename/delete with nesting, sibling name uniqueness and
      depth limit; delete removes the confirmed subtree only.
- [x] Idempotent save/remove for whole stories and individual spreads, from
      Explore, story details and Similar layouts through one shared dialog.
- [x] Save dialog lists destinations, shows membership and creates collections
      inline.
- [x] Automatic covers (up to four), item counts, nested navigation, breadcrumbs.
- [x] Move/copy between collections, manual reorder (up/down), collection-scoped
      search using the shared ranking engine.
- [x] ZIP export with manifest and missing-entry reporting; whole-story ZIP
      download.
- [x] Missing-source placeholder with Remove, never substituted content.
- [x] Persistence across restart (database and images in `DATA_DIR`).

### Tests

| Test | Expected | Actual | Result |
|---|---|---|---|
| Save twice | One reference | `created: false`, same item id | PASS |
| Story + spread | Distinct references | two items, correct images | PASS |
| Nested + duplicate names | Nesting allowed, duplicates rejected | 409 for duplicates | PASS |
| Reorder | Persisted order | reversed order returned | PASS |
| Move / copy | Moved once, copy skips duplicates | correct counts | PASS |
| Delete subtree | Confirmation required, sources kept | 409 then delete; story still opens | PASS |
| Removed source spread | Visible missing, removable | placeholder + `missing: true` | PASS |
| Export ZIP | Images + manifest | 2 items, 2 images, manifest | PASS |
| Restart | Collections persist | Verified via restart and restore | PASS |

### Gate outcome: PASS locally (synthetic content)

---

## M6 — Security, maintenance and backup/restore

Status: Implemented; security review partially verified

### Tasks

- [x] Access control on pages, images, JSON API and exports; separate ingestion
      token that cannot open pages or call the browser API.
- [x] CSRF on form posts and JSON mutations; secure cookie flags by environment;
      private `no-store` on authenticated responses.
- [x] Validation of ids, filenames, image structure and dimensions, ordering,
      file sets, sizes and pixel limits; no client filename on disk.
- [x] Backup tool: SQLite online backup, referenced images, manifest, checksums.
- [x] Restore tool: refuses non-empty targets, verifies manifest, schema version,
      row counts and every image checksum.
- [x] Documented maintenance, restore and credential variables.
- [ ] Rate limiting for authentication, and a full adversarial audit including
      concurrent uploads and XSS payloads — partially covered by tests, not
      audited; no rate limiter is implemented.

### Tests

| Test | Expected | Actual | Result |
|---|---|---|---|
| Backup live data | Consistent copy | 4 stories, 7 spreads, 7 images, schema 1 | PASS |
| Restore into empty dir | Verified copy | counts and checksums match; app opens restored library | PASS |
| Restore tampered image | Refused | checksum error | PASS |
| Restore non-empty / no confirm | Refused | error | PASS |
| Backup inside DATA_DIR | Refused | error | PASS |
| Unauthenticated mutations | Refused | 401/403 | PASS |
| Rate limiting | Implemented | Not implemented | NOT VERIFIED |

### Gate outcome: PARTIAL — backup/restore verified; rate limiting and a full
security audit remain.

---

## M7 — Release validation

Status: Local release complete; hosted release deferred

### Tasks

- [x] Complete application runs locally with production-shaped configuration
      (`APP_ENV=development`, explicit secrets, `DATA_DIR`).
- [x] End-to-end regression over ingestion, Explore, search, filters, story
      viewer, downloads, collections, save/move/copy/reorder, export and
      backup/restore — automated tests plus a live browser pass.
- [ ] Deploy to Altare, push all prepared magazines, measure cold/warm searches
      and first gallery paint, verify a production redeploy — deferred with M0.
- [x] Finalise README, API, DATA_SCHEMA, DESIGN_SYSTEM, DEPLOY and PROGRESS.
- [x] Record known limitations and the tested environment (Python 3.14.5,
      Chromium via the local preview, SQLite).

### Gate outcome: NOT VERIFIED (hosted release)

---

## Known issues and limitations

1. **Ranking is untested against human judgement.** The six real issues are
   imported and search returns sensible ordering, but nobody has reviewed the top
   results for representative queries (the plan's 12-query evaluation).
   `source` keywords now weight like metadata rather than as design keywords.
2. **Sign-in is off by default.** This is the owner's explicit choice for the
   local phase. Anyone who can reach port 8765 can read and edit collections;
   `AUTH_ENABLED=1` restores the tested password mode.
3. **Hosting is unverified.** No Altare deployment, restart or redeploy has been
   performed; the app-folder persistence question is still open.
3. **Rate limiting is absent.** Password attempts have no throttle. Caddy/host
   level protection or an application limiter is still required for production.
4. **Performance is unmeasured.** Gallery cards load the full first spread; no
   thumbnails, no measured load times or byte counts.
5. **Masonry order** flows down CSS columns rather than strictly left-to-right.
6. **One viewport tested.** The responsive rules exist but were not checked at
   390/768/1440 px, with touch hardware or with a screen reader.
7. **Concurrent uploads** are serialised by SQLite; the last writer wins and there
   is no `If-Match` conflict response.
8. **Unreferenced images** (failed or superseded uploads) accumulate in
   `media/assets`; they are content-addressed and reused by retries. Reclaiming
   them is manual.
9. **Viewer zoom** scales within a scrollable stage; no pan gesture.
10. **`DATA_DIR` is inside the code directory locally.** Intentional for the local
    run; the app warns and shows a banner.

## Decisions requiring owner approval

1. Approve or revise the implemented visual design (`DESIGN_SYSTEM.md`).
2. Supply one real processed story folder, then confirm the canonical schema and
   the 1200px/q60 visual target.
3. Confirm ingestion limits after the first real magazine (8 MiB/image, 64 MiB/
   story, 200 spreads, 40M pixels).
4. Approve collection export scope (direct contents), subtree deletion and gallery
   defaults.
5. Decide the production path for authentication rate limiting and image
   housekeeping before the hosted release.

## Reproduction / run commands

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

.venv/Scripts/python tools/backup.py --data-dir ./data --output ./backups/check
.venv/Scripts/python tools/restore.py --backup ./backups/check --data-dir ./restore-check --confirm
```

`data/` and `backups/` are ignored by Git. The demo issue under `data/demo-issue`
is generated locally and is not repository content.

## Real library import and passwordless mode (26 November 2026)

### Import

```text
source: magazines/ — 6 issues, 3 magazines (British GQ, Dwell, Wired UK)
        93 stories, 298 JPEG spreads (2000 px wide), 139.6 MB
precheck: 0 folders with image/spread_pages mismatch, 0 duplicate titles
dry run: payload ids, spread order and page ranges correct
import: 93 added, 0 updated, 0 unchanged, 0 failed, 298 spreads
stored: 140 MB in data/media, 1.2 MB library.sqlite3, 6,044 keyword rows
demo rows remaining: 0 · data/demo-issue deleted · backups/ deleted
```

### Verification against the real library

```text
GET / 200 without sign-in: 93 stories · 298 spreads · 3 magazines, 6 issues
api/items total 93 · page of 40 cards · image/jpeg, 942,852 bytes delivered
"black and white" → 93 ranked, design-exact matches score 3.0
"monochrome", "oversized serif", "minimal" → same ranking shape
browser: gallery, live search, all images 200, no console errors
full pytest suite: 138 passed (auth mode, open mode, JPEG ingestion, importer)
```

### Auth change

- `AUTH_ENABLED` defaults to off: pages, images and the browser API need no session.
- CSRF is still enforced for mutations through an anonymous session token.
- Ingestion without `INGEST_TOKEN` is accepted from loopback only; the importer used
  that path.
- With `AUTH_ENABLED=1`, the previous password, session and token behaviour returns
  unchanged and remains covered by the existing tests.

## UI redesign and story page order (26 November 2026)

Owner direction: the interface looked basic and unpolished; `style-DESIGN.md`
(a Pinterest-derived token extraction) was supplied as the target. The owner also
specified the story page order: spreads first, then the two action buttons, then
collapsible Details and Tags, then Similar layouts.

### What changed

- `app/static/css/app.css` rewritten on new tokens: warm canvas `#fef8f9`, white
  surfaces, ink `#1c1012`, a single red accent `#e60023`, pill controls, 16px cards
  and panels, one soft shadow, dark band footer, system-sans hierarchy. Dark theme
  re-mapped to black surfaces with the pale-pink accent; its supplied canvas
  `#757570` was darkened to `#161314` for body-text contrast.
- `app/templates/story.html`: breadcrumb → spreads → **Save story** / **Download
  all spreads (ZIP)** → `Details` disclosure (title, magazine · issue · section,
  summary, byline) → `Tags` disclosure (keyword chips by category) → Similar
  layouts. Both panels are native `<details>` and closed by default.
- Explore gained an eyebrow line and a shorter search placeholder.
- `DESIGN_SYSTEM.md` updated to the new tokens, components and story-page order.

### Verification

```text
pytest -q: 138 passed, 1 third-party StarletteDeprecationWarning
story DOM order: breadcrumb, spreads, story-actions, panel, panel, similar
panels: "Details Wired UK · June 2021 · Features", "Tags 70 keywords"
1280px viewport: main 1140px, search 4 columns, gallery 3 columns, no x-overflow
preview (540px, light + dark): spreads, captions, pills, panels, footer render
```

Not verified: desktop screenshots (the preview panel captures at its docked
width), 390/768/1440 px breakpoints, screen reader and contrast measurement.

### Follow-up: square spreads, full-width layout, larger controls (26 Nov 2026)

Owner follow-up on the first pass:

1. Spread images lost their rounded corners (`.spread-open` radius 0, viewer
   image radius removed) — the radius was clipping the page edges.
2. The main wrapper is no longer capped at 1140px; `--gutter` supplies 100px side
   padding (2rem ≤80rem, 1rem ≤42rem) and the header and footer use the same
   gutter so all three align.
3. Buttons and fields grew: `.button` 3.4rem/1.02rem/weight 700 (small 2.6rem),
   `input`/`select` 3.4rem/1.05rem, icon buttons 3rem, segmented control and nav
   pills enlarged to match.

```text
pytest -q: 138 passed, 1 third-party StarletteDeprecationWarning
served CSS: --gutter 100px, spread radius 0, button min-height 3.4rem
story page GET /item/wired-uk_2021-06_story_21: 200
```

Not verified: the 100px gutter at 1440+ px was measured from CSS, not seen in a
screenshot; card-overlay buttons and the ≤42rem layout were not re-checked.

## AVIF library (26 November 2026)

The owner converted every spread to AVIF (1500px wide) and declared it the format
from now on; `magazines/` was replaced, so the six issues were re-imported over
the existing story ids. No code change was needed in the ingestion path — AVIF was
already accepted end to end — only the importer and README wording changed.

```text
source: magazines/ — 6 issues, 93 story folders, 298 AVIF spreads, 65 MB
validation: 298/298 pass AVIF sniffing (ftyp brand) and Pillow 13 decode,
            largest file 595,575 bytes (limits: 8 MiB, 40M pixels)
dry run: 93 payloads, 298 spreads, 0 page-count mismatches, 0 failures
import: 93 updated, 0 added, 0 failed, revision 2 on every story
library: 93 stories · 298 active spreads · 3 magazines · 6 issues
storage: 298/298 active storage keys end .avif (0 .jpg)
prune: 297 unreferenced .jpg deleted, 0 referenced keys missing; assets 594 → 297 files
GET /files/wired-uk_2021-06_story_21/spread_01 → 200, image/avif, 290,867 bytes,
    Cache-Control: private, no-store; recorded size 1500×1020
story page: 4 spreads, all images decoded 1500×1020 in Chromium
Explore: 40 cards, first images decoded 1500 px, search "black and white" → 93
pytest -q after prune: 138 passed, 1 third-party StarletteDeprecationWarning
```

The 297 replaced JPEG assets (145.9 MB) that no spread referenced were deleted on
the owner's instruction ("we only keep avif"); the prune was cross-checked against
`spreads.storage_key` first — 297 referenced keys, 0 missing on disk, 297
unreferenced files, all `.jpg` — leaving 297 AVIF files and 64 empty shard folders
removed. `data/media` went from 203 MB to 64 MB. `magazines/wired-uk_2021-03/
story_04_lets-get-real-about-deepfakes/compression_test/` holds seven comparison
AVIFs in a subfolder; the importer reads only a story folder's top-level images, so
they are ignored.

Not verified: AVIF delivery over a hosted deployment (still deferred with M0),
Safari/Firefox decoding, and collection references to spreads (save/move/export)
were not re-tested after the revision bump.

## Live verification (earlier demo library, same server)

```text
login 303 · explore 200, 4 cards · search "black and white": 4 stories, top scores 3.0
story page: 3 spreads in order · similar: 1 related story · library 200
collection create 201 · save story 201 · save spread 201 · CSRF-less POST 403
export ZIP 200, 6493 bytes: 2 images + manifest.json
backup: 4 stories, 7 spreads, 7 images · restore: counts and checksums verified
```

## Hosted deployment attempt (27 November 2026)

Altare hosting was reachable again, so the local build was pushed and deployed
from `ionut442/editorial-design-library@main` with the `altr` CLI (0.8.1). The
app now starts on the host. It is **not reachable**: the app's only port was
provisioned on a private address, so no domain can be attached to it.

```text
push: b7f5b1d..d5793ad (4 local commits + the design pass), data/ and magazines/ excluded
altr deploy: build ok, pip install from requirements.txt ok, "Live: d5793ad"
startup log: Application startup complete; uvicorn on 0.0.0.0:$PORT
variables: AUTH_ENABLED, SECURE_COOKIES, SESSION_SECRET, INGEST_TOKEN,
           APP_PASSWORD_HASH set from a git-ignored .env.production; APP_ENV is
           reserved by the host and rejected
port: allocation 68179 = 172.31.21.124:26382 (private, ipAlias null)
node: se-sto01.tryaltare.ai, public: true; http to the node port times out
domain add (API + CLI, kind https and a): 422 "This port has no public address"
port slots: limit 1, included 0, purchased 0 — a second port needs a bought slot
power restart: allocation unchanged (still private)
persistence: verified — deploying d03a47c replaced the code (app/ and
             requirements.txt mtimes moved to 03:51) while data/ was untouched:
             library.sqlite3 and the probe file kept their mtimes and content
```

The app therefore runs but cannot be opened in a browser yet; nothing has been
imported to the host, and the login flow has not been exercised there. Next step
is on the host side: give the app a public port (Network → ports) or recreate the
app, then import with `tools/import_magazines.py --url <address>`.

## Second library import — 35 new issue folders (28 November 2026)

The owner added more processed issues in `magazines/28 nov` and asked for them to
be taken out of that folder and added to the app's database.

### Source check

```text
35 issue folders · 33 populated · 515 story folders · 1,561 AVIF spreads
2 empty folders: mens-health-uk_2026-11, new-scientist-usa_2026-11-21 (no story.json)
0 folders missing story.json, 0 without images, 0 image/spread_pages mismatches,
0 unknown files, every story has magazine/issue/title
```

The two empty folders were left where they are (`magazines/28 nov/`) and not
imported; nothing was deleted. The 33 populated folders were moved with `mv` into
`magazines/<issue>/`. Folder names are unchanged, so story ids stay
`<issue-folder>_story_<n>` and no existing id was affected (the second set is
2026-era and does not share a folder name with the six 2021–19 issues).

### Import

The app was already running on `127.0.0.1:8765` against `data/`; no restart or
code change was needed.

```text
dry run: 608 payloads, 1,859 spreads, 0 failed
import:  515 added, 0 updated, 93 unchanged, 0 failed, 1,859 spreads (exit 0)
db after: 608 stories · 1,859 spreads · 39 issues · 29 magazines · 39,695 keyword rows
```

The 93 older stories were re-posted and came back `unchanged` by content hash,
which also re-confirms idempotency.

### Verification

| Check | Expected | Actual | Result |
|---|---|---|---|
| Story folders vs rows | 608 = 608 | 608 — 608 | PASS |
| Spreads per story | Match every source folder | 0 mismatches over 608 stories | PASS |
| Referenced images on disk | None missing | 1,859 active keys, 0 missing | PASS |
| Page ranges recorded | All spreads | 1,859 of 1,859 | PASS |
| Media files | Content-addressed, deduped | 1,770 AVIF for 1,859 referenced keys | PASS |
| Image delivery | 200 AVIF, private | `elle-canada_2026-10_story_01/spread_01` → 200 `image/avif` 282,020 B, `private, no-store` | PASS |
| App after import | Serves new content | `/` 200, `/api/items?limit=1` 200, `/health` 200 | PASS |
| Browser pass | Cards render | Not run after this import | NOT VERIFIED |

Not verified: nothing was opened in a browser after this import, so the new cards
were not seen; `pytest` was not rerun because no application code changed.

### Source metadata observations (no action taken)

- `gq-uk_2026-10` carries `"magazine": "British GQ"`, so it joins the British GQ
  row (4 issues) rather than a separate GQ UK row.
- `fhm-uk_2026-10` and `fhm-us_2026-10` carry `"FHM UK"` / `"FHM US"` while
  `fhm-usa_2026-11` carries `"FHM USA"`, so FHM US and FHM USA are two magazine
  rows. Normalising them is a product decision, not done here.
- Four 2026 issue pairs overlap in content by title (e.g. FHM Australia 2026-10 and
  FHM New Zealand 2026-10), which is expected from the shared source features.

`magazines/28 nov/` now holds only the two empty issue folders.

---

## Third library import — `magazines/NEW` drop (28 November 2026)

From now on the owner drops new issues in `magazines/NEW/`; they are moved out to
`magazines/` and imported from there, so the importer continues to read a single
tree and story ids stay `<issue-folder>_story_<n>`.

### Source

`magazines/NEW/` held 23 issue folders: 17 complete, 4 with spreads but no
`story.json`, 2 empty. No folder name collided with the 39 existing issues, so
nothing was overwritten and no id changed.

- Complete, moved to `magazines/` and imported (17 issues, 256 stories, 771
  spreads): `esquire-uk_2024-winter`, `tie-the-knot-scotland_2026-12_2027-01`,
  `wired-usa_2023-12_2024-01`, `wired-usa_2024-03-04`, `wired-usa_2024-05-06`,
  `wired-usa_2024-07-08`, `wired-usa_2024-11-12`, `wired-usa_2025-01-02`,
  `wired-usa_2025-03-04`, `wired-usa_2025-05-06`, `wired-usa_2025-07-08`,
  `womens-health-uk_2022-09`, `womens-health-uk_2024-03`,
  `womens-health-uk_2025-05`, `womens-health-uk_2025-06`,
  `womens-health-usa_2023-04`, `womens-health-usa_2025-fall`.
- Left in `magazines/NEW/` because their pipeline run did not finish:
  - `wired-usa_2024-09-10` (13 stories, 43 spreads), `wired-usa_2025-09-10`
    (13 stories, 40 spreads), `wired-usa_2025-11-12` (11 stories, 39 spreads),
    `womens-health-uk_2025-04` (14 stories, 45 spreads) — every story folder has
    AVIF spreads but no `story.json`. `_work/stories_plan.json` has title,
    section, byline and pages, but no magazine, issue, keywords or
    `spread_pages`, so importing them would mean inventing metadata. Nothing was
    built to convert those plans; re-run the pipeline's finalise step instead.
  - `mens-health-uk_2026-11`, `new-scientist-usa_2026-11-21` — still empty.

### Import

The app was already running on `127.0.0.1:8765` against `data/`; no restart or
code change was needed. `tools/import_magazines.py` was used unchanged.

```text
dry run:  864 payloads, 2,630 spreads, 0 failed
import:   the whole-tree run exceeded the 295 s command cap after 515 of 864
          payloads (49 new stories committed); it was restarted and completed:
          207 added, 0 updated, 657 unchanged, 0 failed, 2,630 spreads (exit 0)
db after: 864 stories · 2,630 spreads · 56 issues · 31 magazines · 55,193 keyword rows
```

The 49 rows from the interrupted run came back `unchanged` on the restart, which
again demonstrates idempotency by content hash.

### Verification

| Check | Expected | Actual | Result |
|---|---|---|---|
| Story folders vs rows | 864 = 864 | 256 new source stories, 256 rows present, 0 missing | PASS |
| Spreads per story | Match every source folder | 0 mismatches over the 256 new stories (771 spreads) | PASS |
| Referenced images on disk | None missing | 2,630 active keys, 0 missing | PASS |
| Page ranges recorded | All spreads | 2,630 of 2,630 | PASS |
| Media files | Content-addressed, deduped | 2,535 AVIF for 2,630 referenced keys | PASS |
| Image delivery | 200 AVIF, private | `womens-health-usa_2025-fall_story_01/spread_01` → 200 `image/avif` 136,559 B; `tie-the-knot-scotland_2026-12_2027-01_story_01/spread_01` → 200 | PASS |
| App after import | Serves new content | `/` 200, `/api/items?limit=1` 200, `/health` 200 | PASS |
| Browser pass | Cards render | Not run after this import | NOT VERIFIED |

Not verified: nothing was opened in a browser after this import, so the new
cards were not seen; `pytest` was not rerun because no application code changed.

### Source metadata observations (no action taken)

- New magazine rows appeared for `Tie the Knot Scotland` and `Wired USA`,
  taking the library from 29 to 31 magazines.
- `womens-health-uk_2022-09` and `womens-health-uk_2024-03` are older issues of a
  magazine that previously only had 2026 issues; they sit in the same row, so
  the issue list for Women's Health UK is now non-contiguous by year. Expected.
- The 2022–2025 Wired USA issues imported here are US editions; the six older
  `wired-uk_2021-*` issues remain a separate magazine row.

### Follow-up — the four unfinished issues imported from their plans (same day)

The owner chose, when asked, to import the four issues whose pipeline run stopped
before writing `story.json`, using derived metadata, and to delete the two empty
placeholder folders. Both were done.

`story.json` was rebuilt for all 51 stories from `<issue>/_work/stories_plan.json`:

- `magazine` / `issue` from the issue folder, using the labels the library already
  uses (`Wired USA` · September / October 2024 · September / October 2025 ·
  November / December 2025; `Women's Health UK` · April 2025).
- `title`, `section`, `byline`, `pages`, `confidence` copied from the plan.
- `spread_pages` derived as facing pairs (left-hand page rounded down, e.g.
  `[49,50,51]` → `[[48,49],[50,51]]`), which reproduces the pipeline's own output
  exactly for already-imported issues. The rule yields the exact number of
  spreads on disk for 51 of 51 stories, so no page range was guessed.
- `summary` and **`keywords` are empty** — they were never produced for these
  issues, so these 51 stories are not reachable through keyword search. This is
  the cost of importing them now instead of re-running finalise.
- Each written `story.json` carries `"derived_from": "_work/stories_plan.json
  (finalise step not run)"` so its provenance survives.
- Every plan entry was cross-checked against its folder name (51/51 matched)
  before anything was written.

```text
import: 13 + 13 + 11 + 14 added, 0 updated, 0 failed, 167 spreads (4 runs, exit 0 each)
db after: 915 stories · 2,797 spreads · 60 issues · 31 magazines · 55,193 keyword rows
```

| Check | Expected | Actual | Result |
|---|---|---|---|
| Story folders vs rows | 51 = 51 | 51 rows, 0 missing | PASS |
| Spreads per story | Match every folder | 0 mismatches over 167 spreads | PASS |
| Page ranges recorded | All 51 stories | 0 stories with a spread lacking pages | PASS |
| Referenced images on disk | None missing | 2,797 active keys, 0 missing | PASS |
| Image delivery | 200 AVIF | 3 sampled stories → 200 `image/avif` (204,424 / 122,757 / 224,246 B) | PASS |
| App after import | Serves new content | `/api/items` 200, `?q=wired` 200 | PASS |
| Summaries | Present | Absent for 51 of 51 — by design, see above | ACCEPTED |
| Browser pass | Cards render | Not run | NOT VERIFIED |

`magazines/NEW/` is now empty and remains the drop point for future issues.

Not verified: the site was not opened in a browser after this import, so those
cards and the blank summaries are unviewed in the UI; `pytest` was not rerun
because no application code changed.

---

## Explore card-size slider (29 November 2026)

Owner: the S / M / L density buttons "are almost not different"; replace them with a
− / + slider covering roughly 100px to 1500px per card, still responsive, so a
small size packs many cards per row and a large size drops to one.

### Cause of the flat S/M/L

`.gallery { columns: 3 var(--card-min) }` set **both** a column count and a column
width. With a count present the browser treats it as the maximum, so the gallery
stayed at three columns whatever the density was; only the column width moved
(11rem / 17rem / 24rem), which is why the three settings looked alike.

### What changed

- `app/templates/explore.html`: the `segmented` group is replaced by a
  `.size-control` — `−` button, `<input type="range" min="100" max="1500"
  step="25" value="275">`, a live `NNN px` readout, `+` button. The gallery
  element no longer carries `data-density`.
- `app/static/js/explore.js`: `setDensity()` is replaced by `setCardSize()`. It
  sets an inline `--card-size` on the gallery, updates the slider, readout and
  `aria-valuetext`, clamps to 100–1500 in 25px steps and stores the value as
  `localStorage["edl-card-size"]`. The − / + buttons move 100px per click.
- `app/static/css/app.css`: `.gallery` now uses `--card-size` (default 275px) with
  `columns: var(--card-size)` and **no** column-count cap, so the column count
  follows the width. The gap scales with the card (`clamp(6px, 7% of the size,
  24px)`) and card margins follow the same gap. The `@media (max-width: 42rem)`
  one-column lock is removed (the slider governs at every width); the slider
  shortens and the px readout hides there. A `@container (max-width: 200px)` rule
  hides the spread-count badge and shrinks the Save button once cards get tiny.
  `--card-min` and the `.segmented` styles are deleted.
- `app/templates/story.html`: the unused `data-density` attribute on the Similar
  layouts gallery is gone.
- `README.md`, `API.md`, `DESIGN_SYSTEM.md`: density wording replaced by the card
  size slider and the new `--card-size` / `edl-card-size` rules.

### Verification

`pytest -q`: 138 passed, 1 third-party StarletteDeprecationWarning.

Served page and assets after the change (no restart needed): the toolbar renders
`data-size-step="-100"`, the range with `min 100 / max 1500`, the readout and
`data-size-step="100"`; the served CSS has `columns: var(--card-size)` and the
container query; the served JS has `setCardSize` and `edl-card-size`.

Measured in Chromium through the local preview (fresh, cache-free tab):

| Check | Expected | Actual | Result |
|---|---|---|---|
| 100px at 1440 viewport | Many per row | 11 cards per row, card 106px, gap 7px | PASS |
| 275px at 1440 viewport | A few per row | 4 cards per row, card 291px, gap 19.25px | PASS |
| 1500px at 1440 viewport | One per row | 1 card per row, card 1223px (full width), gap 24px | PASS |
| Readout | Follows the slider | `100 px` / `275 px` / `1500 px` | PASS |
| − / + buttons | 100px steps, clamped | `+` from 1480 → 1500; at 100 `−` stays 100 | PASS |
| Persistence | Survives reload | `localStorage["edl-card-size"]` = last value | PASS |
| Tiny cards | Overlay still usable | badge `display: none`, Save 26px tall, inside the card | PASS |
| 390px viewport | Still responsive | 100px → 3 per row (109px), 275px → 1 per row, no horizontal overflow | PASS |
| Horizontal overflow at 1440 | None | none | PASS |
| Full suite | All pass | 138 passed | PASS |

Not verified: no screenshot was taken, so the slider's visual styling (its own
track/thumb against the pill background) was measured through computed styles and
geometry only, and the appearance at intermediate sizes is unviewed. Container
queries were exercised in Chromium only; Firefox and Safari are untested. A stale
`edl-density` key may remain in `localStorage` from the old control; it is ignored
and not cleaned up. The toolbar was not checked in dark theme.

---

## Interface size control (29 November 2026)

Owner: next to the theme toggle, a − / + control that enlarges the whole UI
proportionally — fonts, padding, buttons, fields, tags — from the current size up
to much larger.

### Approach

CSS `zoom` was tried first and rejected with evidence: on a 1440px window at
`zoom: 2` the media queries still reported the unzoomed viewport (`(max-width:
80rem)` stayed false), so the responsive rules never engaged while the layout
width halved around a fixed 100px gutter — the page lost usable width instead of
scaling. Instead the **root font size** is scaled (`font-size: calc(16px *
var(--ui-scale, 1))`) and the few pixel-based layout tokens were converted to rem,
so every size driven by rem grows together and the layout reflows normally.

- `--ui-scale` runs from 1 to 2.5 in 0.25 steps (100%–250%), set by
  `app/static/js/ui-scale.js` from the header's `− 100% +` control, stored in
  `localStorage["edl-ui-scale"]`, applied by an inline head script before first
  paint (no flash), and clamped with the buttons disabled at either end.
- Converted for scaling: `--radius-sm`/`--radius`/`--radius-lg` (10/16/22px →
  0.625/1/1.375rem), `--gutter` (100px → 6.25rem), the gallery `--card-size`
  default (275px → 17.1875rem) and card gap (6/24px → 0.375/1.5rem), the
  small-card container threshold (200px → 12.5rem), and `body { font-size: 16px }`
  → `1rem`. `explore.js` now writes the card size in rem so cards scale too.
- `.site-header` gained `flex-wrap: wrap`; `.site-main` became a container and the
  search bar reflows through `@container` rules at 60rem/42rem. Container queries
  resolve rem against the root size, so they fire when the type is large relative
  to the window — media queries cannot, since they always resolve at 16px.
- `base.html`: the control sits left of the theme toggle in `.header-actions`;
  `.ui-zoom` styles were added beside `.icon-button`.

### Verification

`pytest -q`: 138 passed, 1 third-party StarletteDeprecationWarning.

Measured in Chromium on a fresh cache-free tab at a 1440×900 viewport (scale set
through the real buttons):

| Check | Expected | Actual | Result |
|---|---|---|---|
| 100% (default) | Layout exactly as before | root 16px, header 80px, search bar 4 columns, card 291px | PASS |
| 150% | Everything 1.5× | root 24px, card 547px, submit button 54→82px, badge 11.2→16.8px | PASS |
| Tag chips at 150% | Chip type and padding grow | 12.8→19.2px font, 30→44px tall, padding 4.8/12.5 → 7.2/18.7px | PASS |
| 200% | Still fits the window | root 32px, search bar 1 column, no horizontal overflow | PASS |
| 250% (max) | Clamped, still fits | root 40px, `+` disabled, no overflow | PASS |
| 100% (min) | Clamped | `−` disabled, root back to 16px | PASS |
| Reload / other pages | Value kept | 150% survived reload and the story page; 100% back after three `−` | PASS |
| Library page | Scales without overflow | no overflow at 1 / 1.5 / 2 / 2.5 | PASS |
| 390px viewport | Control reachable, no overflow | no overflow at 1 / 1.5 / 2; control inside the header | PASS |
| Console | No errors | none | PASS |

At 250% the header wraps to three rows (368px tall at 1440px, 332px at 200% on a
390px window) because the three header groups no longer share a line.

Not verified: no screenshot was taken, so the control's appearance and how the
wrapped header looks at 200–250% were judged by geometry (heights, widths,
overflow) and not by eye. Firefox and Safari were not tested, and they resolve
container queries and rem root sizes independently. The full-screen viewer,
dialogs and the collection save flow were not re-checked at large sizes. The
sticky header taking up a large share of a phone viewport at 200%+ is a known
trade-off, not fixed here.

---

## Hosted on Cloady — 29 November 2026

The owner deployed the repository to Cloady (`cloady.com`, app
`editorial-design-library`, workspace `daniel-mcleland`, region `eu1`) and asked
for the library to be pushed there with images only. The app built and served, but
it was empty, publicly readable, and had no persistent storage.

### What was wrong

| Symptom | Cause |
|---|---|
| Empty Explore page | A brand-new database; nothing had been imported |
| No sign-in | The app had 0 environment variables, so `AUTH_ENABLED` was unset |
| `Settings → Volumes: 0 — set at creation` | The app was created without a volume; Cloady fixes volumes at creation except for GitHub apps with a compose file |
| Container refused to start after the compose file landed | `APP_ENV=production` needs `SESSION_SECRET`; the dashboard variables never reached the service through `env_file` |

### What changed in the repository

- `Dockerfile`: `python:3.13-slim`, `requirements.txt`, uvicorn on `0.0.0.0:3000`
  with proxy headers (same command as `Procfile`).
- `docker-compose.yml`: one service, public port 3000, the `library` volume at
  `/data`, `DATA_DIR=/data`, `APP_ENV=production`, and each dashboard variable
  passed as `"${NAME}"`.
- `.dockerignore`: user data, magazines, `.venv`, tests and `.env*` stay out of the
  image.
- Commits: `4e78e7c` (container + volume), `76ec59b` (variables in `environment`).

### Verification

```text
build      "cloady: building Dockerfile — railpack skipped", image pushed, deploy DEPLOYED
volume     Settings → Volumes: library · 2 GB · /data · app (was 0 at creation)
health     {"status":"ok","version":"0.2.0"}
gate       / → 303 /login · /login 200 · /api/items 401 · /api/stories 401
import     772 added, 161 unchanged, 0 failed; 915 stories, 2,797 spreads on the host
disk       /data = 549 MB · 2,702 media files · 0 PDFs
database   stories 915 · spreads 2,797 (identical to the local library)
```

The import ran through the ingestion API in three parallel workers, so some
issues were uploaded twice; the server answered `unchanged` and stored them once.
Re-running the importer is therefore safe.

Not verified: signing in with the real password (the password belongs to the
owner), image delivery through an authenticated session, the browser UI on the
host, and backup/restore on the host. Nothing was screenshotted.

## Sign-in removed — 30 November 2026

At the owner's request the hosted library no longer has a password gate.

- `docker-compose.yml`: `AUTH_ENABLED` hard-coded to `"0"`; the Cloady dashboard
  variable `AUTH_ENABLED` was also set to `0` (the dashboard value is what the
  container receives, so both are needed for clarity).
- Deployment `b68a9ff` rebuilt and replaced the container; the earlier
  `AUTH_ENABLED=0` change only took effect on a new deploy, not a restart.

### Verification

```text
health     {"status":"ok","version":"0.2.0"}
root       / → 200 (gallery renders, 40 /files/ image tags, "sign-in disabled")
login      /login → 303 /
api        /api/items → 200 (was 401)
image      /files/wired-usa_2024-07-08_story_06/spread_01 → 200 · image/avif
```

The library content is unchanged: 915 stories, 2,797 spreads, images only.
Authentication can be restored by setting `AUTH_ENABLED` back to `1` in the
compose file and dashboard and redeploying.

## NEW magazine batch imported locally — 2 December 2026

Owner supplied 134 issue folders under `magazines/NEW/`; asked for them to be
moved into the library and added to the local database and app only (no deploy).

### What was done

- Prechecked every folder with the importer's own `canonical()`: 1,591 stories,
  5,525 spreads, no `spread_pages`/image mismatch, no duplicate derived ids, no
  id or issue-name collision with the 61 existing issues.
- `nyt-magazine_2026-10-25` and `texas-monthly_2026-09` are empty folders and were
  left in `magazines/NEW/`; nothing was deleted.
- Moved the 132 populated issues to `magazines/` (no copy, source folders intact).
- Snapshotted the database to `backups/library-before-new.sqlite3` before writing.
- Imported through the live API with `tools/import_magazines.py`. The import was
  interrupted once by a runner restart at roughly 2,335 stories; it was resumed by
  uploading only ids missing from the database (159 stories, all reported
  `unchanged` on the re-send, so no duplicate writes).

### Verification

```text
live stories        2506  (915 before + 1591 new)
live spreads        8322
tombstoned stories  0
magazines           54      issues 192
per-issue check     every issue folder's story ids present in the db — none missing
api /api/items      total 2506
api ?q=texas monthly ranked, score 2.5 top hit
/files/<new story>/spread_01   200 · image/avif (269,463 / 277,754 bytes)
/item/texas-monthly_2024-01_story_01   200
```

Not verified: no browser pass over the new magazines, no per-issue visual review,
and no hosted deployment — this change is local only, as requested.

## Stable explore order — 2 December 2026

Owner reported the gallery reshuffling on every refresh and on Back; only the
Shuffle button should change the order.

### What was done

- `app/routes/pages.py` (`explore`): seed precedence is now URL `seed` →
  `edl_explore_seed` cookie → a new random seed. The cookie is written whenever
  the resolved seed differs, so a reload or Back reuses the same ranking.
- `app/routes/pages.py` (`story_page`): similar layouts use a fixed per-story
  seed (`similar:<story_id>`) instead of a random one per load.
- `app/static/js/explore.js`: the initial seed is written into the URL with
  `replaceState`, and every seed change (search, filters, Shuffle) updates the
  cookie so a later visit to `/` keeps the same order.
- Added two integration tests: reload reuses the seed; an explicit `?seed=`
  is adopted and then reused.

### Verification

```text
pytest tests/integration/test_browse_api.py     9 passed
load / then /           data-seed b938c05df3cf0542 both times, card order identical
/?seed=chosen then /    data-seed "chosen" both times, order identical
different seed          card order differs (shuffle still re-ranks)
cookie                  edl_explore_seed=chosen after the explicit seed request
/item/<id> twice        data-seed similar:<id> both times
```

Not verified: no real-browser click-through of the Shuffle button or of browser
Back/forward (cookie jar and HTTP responses checked instead); the JS cookie and
`replaceState` path has not been exercised in a browser.

## Nodaroo free container — 3 December 2026

Owner asked to upload the whole app and the whole library to the container already
running at `free.nodaroo.com`.

### Host facts

```text
panel      panel.nodaroo.com (Pterodactyl), server "design-library"
uuid       66c51459-76b6-4a5d-ba9b-e1895684d635
runtime    Python 3.12 egg, /home/container, 6 GiB RAM, 200% CPU, 50 GiB disk
public     http://us5.nodaroo.fun:25886  (plain HTTP, no TLS, no reverse proxy)
start.py   APP_ENV=development, DATA_DIR=/home/container/data, INGEST_TOKEN,
           uvicorn app.main:app on 0.0.0.0:25886 with 4 workers
```

### What was done

- Confirmed the code on the host was `HEAD` of the public repository (every file
  under `app/static` matched `git show HEAD:` byte for byte), then applied the
  uncommitted stable-explore-order change to `app/routes/pages.py` and
  `app/static/js/explore.js` through the panel file API and restarted.
- Written `start.py` for the egg (environment defaults plus the ingestion token);
  the token is only on the host, never in the repository.
- Imported the library with `tools/import_magazines.py` through the ingestion API
  (`http://us5.nodaroo.fun:25886`, bearer token): 2,506 stories uploaded.

### Verification

```text
GET /health                              200 {"status":"ok","version":"0.2.0"}
GET /                                    200, "2506 stories · 8322 spreads"
GET /api/items (paged, limit 200)        2506 stories, spread counts sum to 8,322
GET /files/<4 samples>/spread_01         200 image/avif (215,084 / 174,248 / 103,805 / 175,459 B)
GET /item/british-gq_2025-10_story_01    200 (29,779 B)
GET / (first load)                       sets edl_explore_seed
panel disk                               1.83 GiB of 50 GiB
```

Local database for comparison: 2,506 live stories, 8,322 spreads, 0 collections,
so there was no saved-collection state to migrate.

Not verified: no sign-in (`AUTH_ENABLED` is off, the container is open over plain
HTTP), no backup/restore or traffic test on the host, no long-running stability
check, and no browser pass beyond loading Explore.

Open items: a stray `probe.txt` (5 bytes) sits in `/home/container` from the file
API check; the host runs in development mode, so its session secret is ephemeral
and CSRF tokens reset on restart.
