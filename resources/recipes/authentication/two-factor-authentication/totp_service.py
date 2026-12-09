"""Production-shaped TOTP service with atomic replay protection.

The SQLite schema is deliberately small, but the important properties are the
same ones a Postgres or Redis implementation needs: shared state across
workers, atomic check-and-update operations, encrypted secrets, expiring
enrollment state, and single-use backup codes.
"""

from __future__ import annotations

import base64
import hashlib
import os
import secrets
import sqlite3
import time
from dataclasses import dataclass
from typing import Literal

import pyotp
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

VerifyStatus = Literal["accepted", "invalid", "replay", "rate_limited", "not_enabled"]


@dataclass(frozen=True)
class VerifyResult:
    status: VerifyStatus
    timecode: int | None = None

    @property
    def accepted(self) -> bool:
        return self.status == "accepted"


class TOTPService:
    """TOTP enrollment and verification service backed by SQLite."""

    RATE_LIMIT_ATTEMPTS = 5
    RATE_LIMIT_WINDOW_SECONDS = 300
    ENROLLMENT_TTL_SECONDS = 600
    CHALLENGE_TTL_SECONDS = 180

    def __init__(
        self,
        db_path: str = ":memory:",
        issuer: str = "StackPractices Demo",
        encryption_key: bytes | None = None,
    ) -> None:
        self.db_path = db_path
        self.issuer = issuer
        key_hex = os.environ.get("TOTP_ENCRYPTION_KEY")
        if encryption_key is not None:
            key = encryption_key
        elif key_hex:
            key = bytes.fromhex(key_hex)
        else:
            key = AESGCM.generate_key(bit_length=256)
        if len(key) != 32:
            raise ValueError("TOTP_ENCRYPTION_KEY must decode to 32 bytes")
        self._aesgcm = AESGCM(key)
        self._memory_connection: sqlite3.Connection | None = None
        if db_path == ":memory:":
            self._memory_connection = sqlite3.connect(":memory:", check_same_thread=False)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_connection is not None:
            return self._memory_connection
        conn = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn

    def _initialize(self) -> None:
        conn = self._connect()
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS pending_enrollments (
                user_id TEXT PRIMARY KEY,
                encrypted_secret BLOB NOT NULL,
                expires_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS totp_credentials (
                user_id TEXT PRIMARY KEY,
                encrypted_secret BLOB NOT NULL,
                enabled INTEGER NOT NULL,
                last_timecode INTEGER,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS backup_codes (
                user_id TEXT NOT NULL,
                code_hash TEXT NOT NULL,
                used_at INTEGER,
                PRIMARY KEY (user_id, code_hash)
            );
            CREATE TABLE IF NOT EXISTS verify_attempts (
                key TEXT PRIMARY KEY,
                window_start INTEGER NOT NULL,
                count INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS login_challenges (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                consumed_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event TEXT NOT NULL,
                user_id TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                details TEXT
            );
            """
        )
        if self._memory_connection is None:
            conn.close()

    def _encrypt(self, plaintext: str) -> bytes:
        nonce = os.urandom(12)
        return nonce + self._aesgcm.encrypt(nonce, plaintext.encode(), None)

    def _decrypt(self, payload: bytes) -> str:
        return self._aesgcm.decrypt(payload[:12], payload[12:], None).decode()

    @staticmethod
    def _hash_backup_code(code: str) -> str:
        normalized = code.replace("-", "").replace(" ", "").upper()
        return hashlib.sha256(normalized.encode("ascii")).hexdigest()

    @staticmethod
    def generate_backup_code() -> str:
        # 16 bytes = 128 bits. Base32 keeps it ASCII and avoiding '=' padding
        # makes it practical for manual entry.
        raw = base64.b32encode(os.urandom(16)).decode().rstrip("=")
        return "-".join(raw[i : i + 4] for i in range(0, len(raw), 4))

    def _audit(self, conn: sqlite3.Connection, event: str, user_id: str, details: str | None = None) -> None:
        conn.execute(
            "INSERT INTO audit_events(event, user_id, created_at, details) VALUES (?, ?, ?, ?)",
            (event, user_id, int(time.time()), details),
        )

    def enroll(self, user_id: str, email: str) -> dict[str, str]:
        """Create a pending enrollment. 2FA is not enabled until confirm()."""
        secret = pyotp.random_base32()
        uri = pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=self.issuer)
        expires_at = int(time.time()) + self.ENROLLMENT_TTL_SECONDS
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "REPLACE INTO pending_enrollments(user_id, encrypted_secret, expires_at) VALUES (?, ?, ?)",
                    (user_id, self._encrypt(secret), expires_at),
                )
                self._audit(conn, "totp.enroll.started", user_id)
        finally:
            if self._memory_connection is None:
                conn.close()
        return {
            "provisioning_uri": uri,
            "manual_entry_key": " ".join(secret[i : i + 4] for i in range(0, len(secret), 4)),
            "expires_at": str(expires_at),
        }

    def confirm(self, user_id: str, token: str, for_time: int | float | None = None) -> dict:
        """Enable 2FA only after the first valid code and return backup codes once."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT encrypted_secret, expires_at FROM pending_enrollments WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if row is None or row[1] < int(time.time()):
                conn.execute("ROLLBACK")
                return {"enabled": False, "reason": "no_pending_enrollment"}

            secret = self._decrypt(row[0])
            try:
                timecode = pyotp.TOTP(secret).verify_and_get_timecode(
                    token, for_time=for_time, valid_window=1
                )
            except pyotp.OTPVerificationError:
                conn.execute("ROLLBACK")
                return {"enabled": False, "reason": "invalid_code"}

            backup_codes = [self.generate_backup_code() for _ in range(10)]
            conn.execute(
                "REPLACE INTO totp_credentials(user_id, encrypted_secret, enabled, last_timecode, created_at) VALUES (?, ?, 1, ?, ?)",
                (user_id, row[0], timecode, int(time.time())),
            )
            conn.execute("DELETE FROM pending_enrollments WHERE user_id = ?", (user_id,))
            conn.executemany(
                "INSERT INTO backup_codes(user_id, code_hash, used_at) VALUES (?, ?, NULL)",
                [(user_id, self._hash_backup_code(code)) for code in backup_codes],
            )
            self._audit(conn, "totp.enroll.confirmed", user_id)
            conn.execute("COMMIT")
            return {"enabled": True, "backup_codes": backup_codes}
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            if self._memory_connection is None:
                conn.close()

    def create_challenge(self, user_id: str) -> str:
        """Create the short-lived second-factor challenge issued after password verification."""
        challenge_id = secrets.token_urlsafe(24)
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "INSERT INTO login_challenges(id, user_id, expires_at) VALUES (?, ?, ?)",
                    (challenge_id, user_id, int(time.time()) + self.CHALLENGE_TTL_SECONDS),
                )
        finally:
            if self._memory_connection is None:
                conn.close()
        return challenge_id

    def consume_challenge(self, challenge_id: str, user_id: str) -> bool:
        conn = self._connect()
        try:
            with conn:
                cur = conn.execute(
                    """
                    UPDATE login_challenges
                    SET consumed_at = ?
                    WHERE id = ? AND user_id = ? AND consumed_at IS NULL AND expires_at >= ?
                    """,
                    (int(time.time()), challenge_id, user_id, int(time.time())),
                )
            return cur.rowcount == 1
        finally:
            if self._memory_connection is None:
                conn.close()

    def _consume_rate_limit(self, key: str, now: int | None = None) -> bool:
        now = int(time.time()) if now is None else now
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT window_start, count FROM verify_attempts WHERE key = ?", (key,)
            ).fetchone()
            if row is None or now - row[0] >= self.RATE_LIMIT_WINDOW_SECONDS:
                conn.execute(
                    "REPLACE INTO verify_attempts(key, window_start, count) VALUES (?, ?, 1)",
                    (key, now),
                )
                conn.execute("COMMIT")
                return True
            if row[1] >= self.RATE_LIMIT_ATTEMPTS:
                conn.execute("ROLLBACK")
                return False
            conn.execute("UPDATE verify_attempts SET count = count + 1 WHERE key = ?", (key,))
            conn.execute("COMMIT")
            return True
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            if self._memory_connection is None:
                conn.close()

    def _burn_backup_code(self, conn: sqlite3.Connection, user_id: str, token: str) -> bool:
        cur = conn.execute(
            """
            UPDATE backup_codes
            SET used_at = ?
            WHERE user_id = ? AND code_hash = ? AND used_at IS NULL
            """,
            (int(time.time()), user_id, self._hash_backup_code(token)),
        )
        return cur.rowcount == 1

    def verify(
        self,
        user_id: str,
        token: str,
        rate_limit_key: str | None = None,
        for_time: int | float | None = None,
    ) -> VerifyResult:
        """Verify a TOTP or backup code without accepting the same TOTP twice."""
        key = rate_limit_key or user_id
        if not self._consume_rate_limit(key, now=int(for_time) if for_time is not None else None):
            return VerifyResult("rate_limited")

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT encrypted_secret, last_timecode FROM totp_credentials WHERE user_id = ? AND enabled = 1",
                (user_id,),
            ).fetchone()
            if row is None:
                conn.execute("ROLLBACK")
                return VerifyResult("not_enabled")

            if self._burn_backup_code(conn, user_id, token):
                self._audit(conn, "totp.backup_code.used", user_id)
                conn.execute("COMMIT")
                return VerifyResult("accepted")

            secret = self._decrypt(row[0])
            try:
                timecode = pyotp.TOTP(secret).verify_and_get_timecode(
                    token, for_time=for_time, valid_window=1
                )
            except (pyotp.OTPVerificationError, ValueError):
                self._audit(conn, "totp.verify.invalid", user_id)
                conn.execute("COMMIT")
                return VerifyResult("invalid")

            cur = conn.execute(
                """
                UPDATE totp_credentials
                SET last_timecode = ?
                WHERE user_id = ? AND (last_timecode IS NULL OR last_timecode < ?)
                """,
                (timecode, user_id, timecode),
            )
            if cur.rowcount == 1:
                self._audit(conn, "totp.verify.accepted", user_id)
                conn.execute("COMMIT")
                return VerifyResult("accepted", timecode)

            self._audit(conn, "totp.verify.replay", user_id)
            conn.execute("COMMIT")
            return VerifyResult("replay", timecode)
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            if self._memory_connection is None:
                conn.close()

    def disable(self, user_id: str) -> None:
        """Disable TOTP after the caller has re-authenticated the user upstream."""
        conn = self._connect()
        try:
            with conn:
                conn.execute("DELETE FROM totp_credentials WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM backup_codes WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM pending_enrollments WHERE user_id = ?", (user_id,))
                self._audit(conn, "totp.disabled", user_id)
        finally:
            if self._memory_connection is None:
                conn.close()
