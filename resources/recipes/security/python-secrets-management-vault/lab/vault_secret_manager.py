"""Thread-safe Vault credential wrapper: cache, renew-at-use, re-fetch on failure.

Corrected version of the pattern circulating in most tutorials:
- renewal honours what vault actually grants, not the requested increment
- a failed renewal re-fetches instead of handing out dead credentials
- revocation errors are logged, not swallowed
"""
import logging
import threading
import time
from dataclasses import dataclass

import hvac

log = logging.getLogger(__name__)

RENEWAL_MARGIN_S = 60


@dataclass
class LeaseCredential:
    username: str
    password: str
    lease_id: str
    expires_at: float


class VaultSecretManager:
    def __init__(self, client: hvac.Client, role: str = "app-readonly"):
        self.client = client
        self.role = role
        self._lock = threading.Lock()
        self._cred: LeaseCredential | None = None

    def _fetch(self) -> LeaseCredential:
        resp = self.client.read(f"database/creds/{self.role}")
        return LeaseCredential(
            username=resp["data"]["username"],
            password=resp["data"]["password"],
            lease_id=resp["lease_id"],
            expires_at=time.monotonic() + resp["lease_duration"],
        )

    def _renew(self, cred: LeaseCredential) -> LeaseCredential | None:
        try:
            renewal = self.client.sys.renew_lease(cred.lease_id)
        except hvac.exceptions.VaultError as exc:
            log.warning("lease renewal failed for %s: %s — refetching", cred.lease_id, exc)
            return None
        granted = renewal.get("lease_duration", 0)
        if granted <= RENEWAL_MARGIN_S:
            log.warning("renewal granted only %ds — treating as unusable, refetching", granted)
            return None
        cred.expires_at = time.monotonic() + granted
        return cred

    def get_db_credentials(self) -> tuple[str, str]:
        """Return live (username, password). Renews near expiry, refetches on failure.

        Never returns a credential past its expiry margin: if renewal fails the
        lease is dropped and a fresh credential is minted instead.
        """
        with self._lock:
            if self._cred is None:
                self._cred = self._fetch()
            elif time.monotonic() > self._cred.expires_at - RENEWAL_MARGIN_S:
                renewed = self._renew(self._cred)
                self._cred = renewed if renewed is not None else self._fetch()
            return self._cred.username, self._cred.password

    @property
    def lease_id(self) -> str | None:
        return self._cred.lease_id if self._cred else None

    def close(self) -> None:
        with self._lock:
            if self._cred is not None:
                try:
                    self.client.sys.revoke_lease(self._cred.lease_id)
                except hvac.exceptions.VaultError as exc:
                    log.error("failed to revoke lease %s: %s", self._cred.lease_id, exc)
                finally:
                    self._cred = None
