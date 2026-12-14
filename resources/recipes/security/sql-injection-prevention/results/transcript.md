# SQL injection prevention harness transcript

Generated: 2026-12-13T23:52:05.234777+00:00
Database: PostgreSQL 16.11 (Debian 16.11-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit
Drivers: python = psycopg 3.3.9; SQLAlchemy 2.0.44; node = pg 8.23.1; Sequelize 6.37.8; java = postgresql-jdbc 42.7.7; jOOQ 3.19.15

Every runner resets its own schema, seeds the same five users, and executes the same seven cases.
The ORDER BY cases verify rejection before execution; they do not run destructive payloads.

## `classic_injection`

| Stack | Input | Without the guard | With the guard | Result |
| --- | --- | --- | --- | --- |
| python | `x' OR '1'='1` | 4 rows returned | 0 rows returned | PASS |
| node | `x' OR '1'='1` | 4 rows returned | 0 rows returned | PASS |
| java | `x' OR '1'='1` | 4 rows returned | 0 rows returned | PASS |

The concatenated query also returns rows that do not match the email predicate.

## `legitimate_apostrophe`

| Stack | Input | Without the guard | With the guard | Result |
| --- | --- | --- | --- | --- |
| python | `o'connor@example.com` | SQL syntax error | 1 row returned | PASS |
| node | `o'connor@example.com` | SQL syntax error | 1 row returned | PASS |
| java | `o'connor@example.com` | SQL syntax error | 1 row returned | PASS |

Binding fixes correctness for a valid email containing an apostrophe.

## `order_by_allowlist`

| Stack | Input | Without the guard | With the guard | Result |
| --- | --- | --- | --- | --- |
| python | `name; DROP TABLE users--` | payload becomes ORDER BY text | rejected before execution | PASS |
| node | `name; DROP TABLE users--` | payload becomes ORDER BY text | rejected before execution | PASS |
| java | `name; DROP TABLE users--` | payload becomes ORDER BY text | rejected before execution | PASS |

Valid sort by name asc starts with '50%_off Promo'; the malicious key is rejected.

## `sort_direction_allowlist`

| Stack | Input | Without the guard | With the guard | Result |
| --- | --- | --- | --- | --- |
| python | `DESC; DROP TABLE users--` | payload becomes sort direction text | rejected before execution | PASS |
| node | `DESC; DROP TABLE users--` | payload becomes sort direction text | rejected before execution | PASS |
| java | `DESC; DROP TABLE users--` | payload becomes sort direction text | rejected before execution | PASS |

Sort direction accepts only ASC or DESC; anything else is rejected before SQL is built.

## `like_wildcards`

| Stack | Input | Without the guard | With the guard | Result |
| --- | --- | --- | --- | --- |
| python | `50%_off` | 2 rows returned | 1 row returned | PASS |
| node | `50%_off` | 2 rows returned | 1 row returned | PASS |
| java | `50%_off` | 2 rows returned | 1 row returned | PASS |

Both queries bind the pattern; only the escaped one treats % and _ as literals.

## `orm_raw_escape_hatch`

| Stack | Input | Without the guard | With the guard | Result |
| --- | --- | --- | --- | --- |
| python | `x' OR '1'='1` | 4 rows returned | 0 rows returned | PASS |
| node | `x' OR '1'='1` | 4 rows returned | 0 rows returned | PASS |
| java | `x' OR '1'='1` | 4 rows returned | 0 rows returned | PASS |

Interpolating into SQLAlchemy text() reopens injection; bound parameters keep the value as data.

## `second_order_injection`

| Stack | Input | Without the guard | With the guard | Result |
| --- | --- | --- | --- | --- |
| python | `stored email reused in a later query` | 5 rows returned | 1 row returned | PASS |
| node | `stored email reused in a later query` | 5 rows returned | 1 row returned | PASS |
| java | `stored email reused in a later query` | 5 rows returned | 1 row returned | PASS |

The insert was parameterized; concatenating the stored value later reopens the hole.
