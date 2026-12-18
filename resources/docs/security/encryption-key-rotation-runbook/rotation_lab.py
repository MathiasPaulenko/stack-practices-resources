"""Reproducible local drill for encryption key rotation runbooks.

The lab models envelope encryption with versioned key-encryption keys. It uses
synthetic keys and a local SQLite database only; nothing here is suitable for
production key storage.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_SIZE = 12
KEY_SIZE = 32


class RotationInterrupted(Exception):
    """Raised when the drill intentionally crashes during a batch."""

    def __init__(self, committed: int, rolled_back: int) -> None:
        super().__init__(
            f"rotation interrupted with {committed} committed rows and "
            f"{rolled_back} rolled-back row updates"
        )
        self.committed = committed
        self.rolled_back = rolled_back


class RetirementBlocked(Exception):
    """Raised when a key still protects ciphertexts."""

    def __init__(self, version: str, remaining: int) -> None:
        super().__init__(f"{version} still protects {remaining} rows")
        self.version = version
        self.remaining = remaining


class KeyUnavailable(Exception):
    """Raised when ciphertext cannot be decrypted with the local keyring."""


@dataclass(frozen=True)
class RotationResult:
    committed: int
    batches: int
    remaining: int


@dataclass(frozen=True)
class VerificationResult:
    passed: int
    failed: int
    sampled: int


class _SimulatedCrash(Exception):
    pass


def _encrypt(key: bytes, plaintext: bytes) -> bytes:
    nonce = os.urandom(NONCE_SIZE)
    return nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def _decrypt(key: bytes, ciphertext: bytes) -> bytes:
    nonce = ciphertext[:NONCE_SIZE]
    payload = ciphertext[NONCE_SIZE:]
    return AESGCM(key).decrypt(nonce, payload, None)


def _new_key() -> str:
    return os.urandom(KEY_SIZE).hex()


def load_keyring(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_keyring(path: Path, keyring: dict) -> None:
    path.write_text(json.dumps(keyring, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY,
            payload BLOB NOT NULL,
            wrapped_dek BLOB NOT NULL,
            key_version TEXT NOT NULL
        )
        """
    )
    return conn


def initialize_lab(db_path: Path, keyring_path: Path, record_count: int) -> None:
    if record_count < 1:
        raise ValueError("record_count must be positive")
    if db_path.exists():
        raise FileExistsError(f"database already exists: {db_path}")
    if keyring_path.exists():
        raise FileExistsError(f"keyring already exists: {keyring_path}")

    keyring = {
        "active_version": "key_v1",
        "keys": {
            "key_v1": {"material": _new_key(), "status": "active"},
        },
    }
    save_keyring(keyring_path, keyring)

    conn = _connect(db_path)
    try:
        key = bytes.fromhex(keyring["keys"]["key_v1"]["material"])
        with conn:
            for record_id in range(1, record_count + 1):
                dek = os.urandom(KEY_SIZE)
                payload = _encrypt(dek, f"synthetic-record-{record_id}".encode("utf-8"))
                wrapped_dek = _encrypt(key, dek)
                conn.execute(
                    "INSERT INTO records (id, payload, wrapped_dek, key_version) VALUES (?, ?, ?, ?)",
                    (record_id, payload, wrapped_dek, "key_v1"),
                )
    finally:
        conn.close()


def _key_material(keyring: dict, version: str) -> bytes:
    metadata = keyring["keys"].get(version)
    if metadata is None or metadata.get("status") == "retired" or not metadata.get("material"):
        raise KeyUnavailable(f"key material unavailable for {version}")
    return bytes.fromhex(metadata["material"])


def decrypt_row(keyring: dict, row: tuple[int, bytes, bytes, str]) -> bytes:
    record_id, payload, wrapped_dek, key_version = row
    try:
        kek = _key_material(keyring, key_version)
        dek = _decrypt(kek, wrapped_dek)
        return _decrypt(dek, payload)
    except Exception as exc:
        raise KeyUnavailable(f"record {record_id} cannot be decrypted") from exc


