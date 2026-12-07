| Engine | Object | Maintenance | Readers | Writers | Freshness |
|---|---|---|---|---|---|
| PostgreSQL | native materialized view | manual refresh; blocking 741ms, concurrent 690ms | blocking refresh made one read wait 737ms; CONCURRENTLY max 1.5ms | batch ratio 1.03x; cost deferred to refresh | stale until refresh; no built-in last_refreshed_at |
| SQL Server | indexed view | synchronous; initial clustered index measured 79ms | no refresh window; consistency maintained with base tables | batch ratio 1.44x in the lab | current after each committed write |
| MySQL / MariaDB | summary table you own | rebuild+atomic swap measured 1211ms; rename step 56ms | 0 reader errors; max read 51ms | rebuild does not tax writes; optional triggers measured 2.15x | stale until rebuild unless triggers maintain it |
