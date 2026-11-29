# Live Database Credentials with HashiCorp Vault

Runnable companion for the StackPractices recipe
[Live Database Credentials with HashiCorp Vault](https://stackpractices.com/recipes/vault-dynamic-credentials/).

## Contents

| File | What it does |
|---|---|
| `vault-setup.sh` | Enables the database secrets engine, wires Vault to PostgreSQL, creates read-only/read-write/migration roles, and rotates Vault's root DB password. |
| `vault_client.py` | `hvac` client with AppRole auth: request, renew and revoke database leases. Includes a Kubernetes service-account auth helper. |
| `connection_pool.mjs` | `node-vault` + `pg` pool that rebuilds itself before the lease expires, falls back to cached credentials, and revokes the lease on `SIGTERM`. |
| `docker-compose.yml` | Vault dev server + PostgreSQL for local testing. |

## Quick start

```bash
docker compose up -d
export VAULT_ADDR=http://localhost:8200
export VAULT_TOKEN=dev-root-token
./vault-setup.sh

# Node
npm install && npm start

# Python (AppRole — configure an AppRole first; see the recipe)
pip install -r requirements.txt
VAULT_ROLE_ID=... VAULT_SECRET_ID=... python vault_client.py
```

Dev mode makes Vault a single point of failure — run HA with Raft storage for anything real.