def key_counts(db_path: Path) -> dict[str, int]:
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT key_version, COUNT(*) FROM records GROUP BY key_version ORDER BY key_version"
        ).fetchall()
        return {version: count for version, count in rows}
    finally:
        conn.close()


def _ensure_rotation_versions(keyring_path: Path, old_version: str, new_version: str) -> None:
    keyring = load_keyring(keyring_path)
    keys = keyring.setdefault("keys", {})
    if old_version not in keys:
        raise KeyUnavailable(f"unknown old key version: {old_version}")
    if new_version not in keys:
        keys[new_version] = {"material": _new_key(), "status": "active"}
    else:
        keys[new_version]["status"] = "active"
        if not keys[new_version].get("material"):
            keys[new_version]["material"] = _new_key()
    keys[old_version]["status"] = "decrypt_only"
    keyring["active_version"] = new_version
    save_keyring(keyring_path, keyring)


def rotate_keys(
    db_path: Path,
    keyring_path: Path,
    old_version: str,
    new_version: str,
    batch_size: int = 250,
    stop_after: int | None = None,
) -> RotationResult:
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    if stop_after is not None and stop_after < 1:
        raise ValueError("stop_after must be positive")

    _ensure_rotation_versions(keyring_path, old_version, new_version)
    keyring = load_keyring(keyring_path)
    old_key = _key_material(keyring, old_version)
    new_key = _key_material(keyring, new_version)

    conn = _connect(db_path)
    committed = 0
    batches = 0
    attempted_total = 0
    try:
        while True:
            rows = conn.execute(
                "SELECT id, payload, wrapped_dek, key_version FROM records "
                "WHERE key_version = ? ORDER BY id LIMIT ?",
                (old_version, batch_size),
            ).fetchall()
            if not rows:
                break

            attempted_in_batch = 0
            try:
                with conn:
                    for row in rows:
                        record_id, _payload, wrapped_dek, _version = row
                        dek = _decrypt(old_key, wrapped_dek)
                        rewrapped = _encrypt(new_key, dek)
                        conn.execute(
                            "UPDATE records SET wrapped_dek = ?, key_version = ? "
                            "WHERE id = ? AND key_version = ?",
                            (rewrapped, new_version, record_id, old_version),
                        )
                        attempted_in_batch += 1
                        attempted_total += 1
                        if stop_after is not None and attempted_total >= stop_after:
                            raise _SimulatedCrash()
                committed += len(rows)
                batches += 1
            except _SimulatedCrash:
                raise RotationInterrupted(committed=committed, rolled_back=attempted_in_batch) from None
    finally:
        conn.close()

    remaining = key_counts(db_path).get(old_version, 0)
    return RotationResult(committed=committed, batches=batches, remaining=remaining)


def retire_key(db_path: Path, keyring_path: Path, version: str, force: bool = False) -> None:
    remaining = key_counts(db_path).get(version, 0)
    if remaining and not force:
        raise RetirementBlocked(version, remaining)

    keyring = load_keyring(keyring_path)
    if version not in keyring["keys"]:
        raise KeyUnavailable(f"unknown key version: {version}")
    keyring["keys"][version]["status"] = "retired"
    keyring["keys"][version]["material"] = None
    save_keyring(keyring_path, keyring)


def verify_sample(db_path: Path, keyring_path: Path, sample_size: int = 5) -> VerificationResult:
    if sample_size < 1:
        raise ValueError("sample_size must be positive")
    keyring = load_keyring(keyring_path)
    conn = _connect(db_path)
    passed = 0
    failed = 0
    try:
        rows = conn.execute(
            "SELECT id, payload, wrapped_dek, key_version FROM records ORDER BY id LIMIT ?",
            (sample_size,),
        ).fetchall()
        for row in rows:
            try:
                decrypt_row(keyring, row)
                passed += 1
            except KeyUnavailable:
                failed += 1
    finally:
        conn.close()
    return VerificationResult(passed=passed, failed=failed, sampled=passed + failed)


