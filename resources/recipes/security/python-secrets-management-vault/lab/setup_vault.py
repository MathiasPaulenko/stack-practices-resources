"""Idempotent lab setup: KV mount, database engine, role, policy, AppRole."""
import hvac
from waitready import wait_vault, wait_postgres

CREATION_STATEMENTS = """
CREATE ROLE "{{name}}" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}';
GRANT SELECT ON ALL TABLES IN SCHEMA public TO "{{name}}";
"""

def main() -> None:
    wait_postgres()
    client = wait_vault("http://vault:8200")
    client.token = "root"

    engines = client.sys.list_mounted_secrets_engines()["data"]
    if "database/" not in engines:
        client.sys.enable_secrets_engine(backend_type="database", path="database")
        print("enabled database engine")
    else:
        print("database engine already enabled")

    client.write(
        "database/config/appdb",
        plugin_name="postgresql-database-plugin",
        allowed_roles="app-readonly",
        connection_url="postgresql://{{username}}:{{password}}@postgres:5432/appdb?sslmode=disable",
        username="postgres",
        password="postgres-admin-pw",
    )
    client.write(
        "database/roles/app-readonly",
        db_name="appdb",
        creation_statements=CREATION_STATEMENTS,
        default_ttl="5m",
        max_ttl="30m",
    )
    print("configured database engine + role app-readonly (default_ttl=5m)")

    client.sys.create_or_update_policy(
        name="app-readonly",
        policy=(
            'path "database/creds/app-readonly" { capabilities = ["read"] }\n'
            'path "secret/data/app/*" { capabilities = ["read"] }\n'
        ),
    )
    mounts = client.sys.list_auth_methods()["data"]
    if "approle/" not in mounts:
        client.sys.enable_auth_method(method_type="approle")
    client.write("auth/approle/role/app", token_policies="app-readonly", token_ttl="10m", token_max_ttl="30m")
    print("policy app-readonly + approle role app configured")

    client.secrets.kv.v2.create_or_update_secret(
        path="app/payments", secret={"stripe_key": "sk_test_lab_123", "webhook_secret": "whsec_lab_456"}
    )
    print("seeded KV v2 secret secret/app/payments")

if __name__ == "__main__":
    main()
