# Magazine Layout Library — Development Plan

**Status:** Approved product scope; implementation not started  
**Release:** V1  
**Target hosting:** altare.gg  
**Audience:** Development agent and project owner  
**Purpose:** Build a small, private, maintainable web application for visual editorial inspiration.

This document supersedes the initial Magazine Layout Library plan and incorporates the owner's subsequent corrections and approval. It is the implementation baseline. The milestones are sequential approval checkpoints, not estimates of duration.

## 1. Product scope and non-negotiable rules

The application receives finished magazine stories prepared externally by an LLM or processing agent. Each story contains one or more original spreads, in reading order, and searchable metadata. The application stores, indexes, displays and organises this content. It does not process magazines.

- A story is the unit of discovery. Its **first spread only** represents it in Explore, search results and Similar layouts.
- Clicking the first spread opens a dedicated story page displaying every spread in its original order. Similar layouts appear below the story.
- **Do not display magazine name or issue underneath gallery cards.** Both belong on the story details page. Gallery cards show the first spread, a spread count and a save action; do not add a separate title or metadata caption.
- Search ranks the entire eligible library by keyword relevance. It is not a hard keyword filter. Explicit magazine/issue filters may restrict the eligible library.
- My Library contains personal collections, including nested collections, with saved whole stories or individual spreads.
- New stories and updates enter through a secure API and become available without restarting or redeploying the application.
- Use final AVIF images prepared externally. The provisional target is 1200px wide per spread, AVIF quality 60. No local JPEG masters, composite story images or server-side image conversion are required.
- The application is private, single-user, responsive, and hosted on Altare from GitHub. Application code and user data are separate.

### Out of scope for V1

PDF rendering, story segmentation, OCR, keyword generation in the app, image conversion, desktop applications/installers, embedded LLMs, embeddings, vector databases, AI chat, public sharing, multi-user accounts, analytics dashboards, and web-based editing/deletion of the source magazine library. Source library maintenance is through the ingestion API; collection management is through the web interface.

The processing agent can continue producing stories while this application is being developed. Do not require reprocessing existing magazines merely to fit an invented file convention.

## 2. Target architecture

```text
External processing agent (already in use)
    └── Finished story folders: AVIF spreads + metadata
            └── Upload client / authenticated HTTPS API
                    └── Altare application
                         ├── Persistent SQLite database
                         ├── Persistent image storage
                         ├── Keyword search / similarity service
                         └── Web UI: Explore / Story details / My Library
```

| Component | Baseline |
|---|---|
| Backend | Python, FastAPI |
| Frontend | Jinja templates, vanilla JavaScript, CSS |
| Database | SQLite with migrations, foreign keys and transactional writes |
| Images | Persistent filesystem, or private object storage if Altare requires it |
| Deployment | GitHub repository → Altare |
| Website access | Single-user login page, secure session |
| Ingestion | Separate bearer token over HTTPS |
| Search | Dedicated deterministic keyword ranking module |
| Backups | Database AND image files; independently restorable |

These are the recommended technical defaults, conditional on M0 feasibility. Use a single app instance with SQLite on a supported persistent volume; do not run multiple replicas writing to an unsupported shared filesystem. Do not introduce React, a separate search service, cloud AI APIs, queues or other infrastructure without a demonstrated need and approval.

### Proposed repository layout

```text
app/
  main.py
  config.py
  db.py
  auth.py
  models/
  repositories/
  services/
    ingestion.py
    storage.py
    search.py
    similarity.py
    collections.py
  routes/
    pages.py
    browser_api.py
    ingestion_api.py
  templates/
  static/
    css/
    js/
  migrations/
tools/
  push.py
  backup.py
  restore.py
tests/
  unit/
  integration/
  e2e/
  fixtures/
PRODUCT_SPEC.md
DEVELOPMENT_PLAN.md
DATA_SCHEMA.md
API.md
DESIGN_SYSTEM.md
PROGRESS.md
DEPLOY.md
AGENTS.md
README.md
requirements.txt
.env.example
.gitignore
```

This is a proposed separation of responsibilities, not a mandate to create empty modules. Keep the implementation proportional to the application. Use a small set of shared frontend components; do not copy gallery or save-dialog code across pages.

