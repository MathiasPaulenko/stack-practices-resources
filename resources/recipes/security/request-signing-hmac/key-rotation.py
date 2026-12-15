"""HMAC key rotation with an overlap window."""

import hashlib
import hmac
import time
from dataclasses import dataclass

from hmac_core import canonical_string


@dataclass
class KeyRotation:
    """Manage HMAC key rotation with overlap period."""

    current_key: str
    previous_key: str | None = None
    rotation_time: float = 0
    overlap_seconds: int = 3600

    def rotate(self, new_key: str):
        self.previous_key = self.current_key
        self.current_key = new_key
        self.rotation_time = time.time()

    def get_valid_keys(self) -> list[str]:
        keys = [self.current_key]
        if self.previous_key and self.previous_key != self.current_key:
            if time.time() - self.rotation_time < self.overlap_seconds:
                keys.append(self.previous_key)
        return keys

    def verify(
        self, signature: str, method: str, path: str, timestamp: str, body: str
    ) -> bool:
        body_bytes = body.encode("utf-8")
        canonical = canonical_string(method, path, "", timestamp, body_bytes).encode("utf-8")
        for key in self.get_valid_keys():
            expected = hmac.new(key.encode(), canonical, hashlib.sha256).hexdigest()
            if len(expected) == len(signature) and hmac.compare_digest(signature.lower(), expected):
                return True
        return False


if __name__ == "__main__":
    rotation = KeyRotation(current_key="secret-v1")
    rotation.rotate("secret-v2")
    print("valid keys now:", rotation.get_valid_keys())
