-- 001_library.sql — initial library schema.
--
-- Identity rules (see DATA_SCHEMA.md):
--   * stories.id and spreads.spread_id are client-supplied stable identifiers.
--   * A spread's position is reading order, never its identity.
--   * Stories and spreads are tombstoned (deleted_at), never hard-deleted while
--     a saved collection reference exists.
--   * Images are content-addressed in media/assets and referenced by storage_key.

CREATE TABLE magazines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    magazine_id INTEGER NOT NULL REFERENCES magazines(id) ON DELETE RESTRICT,
    label TEXT NOT NULL,
    issue_key TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (magazine_id, issue_key)
);

CREATE TABLE stories (
    id TEXT PRIMARY KEY,
    issue_id INTEGER NOT NULL REFERENCES issues(id) ON DELETE RESTRICT,
    title TEXT NOT NULL,
    summary TEXT,
    byline TEXT,
    section TEXT,
    content_hash TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision > 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT
);

CREATE INDEX stories_issue ON stories (issue_id);
CREATE INDEX stories_active ON stories (deleted_at);

CREATE TABLE spreads (
    story_id TEXT NOT NULL REFERENCES stories(id) ON DELETE CASCADE,
    spread_id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position > 0),
    storage_key TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    width INTEGER NOT NULL CHECK (width > 0),
    height INTEGER NOT NULL CHECK (height > 0),
    size_bytes INTEGER NOT NULL CHECK (size_bytes >= 0),
    pages TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT,
    PRIMARY KEY (story_id, spread_id)
);

-- Only one active spread may occupy a position; tombstoned rows keep history.
CREATE UNIQUE INDEX spreads_active_position
    ON spreads (story_id, position) WHERE deleted_at IS NULL;
CREATE INDEX spreads_storage_key ON spreads (storage_key);

CREATE TABLE story_keywords (
    story_id TEXT NOT NULL REFERENCES stories(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    term TEXT NOT NULL,
    original TEXT NOT NULL,
    PRIMARY KEY (story_id, category, term)
);

CREATE INDEX story_keywords_term ON story_keywords (term);

CREATE TABLE collections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER REFERENCES collections(id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (length(trim(name)) > 0)
);

-- Case-insensitive sibling names, including root collections.
CREATE UNIQUE INDEX collections_sibling_name
    ON collections (COALESCE(parent_id, 0), name_key);
CREATE INDEX collections_parent ON collections (parent_id);

CREATE TABLE collection_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    story_id TEXT NOT NULL REFERENCES stories(id) ON DELETE RESTRICT,
    spread_id TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    added_at TEXT NOT NULL
);

-- A whole story and a single spread are distinct saved references; SQLite treats
-- NULLs as distinct, so each case gets its own partial unique index.
CREATE UNIQUE INDEX collection_items_whole_story
    ON collection_items (collection_id, story_id) WHERE spread_id IS NULL;
CREATE UNIQUE INDEX collection_items_single_spread
    ON collection_items (collection_id, story_id, spread_id) WHERE spread_id IS NOT NULL;
CREATE INDEX collection_items_collection ON collection_items (collection_id, sort_order);
