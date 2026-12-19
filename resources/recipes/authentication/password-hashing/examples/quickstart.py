import hashlib
import hmac
import secrets

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

argon2_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)


def bcrypt_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def bcrypt_verify(password: str, stored_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("ascii"))
    except ValueError:
        return False


def argon2_hash(password: str) -> str:
    return argon2_hasher.hash(password)


def argon2_verify(password: str, stored_hash: str) -> bool:
    try:
        return argon2_hasher.verify(stored_hash, password)
    except (InvalidHashError, VerifyMismatchError, VerificationError):
        return False


def pbkdf2_hash(password: str, iterations: int = 600_000) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=32)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${key.hex()}"


def pbkdf2_verify(password: str, stored_hash: str) -> bool:
    try:
        scheme, iterations, salt_hex, key_hex = stored_hash.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        expected = bytes.fromhex(key_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


if __name__ == "__main__":
    password = "supersecret"
    checks = [
        ("bcrypt", bcrypt_hash, bcrypt_verify),
        ("argon2id", argon2_hash, argon2_verify),
        ("pbkdf2", pbkdf2_hash, pbkdf2_verify),
    ]
    for name, hash_function, verify_function in checks:
        stored = hash_function(password)
        print(f"{name}: correct={verify_function(password, stored)} wrong={verify_function('wrong-password', stored)}")
