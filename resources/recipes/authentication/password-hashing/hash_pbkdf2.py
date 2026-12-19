import hashlib
import hmac
import secrets

ITERATIONS = 600_000
KEY_LENGTH = 32
DIGEST = "sha256"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac(
        DIGEST, password.encode("utf-8"), salt, ITERATIONS, dklen=KEY_LENGTH
    )
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${key.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iterations, salt_hex, key_hex = stored_hash.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(key_hex)
        derived = hashlib.pbkdf2_hmac(
            DIGEST,
            password.encode("utf-8"),
            salt,
            int(iterations),
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except (ValueError, TypeError):
        return False


if __name__ == "__main__":
    stored = hash_password("supersecret")
    print(f"stored format: pbkdf2_sha256${ITERATIONS}$<128-bit-salt>$<256-bit-key>")
    print(f"verify correct: {verify_password('supersecret', stored)}")
    print(f"verify wrong: {verify_password('wrong-password', stored)}")