## 3. Content contract and storage

### 3.1 Inspect the real inputs first

Before finalising DATA_SCHEMA.md, inspect at least one existing processed magazine folder, including a single-spread story and a multi-spread story. Record actual names, image formats, JSON fields, keyword categories, page numbering and any missing fields. Confirm whether finished AVIF images and optional thumbnails already exist. The upload client may adapt existing names or metadata without modifying the original folders.

Proposed canonical input (illustrative; not a statement of the existing files):

```text
wired-uk_2021-03/
  story_001/
    story.json
    spread_01.avif
    spread_02.avif
  story_002/
    story.json
    spread_01.avif
```

```json
{
  "schema_version": 1,
  "id": "wired-uk_2021-03_story_001",
  "magazine": "WIRED UK",
  "issue": "2021-03",
  "title": "Example story",
  "summary": "Optional short description.",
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

Required canonical fields: stable story ID, magazine, issue, title, one or more ordered spreads, and design keywords. Optional: summary, original page numbers, byline, section, existing source keywords. Missing optional fields must not break ingestion or rendering. If real inputs lack required metadata, report it and agree on adapter/default rules; do not fabricate source facts. Preserve recognised categories; allow new keyword values without a fixed dictionary. Compute spread count, actual dimensions and content hash during ingestion; do not trust client-supplied values blindly. AVIF quality 60 is a preparation setting, not a property the server can reliably validate from the final file alone.

### 3.2 Stable identifiers and updates

- Stories have immutable IDs independent of display title. Spread IDs are unique within each story and remain stable when the reading order changes.
- A spread's order is not its identity. Never use a mutable list index as the permanent collection reference.
- Use the input identifiers where reliable; otherwise maintain a deterministic mapping in the upload workflow. Document how corrected story boundaries and renumbered source folders are reconciled. Do not silently map a saved item to a different image.
- A repeat upload of identical content is a no-op. A modified story updates the same ID. A deliberate deletion or removed spread produces a missing item reference that can be removed by the user, not a silently substituted layout.
- Preserve collection references for unchanged identities during updates, even if images, metadata or order change. Restoring a missing ID should restore its collection reference where identity is unchanged.

### 3.3 Logical database model

| Table | Main fields / constraints |
|---|---|
| magazines | id, name, stable slug |
| issues | id, magazine_id, issue label, stable issue key; unique per magazine |
| stories | id, issue_id, title, summary, optional source metadata, content_hash, revision, timestamps, deletion status |
| spreads | story_id, stable spread_id, position, storage key, width, height, optional source pages, deletion status |
| story_keywords | story_id, category, original term, normalised term |
| collections | id, parent_id (nullable), name, sort_order, timestamps |
| collection_items | id, collection_id, story_id, nullable spread_id, sort_order, added_at |

Enforce referential integrity and uniqueness of story IDs, spread IDs within stories, and active spread positions. Collection items represent either a whole story (spread_id null) or a specific spread. Enforce uniqueness for both cases (SQLite NULL behaviour requires an explicit unique partial index or equivalent). Prevent duplicate collection names within the same parent (case-insensitive), including root collections; prevent cycles in the hierarchy. Preserve tombstoned story/spread references for saved items; collection deletion must not delete source images. Agree on actual DDL and migration strategy in M1. Use a consistent UTC timestamp representation.

### 3.4 Persistent storage and updates

Keep the database and images outside the code/deployment directory, mounted on persistent storage. Use server-generated safe paths; do not use user-supplied filenames as unrestricted filesystem paths. Store immutable/versioned image assets, referenced by the active database revision. Stage and validate incoming files before committing metadata. Publish the new revision transactionally only after all referenced files exist; retain the previous revision until publication succeeds. Clean abandoned staging data and unreferenced revisions safely, without breaking backups or active readers. Define crash recovery and failure behaviour in DATA_SCHEMA.md. A failed upload must leave the previous story available.

Use the original final AVIFs for the first implementation. If performance tests show that thumbnails are needed, agree on their size/format and have the external agent supply them; no server conversion pipeline. Gallery images preserve aspect ratio, use recorded dimensions to reserve layout space, and load lazily. Downloads contain the original web AVIF assets, not nonexistent higher-resolution masters.

## 4. Functional implementation requirements

### 4.1 Explore and search (EXP-01–15, SRC-01–12)

- Image-first masonry gallery with one card per story and its first ordered spread only. Show spread count and save action; no magazine, issue or separate story title caption. Reuse the same card for similar stories and whole-story saved items.
- Responsive columns, user-adjustable density/size, lazy loading and incremental pagination/infinite scroll. Preserve images' original proportions; no forced crop.
- Initial unqueried gallery uses a randomised but stable seed. Shuffle generates a new seed. Keep the seed stable during pagination; back navigation restores query, filters, density, seed, loaded pages and scroll position.
- Search supports multiple terms/phrases, exact and partial matching, case/spacing/punctuation normalisation and configurable synonyms. Clickable keywords on details initiate a new search. Search metadata (title, summary, magazine, issue) as secondary signals.
- Filters by magazine and issue are independent of keyword ranking; clearing filters restores the full eligible library.
- Display every eligible story in ranked order, including zero-score results. If no keyword matches exist, communicate that clearly while showing the gallery. A truly empty library or filter scope has a distinct empty state.
- Use deterministic tie-breaking and consistent pagination. When new content arrives during scrolling, avoid duplicated or skipped items by using a stable result snapshot/cursor, or explicitly refreshing the result session. New searches/refreshes include newly ingested content.
- Show appropriate loading, network error/retry and empty states. Cancel or ignore stale requests when the search changes.

#### Proposed V1 scoring baseline (tune at M4)

Treat a comma-separated phrase such as `black and white` as one concept; also support quoted phrases and ordinary whitespace-delimited terms. Normalise Unicode/case, trim punctuation and whitespace, and deduplicate concepts. Use a small explicit synonym map (e.g. monochrome ↔ black and white). Avoid arbitrary substring matches such as `art` inside `party`. Score each concept at most once per story, using its strongest match; exact/synonym matches score more than meaningful token/phrase partial matches. Give design keywords higher weight than general text metadata. Suggested starting weights: exact design match 3, partial design match 1.5, exact other keyword 2, partial other keyword 1, secondary metadata match 0.5–1. Sum across concepts, prioritise broader concept coverage on ties, then use a stable hash of normalised query, seed and story ID. Zero-score items come last. For no query, order by seed + stable story ID hash. Keep constants and synonym mappings in one search module. These numbers are implementation starting points, not final product decisions.

### 4.2 Story details (STY-01–14)

- Dedicated stable URL per story. Display title, magazine, issue, summary if available, and associated clickable keywords. Display all spreads in original reading order, large enough to inspect the layout.
- Provide full-screen image viewer with zoom, next/previous controls, keyboard navigation and Escape to close. Include mobile touch interaction and accessible controls.
- Save the entire story or any individual spread to one or more collections; download a single spread or all story spreads (ZIP for multi-file download).
- Render **Similar layouts** beneath the complete story. Reuse Explore card, pagination and image loading behaviour. Exclude the current story.
- Calculate similarity using shared design keywords (imagery, colour, typography, layout, composition, elements, mood), with format/subject weaker and magazine/issue not primary signals. Suggested baseline: weighted Jaccard similarity over normalised category/term sets (design weight 3, format 1, subject 0.5; tune against real content). Avoid showing a misleading “similar” claim when there are no shared design signals; show an explicit no-close-matches state or label other inspiration separately. No visual embeddings or AI requests.
- Handle missing stories, image failures and partial optional metadata gracefully.

### 4.3 My Library (LIB-01–14)

- Create, rename, delete and open collections; support parent/child collections and clear breadcrumb navigation.
- Save whole stories and single spreads from appropriate gallery/detail actions. A saved whole story shows its first spread; a saved individual spread shows that exact spread, including non-first spreads. Collection entries open the corresponding story/spread context.
- Allow the same item in multiple collections, but no duplicate identical entry within one collection. Save dialog lists existing destinations and allows creation of a new collection directly.
- Collection cards have automatic covers (up to four available saved images) and item counts. Empty collections have a clear placeholder. Nested collections can be navigated independently.
- Move/copy saved items, manually reorder items, remove items, and search within a collection. Search scopes to that collection's saved items, uses the same keyword engine, and clearing search restores manual ordering. Move/copy operations are transactional and must handle duplicates without losing the source unexpectedly.
- Export a collection as ZIP containing web images. Use safe, collision-resistant archive paths; include a manifest identifying stories/spreads and report missing assets. Export the contents of the selected collection; recursive export behaviour, if desired, must be agreed in the design checkpoint (default: direct contents only).
- Deleting a nonempty collection or folder requires explicit confirmation describing affected contents/subcollections. Default proposal: delete the selected collection subtree and its saved references, never source content. Confirm this UX at M2.
- Missing source content is shown as a placeholder with a Remove action. User collections, ordering and references persist across redeploys and can be backed up/restored.

### 4.4 Ingestion and source library maintenance (API-01–15)

- Upload individual stories or a full issue through a batch client that sends story-level requests. This avoids requiring a single issue-sized HTTP request. Show per-story progress and final counts: added, updated, unchanged, failed. Retry transient failures safely; report permanent validation errors clearly and allow rerun.
- Validate schema, safe IDs, unique spread IDs/order, image type and actual dimensions, expected filenames, file count, upload sizes and available storage. Reject mismatches, traversal attempts, extra undeclared files, malformed images and unsafe ZIP paths (if archives are ever accepted). Do not convert images on the server.
- Calculate a deterministic hash from canonical metadata (excluding server-generated timestamps/hash) plus ordered image content hashes. Reject or safely handle concurrent updates to the same story. Return an explicit status and revision/hash.
- Metadata and image updates preserve IDs; support deleting a source story with explicit confirmation in the maintenance client. Update the database/search immediately after commit. New content requires no code change or redeployment.
- API authentication is separate from the website session. Provide an agent-friendly API document, examples and reusable CLI. Never hardcode secrets in code, prompts, URL query strings or logs.

### 4.5 Candidate API contract

Freeze exact request/response schemas, validation rules, pagination and error formats in API.md during M1. The following is the implementation baseline, not a live API.

| Method and route | Auth | Purpose |
|---|---|---|
| GET / | Session | Explore |
| GET /item/{story_id} | Session | Story details |
| GET /collections, /collections/{id} | Session | My Library / collection |
| GET /files/{story_id}/{spread_id} | Session | Private image delivery, revision-aware |
| GET /api/items | Session | Ranked/paginated stories; q, seed, filters, cursor/limit |
| GET /api/items/{id}/similar | Session | Ranked similar stories |
| GET /api/magazines | Session | Filter values and issues |
| GET /api/saved | Session | Saved destinations for story/spread |
| GET/POST /api/collections | Session | List/create collections |
| PATCH/DELETE /api/collections/{id} | Session | Rename/delete collection |
| GET/POST /api/collections/{id}/items | Session | List/save items |
| DELETE /api/collections/{id}/items/{item_id} | Session | Remove saved item |
| POST /api/collections/{id}/items/reorder | Session | Persist ordering |
| POST /api/collections/{id}/items/transfer | Session | Move/copy saved items |
| GET /api/collections/{id}/export | Session | Collection ZIP |
| GET /api/items/{id}/download | Session | All story spreads |
| GET /api/stories | Bearer | IDs and hashes for incremental ingestion |
| POST /api/stories | Bearer | Multipart metadata + spread files; idempotent upsert |
| DELETE /api/stories/{id} | Bearer | Remove source story, preserve missing references |
| GET /health | None | Minimal health check, no private data |

Use clear statuses (401 unauthenticated, 403 forbidden, 404 unknown, 409 conflict, 413 too large, 422 invalid, 5xx server error). Provide login/logout routes and backup/restore tooling as documented in M6. Prefer operator-side backup tools over exposing a remotely callable destructive restore endpoint. No public library listings, images or downloads.

### 4.6 UI design system (UI-01–12)

Minimal, modern, image-focused; compact navigation with Explore and My Library; light and dark modes. Shared design tokens for spacing, typography, colours, surfaces, focus and controls. Shared components for gallery cards, search, filters, collection covers, save dialogs, confirmations, loading/error/empty states and image viewer. No decorative dashboards. Preserve keyboard accessibility, visible focus, descriptive image alt text, sufficient contrast and mobile-friendly controls. Approve screen designs at M2 before implementing the full UI.

## 5. Development milestones

Work on one milestone at a time. The agent must stop at each gate and provide evidence for owner approval. A failed mandatory test blocks completion. All milestones inherit the security and data integrity rules in section 6.

### M0 — Hosting feasibility and repository foundation

**Dependency:** None. **Deliverables:** GitHub repository scaffold, protected minimal test application, DEPLOY.md with verified settings, initial PROGRESS.md.

- [ ] Establish the repository and commit the approved plan, agent rules and progress template. Do not publish magazine content or credentials.
- [ ] Determine Altare's actual deployment mechanism, Python support, port/start command, environment configuration, TLS, storage mount, size limits, proxy/request timeouts and backup options. Record actual limits, not assumed capabilities.
- [ ] Deploy a minimal FastAPI app from GitHub; use a Dockerfile only if required by the verified deployment path.
- [ ] Create a test SQLite database and test AVIF on the persistent volume; record row contents and file checksum.
- [ ] Test a restart AND a new GitHub-triggered redeployment; verify the exact row and checksum survive both.
- [ ] Verify authenticated image delivery, upload request limits, and usable persistent capacity. Confirm backup data can be taken outside the app's persistent volume.
- [ ] Record production configuration and any required manual owner actions in DEPLOY.md. Remove temporary diagnostic endpoints or secrets after testing.

**Gate M0:** A database record and image survive restart and full redeployment unchanged. Hosting constraints and deployment procedure are documented. If storage is not persistent or access is unavailable, stop and propose a verified alternative (such as supported durable storage). Do not treat re-uploading all content after every deployment as an acceptable substitute.

### M1 — Data model, storage and ingestion API

**Dependency:** M0. **Deliverables:** canonical schema + adapter, migrations, storage and ingestion service, API.md, push client, real uploaded magazine.

- [ ] Inspect existing processed story folders and produce a compatibility report. Validate AVIF rendering on representative spreads; confirm provisional 1200px/q60 target by eye with the owner.
- [ ] Finalise canonical JSON schema, required/optional fields, identifier strategy, metadata adaptation and update/delete semantics. Supply examples taken from real inputs with permission.
- [ ] Implement SQLite migrations, constraints and repository layer; separate database and image storage from the deployment directory.
- [ ] Implement protected upload/list/delete API, staging, validation, deterministic content hash, versioned asset publication and failure recovery.
- [ ] Build `tools/push.py` for a story or whole issue with dry-run, progress, incremental upload, retries and error summary. Token supplied by environment; no image optimisation.
- [ ] Write unit/integration tests for input validation, duplicates, metadata updates, concurrency, storage failures and delete behaviour.
- [ ] Upload at least one actual complete magazine; verify story/spread counts, ordered images, metadata and checksums against source folders. Retrieve uploaded images through protected routes.
- [ ] Exercise a real metadata correction and unchanged retry without redeployment.

**Gate M1:** Real single/multiple-spread stories ingest correctly, all images and database rows match the accepted manifest, identical uploads add zero duplicates, invalid uploads leave no published record, and failed updates retain the prior revision. No processing pipeline is built. Document final schema and client commands.

### M2 — UI design and interaction specification

**Dependency:** M1 provides real sample images and dimensions. **Deliverables:** approved screen designs, DESIGN_SYSTEM.md, interaction states and responsive rules.

- [ ] Design Explore with masonry cards, search, filters, shuffle, gallery density and save action. No magazine/issue or separate title caption below cards.
- [ ] Design Story Details with source metadata, all spreads, save/download controls, image viewer and Similar layouts.
- [ ] Design My Library, collection grid, nested folder navigation, collection contents, save dialog, move/copy/reorder and ZIP export interactions.
- [ ] Design login, empty library/collection, no relevance matches, failed upload/image/network states and confirmations.
- [ ] Define desktop/tablet/mobile layouts, light/dark tokens, reusable components, keyboard/focus behaviour and accessibility rules.
- [ ] Resolve remaining small UX choices (e.g. direct versus recursive ZIP export, collection subtree delete confirmation, gallery control defaults) with the owner. Do not expand approved scope.

**Gate M2:** Owner approves visual designs and main interactions for Explore, details and My Library. Use actual magazine spreads in designs if available. No full frontend build before this checkpoint.

### M3 — Web shell, Explore and Story Details

**Dependency:** M1 + M2. **Deliverables:** functional authenticated web UI using real uploaded stories.

- [ ] Implement login/logout, protected page routes, shared application shell, navigation, theme and design tokens.
- [ ] Implement reusable responsive masonry/card components. Use first spread, actual dimensions, lazy loading and incremental pagination. Add density and shuffle controls.
- [ ] Implement story details, ordered spreads, metadata, keyword presentation, image viewer, zoom and downloads.
- [ ] Implement back navigation state restoration and loading/error/empty handling.
- [ ] Implement frontend hooks for search, Similar layouts and save dialogs; do not present unfinished features as working. Wire final functionality in M4/M5.
- [ ] Test single/multi-spread stories, varied aspect ratios, browser refresh, keyboard navigation, touch and image download integrity.

**Gate M3:** Browse and open all real uploaded stories; first-spread-only cards have no source captions; all detail spreads appear in correct order; zoom/download and back-navigation work. Test at representative widths (390, 768, 1440 CSS px) and in current desktop/mobile browsers available to the agent. Record browsers actually tested, including any limitations.

### M4 — Search, filters and Similar layouts

**Dependency:** M3. **Deliverables:** standalone ranking/similarity modules, fully wired search and similar-story UI, evaluation report.

- [ ] Implement normalisation, phrase parsing, synonyms, exact/partial scoring, design/metadata weights and deterministic tie-breaker.
- [ ] Implement full eligible library ranking, stable random browsing, shuffle, magazine/issue filters and consistent paginated responses.
- [ ] Wire search field, clickable keywords, no-match state, stale request handling and navigation restoration.
- [ ] Implement Similar layouts based on design keyword overlap; exclude self, render underneath all spreads, reuse the gallery.
- [ ] Create deterministic fixtures covering exact matches, meaningful partial matches, false substring matches, synonyms, zero matches, ties, empty input and filter scope.
- [ ] Evaluate at least 12 real design queries (e.g. black and white, oversized typography, pull quotes, collage, full bleed, asymmetric grid, minimal layout). Owner reviews top 10 for each. Record good/partial/irrelevant counts and failure examples. Compare at least two ranking configurations if needed; tune metadata externally rather than introducing AI search.
- [ ] Test ingestion during pagination and search freshness after adding/updating/deleting stories.

**Gate M4:** Automated ranking and pagination fixtures pass: no eligible story is lost or duplicated, zero-match stories come last, same seed/query is stable, filters behave independently, and current story is excluded from similarity. Owner accepts usefulness of real top results. Do not invent a relevance benchmark before reviewing actual data; record the agreed result and baseline for future regression tests.

### M5 — My Library and collections

**Dependency:** M3 + M4. **Deliverables:** complete collection UI and backend, exports and persistence tests.

- [ ] Implement collection CRUD and nested parent/child navigation, name validation and cycle prevention.
- [ ] Implement idempotent save/remove for whole stories and individual spreads. Wire save controls on Explore, Details and Similar layouts.
- [ ] Implement save dialog with create-new-collection flow, destination selection and saved state.
- [ ] Implement automatic covers, item counts, collection galleries and missing-item placeholders.
- [ ] Implement move, copy, manual reorder and collection-scoped search; ensure clearing search restores saved order.
- [ ] Implement safe ZIP export for selected collection and report missing entries; deduplicate physical images within export where appropriate and document archive structure.
- [ ] Test persistence, duplicate prevention, collection hierarchy, transactional moves, deleting folders, saved non-first spread, story updates, deletion and restoration.

**Gate M5:** Save a whole story and its second spread into multiple nested collections; verify distinct references, duplicate prevention, correct previews, move/copy/reorder, search and ZIP contents. Restart the app and verify state persists. Update/reorder the source story without changing saved spread identity. Remove a source spread and confirm the saved item is visibly missing, not replaced by another image. Deleting collections leaves the source library intact.

### M6 — Security, maintenance and backup/restore

**Dependency:** M5 (security baseline applies since M0). **Deliverables:** security checklist, backup/restore tools, operations instructions, recovery test report.

- [ ] Audit access control on all page/API/image/download/export routes. Ensure separate website and ingestion credentials, secure session cookies, CSRF protection for browser mutations and safe logout.
- [ ] Test wrong/missing credentials, path traversal, invalid IDs/files, oversized requests, concurrency, failed uploads, malicious metadata/XSS and unsafe archive names. Apply appropriate limits and rate limiting for authentication.
- [ ] Verify no secrets, private data or images in Git history, public logs, static directories or public caches. Use private revision-aware image delivery and no public caching of authenticated content.
- [ ] Implement consistent SQLite backup (online backup API or maintenance snapshot) plus all referenced image files. Store versioned/checksummed backups outside the deployment volume; establish actual location, access and retention with the owner.
- [ ] Implement restore into a clean isolated data directory with schema/version validation and checksum verification; do not overwrite live data without explicit confirmation. Coordinate snapshot/garbage collection so backups do not reference removed files.
- [ ] Test interrupted upload recovery and restore of a real library including nested collections, saved spread identities, ordering, missing references and image bytes.
- [ ] Document maintenance commands, recovery procedure, storage monitoring, credential rotation and deletion policy in DEPLOY.md/API.md.

**Gate M6:** Unauthenticated clients cannot retrieve private content or mutate state; ingestion token cannot act as a browser session. Invalid uploads are safely rejected. A verified backup restores an isolated copy with matching database contents and image checksums. Record backup destination/retention and any remaining operational limitations. No release without a successful restore test.

### M7 — Production deployment and release validation

**Dependency:** M0–M6 approved. **Deliverables:** live private application, release evidence, final documentation and committed release version.

- [ ] Deploy the complete application on Altare with production configuration, migrations, HTTPS and persistent storage. Back up before any migration affecting existing data.
- [ ] Push all currently prepared magazines selected by the owner. Reconcile imported counts and errors. Do not create new processing requirements for the app agent.
- [ ] Run end-to-end regression tests for ingestion, Explore, search, Similar layouts, story viewer, downloads, collections, filters, private access and backup/restore.
- [ ] Test visual quality and performance using actual magazine files on desktop and mobile; record image sizes, transferred bytes, request latency and initial visible image load behaviour. Start with final AVIF images only.
- [ ] Performance baseline: page results in batches (initially 40, configurable), no eager download of offscreen detail spreads on Explore, bounded memory per page and no duplicate image fetching during normal navigation. Measure representative cold/warm searches and first gallery view; provisional targets are API p95 below 500ms for current library size and visible first gallery images within 3s on a documented representative connection. If missed, identify bottlenecks and agree on remediation, including optional externally prepared thumbnails if justified.
- [ ] Save a real collection, perform a production redeploy, verify all story/collection counts, IDs and image checksums. Upload another story after redeploy and verify it becomes searchable immediately.
- [ ] Finalise README, API.md, DATA_SCHEMA.md, DESIGN_SYSTEM.md, DEPLOY.md and PROGRESS.md. Record tested environments, known limitations and release commit.

**Gate M7:** All approved functions have passed documented acceptance tests, privacy/security and persistence checks pass, owner approves visual/search quality, and a new story can be uploaded to the live app without redeployment. No unresolved critical data loss, access control or core workflow defects. Release only after approval.

## 6. Cross-cutting engineering rules

- Treat the database and images as persistent user content. Never reset them on app startup or deploy. Never rely on local masters or assume the source library can be regenerated cheaply.
- Use HTTPS, secure password verification/session handling, constant-time token comparison, environment-based secrets, CSRF protection and server-side input validation. Do not expose image storage directly through a public static mount. Authentication must precede serving a cached/private image. Use private cache policy or no-store where appropriate.
- Use explicit transactions and atomic/recoverable publication; do not claim that filesystem rename and SQLite commit form one atomic transaction. Test recovery from failures between file and DB operations.
- Bound request sizes, image decode dimensions, file counts, page size and export resources. Avoid reading all AVIF bytes into memory. Keep the app usable during ingestion and export. Document actual chosen limits after M0/M1.
- Preserve IDs and collection references across metadata corrections, file replacement and migrations. Destructive operations require explicit confirmation. Use migration tests and backups before schema changes.
- Use reusable modules, small dependencies, pinned versions, tests and shared UI components. Do not add new product features or redesign approved UI without approval.
- Keep user content, images, database files, backups, `.env` and tokens outside Git; use synthetic fixtures in repository tests. Real magazine test data stays private.
- Use real data in manual/integration tests; synthetic fixtures are useful for deterministic automated cases but are not a replacement for visual/search validation.
- No milestone is complete because code compiles or a route exists. Verify actual workflow and report test evidence. Never claim live deployment, browser testing or security verification that was not performed.

## 7. Agent workflow and progress tracking

At each milestone start: read PRODUCT_SPEC.md, this plan, AGENTS.md and PROGRESS.md; inspect the current code; identify dependencies and blockers; execute only the assigned milestone. Use Git commits for reviewable increments. No unrequested merges or production changes. The owner controls milestone approvals.

At each checkpoint, update PROGRESS.md with the following:

```markdown
## Mx — Milestone name
Status: Not started / In progress / Blocked / Awaiting approval / Approved
Commit: <actual commit hash, if applicable>

