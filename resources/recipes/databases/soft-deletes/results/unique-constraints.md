# Unique constraint experiment

Run date: 2026-12-14T08:42:58+00:00. Services came from this directory's docker-compose.yml; SQLite used Python's embedded sqlite3.

| Engine | Working design | Duplicate active row | Same email after soft delete | Observed edge |
|---|---|---|---|---|
| PostgreSQL 16.16 | partial unique index on users(email) where deleted_at is null | rejected | allowed | ON CONFLICT (email) fails without the partial-index predicate; a foreign key cannot reference email through the partial index |
| MySQL 8.4.13 | stored generated active_email column plus a normal unique key | rejected | allowed | ON DUPLICATE KEY UPDATE works because the generated active_email column carries the unique key |
| SQLite 3.53.4 | partial unique index on users(email) where deleted_at is null | rejected | allowed | UNIQUE(email, deleted_at) accepted two active rows because both deleted_at values were NULL; the partial unique index rejected them |
