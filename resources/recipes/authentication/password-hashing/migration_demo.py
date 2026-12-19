import argparse
import hashlib
import hmac
import json
from pathlib import Path

from hash_argon2 import hash_password, verify_password

PASSWORD = "correct horse battery staple"
LEGACY_MD5 = hashlib.md5(PASSWORD.encode("utf-8")).hexdigest()


def verify_and_migrate(password: str, stored_hash: str) -> tuple[bool, str]:
    if stored_hash.startswith("md5$"):
        candidate = hashlib.md5(password.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(candidate, stored_hash.removeprefix("md5$")):
            return False, stored_hash
        return True, hash_password(password)

    if verify_password(password, stored_hash):
        return True, stored_hash
    return False, stored_hash


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    stored = f"md5${LEGACY_MD5}"
    valid, migrated = verify_and_migrate(PASSWORD, stored)
    wrong_valid, wrong_stored = verify_and_migrate("wrong-password", stored)

    dummy_hash = hash_password("dummy-password-for-missing-user")
    missing_user_dummy_verify = verify_password("wrong-password", dummy_hash) is False

    result = {
        "legacy_verified": valid,
        "migrated_format": migrated,
        "wrong_password_rejected": not wrong_valid and wrong_stored == stored,
        "missing_user_dummy_verify": missing_user_dummy_verify,
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