def jwks_overlap_seconds(cache_ttl: int, token_lifetime: int, clock_skew: int) -> int:
    values = (cache_ttl, token_lifetime, clock_skew)
    if any(value < 0 for value in values):
        raise ValueError("cache_ttl, token_lifetime, and clock_skew must be non-negative")
    return cache_ttl + token_lifetime + clock_skew


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return parsed


def _non_negative_int(value: str) -> int:
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="create a fresh SQLite/keyring lab")
    init_parser.add_argument("--db", type=Path, required=True)
    init_parser.add_argument("--keyring", type=Path, required=True)
    init_parser.add_argument("--records", type=_positive_int, default=1000)

    rotate_parser = subparsers.add_parser("rotate", help="rewrap records to a new key version")
    rotate_parser.add_argument("--db", type=Path, required=True)
    rotate_parser.add_argument("--keyring", type=Path, required=True)
    rotate_parser.add_argument("--old-version", default="key_v1")
    rotate_parser.add_argument("--new-version", default="key_v2")
    rotate_parser.add_argument("--batch-size", type=_positive_int, default=250)
    rotate_parser.add_argument("--stop-after", type=_positive_int)

    status_parser = subparsers.add_parser("status", help="count rows by key version")
    status_parser.add_argument("--db", type=Path, required=True)

    verify_parser = subparsers.add_parser("verify", help="decrypt a sample of rows")
    verify_parser.add_argument("--db", type=Path, required=True)
    verify_parser.add_argument("--keyring", type=Path, required=True)
    verify_parser.add_argument("--sample", type=_positive_int, default=5)

    retire_parser = subparsers.add_parser("retire", help="retire a key version after migration")
    retire_parser.add_argument("--db", type=Path, required=True)
    retire_parser.add_argument("--keyring", type=Path, required=True)
    retire_parser.add_argument("--version", default="key_v1")
    retire_parser.add_argument("--force", action="store_true", help="drill-only unsafe retirement")

    jwks_parser = subparsers.add_parser("jwks-overlap", help="calculate a JWKS overlap window")
    jwks_parser.add_argument("--cache-ttl", type=_non_negative_int, required=True)
    jwks_parser.add_argument("--token-lifetime", type=_non_negative_int, required=True)
    jwks_parser.add_argument("--clock-skew", type=_non_negative_int, default=0)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        if args.command == "init":
            initialize_lab(args.db, args.keyring, args.records)
            print(f"initialized records={args.records} active_version=key_v1")
            return 0

        if args.command == "rotate":
            try:
                result = rotate_keys(
                    args.db,
                    args.keyring,
                    args.old_version,
                    args.new_version,
                    batch_size=args.batch_size,
                    stop_after=args.stop_after,
                )
            except RotationInterrupted as exc:
                print(
                    f"interrupted during batch; committed rows={exc.committed} "
                    f"rolled_back={exc.rolled_back}"
                )
                return 2
            print(
                f"committed rows={result.committed} batches={result.batches} "
                f"remaining_{args.old_version}={result.remaining}"
            )
            return 0

        if args.command == "status":
            for version, count in key_counts(args.db).items():
                print(f"{version} {count}")
            return 0

        if args.command == "verify":
            result = verify_sample(args.db, args.keyring, args.sample)
            verdict = "PASS" if result.failed == 0 else "FAIL"
            print(f"{verdict} decrypted {result.passed}/{result.sampled} sampled rows")
            return 0 if result.failed == 0 else 1

        if args.command == "retire":
            try:
                retire_key(args.db, args.keyring, args.version, force=args.force)
            except RetirementBlocked as exc:
                print(
                    f"BLOCKED {exc.version} still protects {exc.remaining} rows; "
                    "retirement refused"
                )
                return 1
            remaining = key_counts(args.db).get(args.version, 0)
            print(f"retired {args.version}; remaining ciphertexts={remaining}")
            return 0

        if args.command == "jwks-overlap":
            seconds = jwks_overlap_seconds(args.cache_ttl, args.token_lifetime, args.clock_skew)
            print(f"conservative_overlap_seconds={seconds}")
            print(f"conservative_overlap_minutes={seconds / 60:g}")
            return 0
    except (FileExistsError, KeyUnavailable, ValueError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
