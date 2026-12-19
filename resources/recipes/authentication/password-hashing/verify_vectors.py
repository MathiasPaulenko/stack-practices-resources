import hashlib
from pathlib import Path

import bcrypt
from argon2 import PasswordHasher

ROOT = Path(__file__).resolve().parent


def load_vectors() -> dict[str, str]:
    rows = {}
    for line in (ROOT / "vectors.properties").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            key, value = line.split("=", 1)
            rows[key] = value
    return rows


def main() -> None:
    vectors = load_vectors()
    c1 = hashlib.pbkdf2_hmac("sha1", b"password", b"salt", 1, dklen=20).hex()
    c2 = hashlib.pbkdf2_hmac("sha1", b"password", b"salt", 2, dklen=20).hex()
    sha256 = hashlib.pbkdf2_hmac(
        "sha256",
        vectors["password"].encode(),
        bytes.fromhex(vectors["pbkdf2.sha256.salt.hex"]),
        int(vectors["pbkdf2.sha256.iterations"]),
        dklen=32,
    ).hex()
    bcrypt_ok = bcrypt.checkpw(
        vectors["password"].encode(), vectors["bcrypt.fixture"].encode()
    )
    argon2_ok = PasswordHasher().verify(
        vectors["argon2id.fixture"], vectors["password"]
    )

    print(f"pbkdf2_rfc6070_c1={'pass' if c1 == vectors['pbkdf2.rfc6070.c1.sha1'] else 'fail'}")
    print(f"pbkdf2_rfc6070_c2={'pass' if c2 == vectors['pbkdf2.rfc6070.c2.sha1'] else 'fail'}")
    print(f"pbkdf2_sha256_vector={'pass' if sha256 == vectors['pbkdf2.sha256.key.hex'] else 'fail'}")
    print(f"bcrypt_fixture_verify={'pass' if bcrypt_ok else 'fail'}")
    print(f"argon2id_fixture_verify={'pass' if argon2_ok else 'fail'}")


if __name__ == "__main__":
    main()