### Tasks
- [x] Completed task — evidence
- [ ] Pending task — reason

### Tests
| Test | Expected | Actual | Result | Evidence |
|------|----------|--------|--------|----------|

### Files changed
### Known issues / blockers
### Decisions requiring owner approval
### Reproduction / run commands
### Gate outcome: PASS / FAIL / NOT VERIFIED
```

Provide a short checkpoint summary to the owner: what works, what was actually tested, what failed or remains unverified, and the commit/reference. Stop and wait for the owner's decision before beginning the next milestone. Do not silently mark deferred or skipped requirements as complete.

### Documentation responsibilities

| File | Create/update |
|---|---|
| PRODUCT_SPEC.md | M0: approved feature scope and exclusions |
| DEVELOPMENT_PLAN.md | M0: this plan, version changes only with approval |
| AGENTS.md | M0: milestone/engineering rules |
| PROGRESS.md | Every milestone and checkpoint |
| DEPLOY.md | M0 verified hosting; expand M6/M7 |
| DATA_SCHEMA.md | M1 final data contract, migrations and identity rules |
| API.md | M1 API and client; extend M5/M6 |
| DESIGN_SYSTEM.md | M2 approved visuals and interactions |
| README.md | M0 setup; final run/deploy/upload instructions at M7 |

## 8. Release requirement traceability

| Requirement group | Implementation | Final verification |
|---|---|---|
| EXP-01–15 Explore | M2, M3, M4, M5 | M7 |
| SRC-01–12 Search | M4 | M7 |
| STY-01–14 Story details | M3, M4, M5 | M7 |
| LIB-01–14 Collections | M5, M6 | M7 |
| API-01–15 Continuous ingestion | M1, M6 | M7 |
| TEC-01–12 Architecture/security/storage | M0, M1, M6 | M7 |
| UI-01–12 Design system | M2, M3, M5 | M7 |

## 9. Remaining validations and assumptions

The owner approved the revised feature checklist, except magazine/issue captions beneath gallery cards. For conflicting choices in that checklist, this plan follows the consolidated scope: entire-library ranking within filters, randomised unqueried browsing, nested collections, saving stories and individual spreads, design-weighted similarity, API-only source library maintenance and no gallery source captions.

The following are technical proposals to validate, not claims of verified capability: Altare runtime/storage/deploy behaviour, SQLite suitability on the available volume, canonical input schema compatibility, the 1200px/q60 visual target, thumbnail necessity, initial scoring weights, performance targets and proposed API route names. Collection deletion/export details are proposed UX defaults to confirm at M2. No application code, live deployment or actual test results are included in this planning document.

**Initial assignment to the development agent:** Execute M0 only. Do not start ingestion or frontend implementation until hosting persistence is verified and M0 is approved. If access or persistence cannot be verified, report the blocker and the exact owner action or architectural decision required.
