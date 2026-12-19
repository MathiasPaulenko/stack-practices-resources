from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# RFC 9106 low-memory profile: 64 MiB, 3 iterations, 4 lanes.
ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return ph.verify(stored_hash, password)
    except (InvalidHashError, VerifyMismatchError, VerificationError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    return ph.check_needs_rehash(stored_hash)


if __name__ == "__main__":
    stored = hash_password("supersecret")
    print(f"stored format: {stored.split('$')[3]} hash_len=32 salt_len=16")
    print(f"verify correct: {verify_password('supersecret', stored)}")
    print(f"verify wrong: {verify_password('wrong-password', stored)}")
    print(f"needs rehash: {needs_rehash(stored)}")
