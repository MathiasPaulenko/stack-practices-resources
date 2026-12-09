# HashiCorp Vault + Python — verified lifecycle lab

Runnable evidence lab for the StackPractices recipe
[Manage Application Secrets with HashiCorp Vault and Python](https://stackpractices.com/recipes/python-secrets-management-vault/).

Every output shown on the page is produced by the scripts in `lab/` against a real
Vault dev server and PostgreSQL 16, and committed under `evidence/`.

## Layout

- `docker-compose.yml` — Vault 1.18 dev server + PostgreSQL 16 + Python runner
- `lab/setup_vault.py` — idempotent setup: database engine, role, policy, AppRole, KV seed
- `lab/exp_kv.py` — KV v2 versioning, soft-delete, undelete → `evidence/kv_versioning.txt`
- `lab/exp_lifecycle.py` — dynamic credential lifecycle with `pg_roles` evidence → `evidence/lifecycle.txt`
- `lab/exp_failures.py` — revoked credentials, expired tokens → `evidence/failures.txt`
- `lab/exp_vault_down.py` — Vault outage behavior → `evidence/vault_down.txt`
- `lab/exp_pool_reload.py` — credential rotation through a SQLAlchemy pool, naive vs correct pattern → `evidence/pool_reload.txt`
- `lab/exp_churn.py` — credential generation latency, n=30 → `evidence/churn.txt` / `churn.json`
- `lab/exp_metrics.py` — real `/v1/sys/metrics` scrape → `evidence/metrics_excerpt.txt` / `metrics_full.txt`
- `lab/exp_approle.py` — AppRole login and policy boundary → `evidence/approle.txt`
- `lab/exp_pool_timeline.py` — per-query timing through a live rotation, naive vs creator lane → `evidence/pool_timeline.json`
- `lab/exp_lease_leak.py` — crash-loop lease leak scraped live from `vault_expire_num_leases` → `evidence/lease_leak.txt` / `lease_leak.json`
- `lab/demo_revoke.py` — paced live demo of the revocation experiment (the terminal recording on the recipe page) → `evidence/revoke_demo.cast`
- `lab/vault_secret_manager.py` — thread-safe wrapper: renew-at-use, re-fetch on failure
- `lab/test_vault.py` — integration tests against the live lab → `evidence/pytest_output.txt`

## Run it

```bash
docker compose up -d --build
docker compose exec lab python setup_vault.py
docker compose exec lab python exp_lifecycle.py
docker compose exec lab python -m pytest test_vault.py -v
```

For the Vault-outage experiment, run phase 1, stop the vault container, run phase 2:

```bash
docker compose exec lab python exp_vault_down.py
docker compose stop vault
docker compose exec lab python exp_vault_down.py --phase2
docker compose start vault
```

Note: the dev server stores everything in memory — restarting vault wipes the
engine configuration, so re-run `setup_vault.py` after a restart.

## Environment of the committed evidence

Captured 2026-12-09 with Vault 1.18.5 (dev mode), PostgreSQL 16 (alpine),
Python 3.12, hvac 2.3.0, SQLAlchemy 2.0.36, psycopg2 2.9.10 on Docker Desktop.
Latencies are single-node lab numbers — order-of-magnitude indicative, not benchmarks.
