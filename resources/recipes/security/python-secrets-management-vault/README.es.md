# HashiCorp Vault + Python — laboratorio verificado del ciclo de vida

Laboratorio de evidencia ejecutable para la receta de StackPractices
[Gestiona secretos de aplicación con HashiCorp Vault y Python](https://stackpractices.com/es/recipes/python-secrets-management-vault/).

Cada salida mostrada en la página la producen los scripts de `lab/` contra un
Vault dev real y PostgreSQL 16, y queda commiteada en `evidence/`.

## Estructura

- `docker-compose.yml` — Vault 1.18 dev + PostgreSQL 16 + runner Python
- `lab/setup_vault.py` — setup idempotente: engine database, role, policy, AppRole, seed KV
- `lab/exp_kv.py` — versionado KV v2, soft-delete, undelete → `evidence/kv_versioning.txt`
- `lab/exp_lifecycle.py` — ciclo de vida de credenciales dinámicas con evidencia en `pg_roles` → `evidence/lifecycle.txt`
- `lab/exp_failures.py` — credenciales revocadas, tokens expirados → `evidence/failures.txt`
- `lab/exp_vault_down.py` — comportamiento con Vault caído → `evidence/vault_down.txt`
- `lab/exp_pool_reload.py` — rotación de credenciales en un pool SQLAlchemy, patrón ingenuo vs correcto → `evidence/pool_reload.txt`
- `lab/exp_churn.py` — latencia de generación de credenciales, n=30 → `evidence/churn.txt` / `churn.json`
- `lab/exp_metrics.py` — scrape real de `/v1/sys/metrics` → `evidence/metrics_excerpt.txt` / `metrics_full.txt`
- `lab/exp_approle.py` — login AppRole y límite de policy → `evidence/approle.txt`
- `lab/exp_pool_timeline.py` — timing por query durante una rotación en vivo, carril ingenuo vs creator → `evidence/pool_timeline.json`
- `lab/exp_lease_leak.py` — fuga de leases en crash loop scrapeada en vivo de `vault_expire_num_leases` → `evidence/lease_leak.txt` / `lease_leak.json`
- `lab/demo_revoke.py` — demo en vivo con pausas del experimento de revocación (la grabación de terminal de la receta) → `evidence/revoke_demo.cast`
- `lab/vault_secret_manager.py` — wrapper thread-safe: renueva en uso, re-fetch al fallar
- `lab/test_vault.py` — tests de integración contra el lab → `evidence/pytest_output.txt`

## Ejecutarlo

```bash
docker compose up -d --build
docker compose exec lab python setup_vault.py
docker compose exec lab python exp_lifecycle.py
docker compose exec lab python -m pytest test_vault.py -v
```

Para el experimento de Vault caído: ejecuta la fase 1, para el contenedor, ejecuta la fase 2:

```bash
docker compose exec lab python exp_vault_down.py
docker compose stop vault
docker compose exec lab python exp_vault_down.py --phase2
docker compose start vault
```

Ojo: el dev server guarda todo en memoria — reiniciar Vault borra la configuración
del engine, así que re-ejecuta `setup_vault.py` tras cada reinicio.

## Entorno de la evidencia commiteada

Capturada el 2026-12-09 con Vault 1.18.5 (modo dev), PostgreSQL 16 (alpine),
Python 3.12, hvac 2.3.0, SQLAlchemy 2.0.36, psycopg2 2.9.10 en Docker Desktop.
Las latencias son de laboratorio de un solo nodo — orientativas en orden de magnitud, no benchmarks.
