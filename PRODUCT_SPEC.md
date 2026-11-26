# Product specification — V1

**Status:** Approved scope (see `DEVELOPMENT_PLAN.md`, which is authoritative)
**Audience:** single owner, private use

## What this is

A private web library of finished magazine stories for visual editorial
inspiration. Stories are produced outside this application by a processing agent
and arrive as final AVIF spreads plus metadata through an authenticated ingestion
API. The application stores, indexes, displays and organises that content. It
does not process magazines.

## Core rules

- A **story** is the unit of discovery. Only its first spread represents it in
  Explore, search results and Similar layouts.
- Opening a card shows a story page with every spread in reading order, then
  Similar layouts.
- Explore cards show the first spread, a spread count and a save action. **No
  magazine name, issue or separate title caption beneath gallery cards.**
- Search ranks the whole eligible library by keyword relevance; it is not a hard
  filter. Magazine and issue filters restrict the eligible library only.
- My Library holds nested collections of saved whole stories and saved individual
  spreads.
- New content arrives through a bearer-token API and becomes available without a
  restart or redeploy.
- Single-user login, private image delivery, responsive layout, light and dark
  modes.

## Feature groups

| Group | Scope |
|---|---|
| EXP-01–15 Explore | Masonry gallery, one card per story, density, stable seeded shuffle, pagination, back-navigation restoration, loading/error/empty states |
| SRC-01–12 Search | Multi-term and phrase search, normalisation, synonyms, deterministic ranking, tie-breaking, clickable keywords, independent filters |
| STY-01–14 Story details | Stable URL, metadata, all spreads, full-screen viewer with zoom and keyboard control, save, download, Similar layouts |
| LIB-01–14 My Library | Nested collections, save stories and spreads, covers, counts, move/copy/reorder, collection-scoped search, ZIP export, missing-item placeholders |
| API-01–15 Ingestion | Bearer-token upload/list/delete, validation, deterministic hashes, staging, versioned publication, push client |
| TEC-01–12 | FastAPI, SQLite with migrations, persistent storage, GitHub → Altare deployment, backups |
| UI-01–12 | Shared design tokens and components, accessibility, mobile support |

## Out of scope for V1

PDF rendering, story segmentation, OCR, keyword generation, image conversion,
desktop applications, embedded LLMs, embeddings, vector databases, AI chat,
public sharing, multi-user accounts, analytics dashboards, and web-based editing
or deletion of the source magazine library.

## Release requirement traceability

Implementation and verification milestones per group are defined in
`DEVELOPMENT_PLAN.md` section 8. Nothing in this document expands that scope.
