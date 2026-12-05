-- schema.sql
-- Schema and indexes for cursor-based (keyset) pagination in PostgreSQL.

CREATE TABLE IF NOT EXISTS posts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  title TEXT NOT NULL,
  score INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'published',
  deleted_at TIMESTAMPTZ
);

-- The sort key and the tiebreaker must appear in the same order in the
-- index, the ORDER BY clause, and the cursor comparison.
CREATE INDEX IF NOT EXISTS idx_posts_created_at_id
  ON posts (created_at DESC, id DESC);

-- Equality columns come first when a fixed filter is part of the API.
CREATE INDEX IF NOT EXISTS idx_posts_status_created_at_id
  ON posts (status, created_at DESC, id DESC);

-- Composite index for cursor pagination by score.
CREATE INDEX IF NOT EXISTS idx_posts_score_id
  ON posts (score DESC, id DESC);

-- Partial index for soft-deleted rows: keeps the index small when most
-- rows stay active.
CREATE INDEX IF NOT EXISTS idx_posts_active_created_at_id
  ON posts (created_at DESC, id DESC)
  WHERE deleted_at IS NULL;

-- Generated columns make an expression sortable and indexable without
-- repeating the expression in every query.
ALTER TABLE posts
  ADD COLUMN IF NOT EXISTS title_lower TEXT
  GENERATED ALWAYS AS (LOWER(title)) STORED;

CREATE INDEX IF NOT EXISTS idx_posts_title_lower_id
  ON posts (title_lower ASC, id ASC);
