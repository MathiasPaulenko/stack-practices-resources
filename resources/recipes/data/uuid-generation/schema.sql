-- PostgreSQL UUID primary keys.
-- Companion to https://stackpractices.com/recipes/uuid-generation/

-- PostgreSQL 18 and later: time-ordered UUIDv7 can be generated in-database.
CREATE TABLE events_v7 (
  id UUID PRIMARY KEY DEFAULT uuidv7(),
  name TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- PostgreSQL 13-17: the built-in generator is random UUIDv4.
-- gen_random_uuid() is built in; uuid-ossp is not needed for it.
CREATE TABLE events_v4 (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- On PostgreSQL 13-17, UUIDv7 values must come from the application or a trusted
-- database-side implementation. Insert them explicitly rather than relying on DEFAULT.
