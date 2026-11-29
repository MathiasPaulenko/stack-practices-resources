# Unit of Work Pattern — Companion Files

Runnable examples for the [Unit of Work Pattern](https://stackpractices.com/patterns/unit-of-work-pattern/) resource on StackPractices.

## Contents

| File | Language | What it shows |
| ---- | -------- | ------------- |
| `src/unit_of_work.py` | Python | `UnitOfWork` over `sqlite3` with change tracking, an identity map (same row → same object), and a rollback demo that proves a failing change leaves nothing behind. |
| `src/UnitOfWorkDemo.java` | Java | Single-file demo: `User` domain class, `UnitOfWork` over JDBC with `setAutoCommit(false)` so `commit()`/`rollback()` are real, and a `main` entry point. |
| `src/unit-of-work.js` | JavaScript | `UnitOfWork` over Node's built-in `node:sqlite` (`DatabaseSync`) — no dependencies; every `commit()` is wrapped in `BEGIN`/`COMMIT`/`ROLLBACK`. |
| `schema.sql` | SQL | Minimal `users` table used by all three demos. |

## Run

```bash
# Python
python src/unit_of_work.py

# JavaScript (Node 22.5+; on Node 22 pass --experimental-sqlite)
node src/unit-of-work.js

# Java (needs the SQLite JDBC driver on the classpath)
javac src/UnitOfWorkDemo.java && java -cp src UnitOfWorkDemo
```

Each demo creates an in-memory `users` table, registers a couple of entities, and commits them in a single transaction. The Python and JavaScript versions also demonstrate the identity map and a forced rollback.
