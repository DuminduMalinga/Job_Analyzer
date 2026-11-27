-- Created automatically on the first run. Kept here for reference.
CREATE TABLE IF NOT EXISTS seen_jobs (
    id          TEXT PRIMARY KEY,          -- "<source>:<id from the source>"
    source      TEXT NOT NULL,
    title       TEXT NOT NULL,
    company     TEXT,
    url         TEXT,
    location    TEXT,
    posted_at   TIMESTAMPTZ,
    dedupe_key  TEXT,                      -- normalised "company|title"
    score       INTEGER,                   -- NULL = skipped by the prefilter
    verdict     TEXT,
    matched     TEXT[],
    missing     TEXT[],
    notified    BOOLEAN NOT NULL DEFAULT FALSE,
    first_seen  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS seen_jobs_dedupe_idx ON seen_jobs (dedupe_key);
