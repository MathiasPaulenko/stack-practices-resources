"""Vault client for short-lived database credentials.

Authenticates with AppRole (machine identity) and exposes helpers to
request, renew and revoke database leases via hvac.
"""

import os
from typing import TypedDict

import hvac


class DBCredentials(TypedDict):
    username: str
    password: str
    lease_id: str
    lease_duration: int


class VaultClient:
    """Vault client with AppRole authentication and credential caching."""

    def __init__(self, vault_addr: str, role_id: str, secret_id: str):
        self.client = hvac.Client(url=vault_addr)
        self._authenticate(role_id, secret_id)
        self._cached_creds: DBCredentials | None = None

    def _authenticate(self, role_id: str, secret_id: str):
        resp = self.client.auth.approle.login(role_id=role_id, secret_id=secret_id)
        self.client.token = resp["auth"]["client_token"]

    def get_db_credentials(self, role: str = "app") -> DBCredentials:
        resp = self.client.read(f"database/creds/{role}")
        creds = DBCredentials(
            username=resp["data"]["username"],
            password=resp["data"]["password"],
            lease_id=resp["lease_id"],
            lease_duration=resp["lease_duration"],
        )
        self._cached_creds = creds
        return creds

    def renew_lease(self, lease_id: str, increment: int = 3600):
        self.client.sys.renew_lease(lease_id=lease_id, increment=increment)

    def revoke_lease(self, lease_id: str):
        self.client.sys.revoke_lease(lease_id=lease_id)


def authenticate_kubernetes(
    vault_addr: str,
    role: str,
    jwt_path: str = "/var/run/secrets/kubernetes.io/serviceaccount/token",
) -> hvac.Client:
    """Authenticate to Vault using the pod's service account token."""
    client = hvac.Client(url=vault_addr)
    with open(jwt_path, "r") as f:
        jwt = f.read().strip()
    resp = client.auth.kubernetes.login(role=role, jwt=jwt)
    client.token = resp["auth"]["client_token"]
    return client


if __name__ == "__main__":
    vault = VaultClient(
        vault_addr=os.environ["VAULT_ADDR"],
        role_id=os.environ["VAULT_ROLE_ID"],
        secret_id=os.environ["VAULT_SECRET_ID"],
    )
    creds = vault.get_db_credentials()
    print(f"Got user {creds['username']} (lease {creds['lease_id']}, ttl {creds['lease_duration']}s)")
    vault.revoke_lease(creds["lease_id"])
    print("Lease revoked")
