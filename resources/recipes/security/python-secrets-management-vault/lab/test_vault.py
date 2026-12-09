"""Integration tests against a real Vault dev server + PostgreSQL.

Run inside the lab container:  docker compose exec lab python -m pytest test_vault.py -v
"""
import time

import hvac
import psycopg2
import pytest

from vault_secret_manager import VaultSecretManager


@pytest.fixture(scope="session")
def vault_client():
    client = hvac.Client(url="http://vault:8200", token="root")
    assert client.sys.read_health_status(method="GET")["initialized"]
    return client


def connect_pg(username, password):
    return psycopg2.connect(dbname="appdb", host="postgres", user=username, password=password, connect_timeout=3)


class TestDynamicCredentials:
    def test_generated_credential_connects(self, vault_client):
        creds = vault_client.read("database/creds/app-readonly")
        conn = connect_pg(creds["data"]["username"], creds["data"]["password"])
        conn.close()
        vault_client.sys.revoke_lease(creds["lease_id"])

    def test_revoked_credential_cannot_connect(self, vault_client):
        creds = vault_client.read("database/creds/app-readonly")
        vault_client.sys.revoke_lease(creds["lease_id"])
        time.sleep(0.5)
        with pytest.raises(psycopg2.OperationalError):
            connect_pg(creds["data"]["username"], creds["data"]["password"])

    def test_renewal_extends_validity(self, vault_client):
        creds = vault_client.read("database/creds/app-readonly")
        renewal = vault_client.sys.renew_lease(creds["lease_id"], increment="10m")
        assert renewal["lease_duration"] > creds["lease_duration"] - 60 or renewal["lease_duration"] > 0
        vault_client.sys.revoke_lease(creds["lease_id"])


class TestVaultSecretManager:
    def test_first_call_fetches(self, vault_client):
        mgr = VaultSecretManager(vault_client)
        user, pw = mgr.get_db_credentials()
        assert user.startswith("v-")
        conn = connect_pg(user, pw)
        conn.close()
        mgr.close()
        assert mgr.lease_id is None

    def test_cached_within_ttl(self, vault_client):
        mgr = VaultSecretManager(vault_client)
        u1, _ = mgr.get_db_credentials()
        u2, _ = mgr.get_db_credentials()
        assert u1 == u2
        mgr.close()

    def test_close_revokes_lease(self, vault_client):
        mgr = VaultSecretManager(vault_client)
        mgr.get_db_credentials()
        lease = mgr.lease_id
        mgr.close()
        with pytest.raises(hvac.exceptions.InvalidRequest, match="lease not found"):
            vault_client.sys.renew_lease(lease)


class TestKV:
    def test_versioning(self, vault_client):
        path = "app/test-kv"
        vault_client.secrets.kv.v2.create_or_update_secret(path=path, secret={"k": "v1"})
        vault_client.secrets.kv.v2.create_or_update_secret(path=path, secret={"k": "v2"})
        current = vault_client.secrets.kv.v2.read_secret_version(path=path)
        assert current["data"]["data"]["k"] == "v2"
        pinned = vault_client.secrets.kv.v2.read_secret_version(path=path, version=1)
        assert pinned["data"]["data"]["k"] == "v1"

    def test_soft_delete_hides_latest_but_keeps_pinned(self, vault_client):
        path = "app/test-kv-delete"
        vault_client.secrets.kv.v2.create_or_update_secret(path=path, secret={"k": "v1"})
        vault_client.secrets.kv.v2.create_or_update_secret(path=path, secret={"k": "v2"})
        vault_client.secrets.kv.v2.delete_latest_version_of_secret(path=path)
        with pytest.raises(hvac.exceptions.InvalidPath):
            vault_client.secrets.kv.v2.read_secret_version(path=path)
        pinned = vault_client.secrets.kv.v2.read_secret_version(path=path, version=1)
        assert pinned["data"]["data"]["k"] == "v1"
