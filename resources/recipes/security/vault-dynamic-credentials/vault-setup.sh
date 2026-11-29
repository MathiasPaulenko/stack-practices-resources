#!/usr/bin/env bash
# Provision Vault's database secrets engine for PostgreSQL.
# Requires: vault CLI, VAULT_ADDR and VAULT_TOKEN (dev mode: any token works,
# e.g. VAULT_DEV_ROOT_TOKEN_ID from `vault server -dev`).
set -euo pipefail

vault secrets enable database

# Point Vault at PostgreSQL with admin credentials it will use to create/drop roles.
vault write database/config/postgres \
  plugin_name=postgresql-database-plugin \
  allowed_roles="app,app-readonly,app-readwrite,app-migration" \
  connection_url="postgresql://{{username}}:{{password}}@localhost:5432/mydb" \
  username="vaultadmin" \
  password="vaultadmin-password"

# Base role: read-only, 1h default TTL.
vault write database/roles/app \
  db_name=postgres \
  creation_statements="CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}'; \
    GRANT SELECT ON ALL TABLES IN SCHEMA public TO \"{{name}}\";" \
  default_ttl="1h" \
  max_ttl="24h"

# Read-write role for application mutations.
vault write database/roles/app-readwrite \
  db_name=postgres \
  creation_statements="CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}'; \
    GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO \"{{name}}\";" \
  default_ttl="1h" \
  max_ttl="8h"

# Migration role: DDL privileges, tight TTL, always revoked right after use.
vault write database/roles/app-migration \
  db_name=postgres \
  creation_statements="CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}'; \
    GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO \"{{name}}\"; \
    GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO \"{{name}}\";" \
  default_ttl="15m" \
  max_ttl="1h"

# Rotate Vault's own root DB password so only Vault knows it.
vault write -force database/rotate-root/postgres

echo "Done. Request credentials with: vault read database/creds/app"
