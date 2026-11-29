-- PostgreSQL: UUID primary keys with uuid-ossp.
-- Companion to https://stackpractices.com/recipes/uuid-generation/

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE events (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,  -- v4 generated in-database
  name TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- For v7, generate in the app and insert the value:
-- sequential inserts fill index pages contiguously instead of scattering them.
