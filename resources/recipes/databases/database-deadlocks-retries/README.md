# Handle Database Deadlocks and Retries — Companion Lab

Measured companion for the [Handle Database Deadlocks and Retries](https://stackpractices.com/recipes/database-deadlocks-retries/) recipe.

The lab uses PostgreSQL 16 in Docker and intentionally creates deadlocks. Use the disposable compose database only.

## Run the measured lab

```bash
docker compose up -d --wait
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Unix: source .venv/bin/activate
pip install -r requirements.txt
python deadlock_lab.py
docker compose down -v
```

The script writes `results/postgresql-deadlock-lab.json` and prints the same summary used in the article. Thread scheduling is nondeterministic, so treat repeated runs as samples from a distribution rather than bit-identical output.

## Capture the diagnostic log

```bash
python capture_deadlock_log.py
```

The capture script turns on `log_lock_waits`, forces one opposite-order deadlock, and writes the latest database-log excerpt to `results/postgresql-deadlock-log-excerpt.txt`. It uses the same disposable schema reset as the measured lab.

## Files

| File | Purpose |
| ---- | ------- |
| `docker-compose.yml` | Disposable PostgreSQL 16 database on localhost port 55432 |
| `schema.sql` | Accounts table plus `transfer_log` idempotency table |
| `capture_deadlock_log.py` | Turns on lock-wait logging, forces one deadlock, and captures the latest PostgreSQL log excerpt |
| `deadlock_lab.py` | Measures ordered vs opposite-order locking, fixed vs jittered retry timing, and the lock-timeout SQLSTATE |
| `retry_postgres.py` | Complete-transaction PostgreSQL retry wrapper with atomic operation recording |
| `retry_mysql.js` | MySQL/InnoDB retry wrapper for errno 1213 |
| `TransferFundsSqlServer.java` | SQL Server locking shape and error 1205 classification |
| `results/postgresql-deadlock-lab.json` | Measured run cited by the article |
| `results/postgresql-deadlock-log-excerpt.txt` | Real PostgreSQL deadlock log excerpt captured with `log_lock_waits=on` |
