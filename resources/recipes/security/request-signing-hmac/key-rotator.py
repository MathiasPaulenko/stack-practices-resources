"""Version-tagged key rotation using the canonical HMAC contract."""

import hashlib
import hmac
import time

from hmac_core import canonical_string


class KeyRotator:
    """Rotate HMAC secrets; signatures carry their key version."""

    def __init__(self):
        self.keys: dict[str, dict] = {}
        self.active_version: str | None = None

    def add_key(self, version: str, secret: str, activate: bool = True):
        self.keys[version] = {"secret": secret, "created": time.time()}
        if activate:
            self.active_version = version

    def retire_key(self, version: str):
        self.keys.pop(version, None)
        if self.active_version == version:
            self.active_version = max(
                self.keys, key=lambda v: self.keys[v]["created"], default=None
            )

    def _canonical(self, method: str, path: str, body: str, timestamp: str) -> bytes:
        return canonical_string(method, path, "", timestamp, body.encode("utf-8")).encode("utf-8")

    def sign(self, method: str, path: str, body: str, timestamp: str) -> str:
        if not self.active_version:
            raise RuntimeError("No active signing key")
        secret = self.keys[self.active_version]["secret"]
        sig = hmac.new(secret.encode(), self._canonical(method, path, body, timestamp), hashlib.sha256).hexdigest()
        return f"{self.active_version}:{sig}"

    def verify(self, method: str, path: str, body: str, timestamp: str, signature: str) -> bool:
        version, _, received = signature.partition(":")
        info = self.keys.get(version)
        if not received or not info:
            return False
        expected = hmac.new(
            info["secret"].encode(), self._canonical(method, path, body, timestamp), hashlib.sha256
        ).hexdigest()
        return len(expected) == len(received) and hmac.compare_digest(received.lower(), expected)


if __name__ == "__main__":
    rot = KeyRotator()
    rot.add_key("v1", "secret-v1")
    ts = "2025-01-02T03:04:06Z"
    sig_v1 = rot.sign("POST", "/api/orders", "{}", ts)
    rot.add_key("v2", "secret-v2")
    sig_v2 = rot.sign("POST", "/api/orders", "{}", ts)
    print(sig_v1, "->", rot.verify("POST", "/api/orders", "{}", ts, sig_v1))
    print(sig_v2, "->", rot.verify("POST", "/api/orders", "{}", ts, sig_v2))
    rot.retire_key("v1")
    print("v1 after retire:", rot.verify("POST", "/api/orders", "{}", ts, sig_v1))
