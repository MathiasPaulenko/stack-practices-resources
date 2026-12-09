"""Tests for the production-shaped TOTP service."""

import sqlite3
import threading
import time
from pathlib import Path

import pyotp
import pytest

from totp_service import TOTPService


def current_secret(service: TOTPService, user_id: str = "u1", pending: bool = False) -> str:
    table = "pending_enrollments" if pending else "totp_credentials"
    conn = service._connect()
    row = conn.execute(f"SELECT encrypted_secret FROM {table} WHERE user_id = ?", (user_id,)).fetchone()
    return service._decrypt(row[0])


def invalid_token(secret: str, timestamp: int) -> str:
    totp = pyotp.TOTP(secret)
    valid = {totp.at(timestamp - 30), totp.at(timestamp), totp.at(timestamp + 30)}
    return next(f"{n:06d}" for n in range(1_000_000) if f"{n:06d}" not in valid)


@pytest.fixture()
def service():
    return TOTPService(issuer="TestApp", encryption_key=b"k" * 32)


@pytest.fixture()
def enabled(service):
    service.enroll("u1", "u1@example.com")
    secret = current_secret(service, pending=True)
    timestamp = int(time.time())
    first = pyotp.TOTP(secret).at(timestamp)
    result = service.confirm("u1", first, for_time=timestamp)
    assert result["enabled"] is True
    return "u1", secret, timestamp, result["backup_codes"]


def test_enrollment_uri_is_encoded_and_manual_key_is_available(service):
    out = service.enroll("u1", "u+test@example.com")
    assert out["provisioning_uri"].startswith("otpauth://totp/TestApp:u%2Btest%40example.com")
    assert "secret=" in out["provisioning_uri"]
    assert len(out["manual_entry_key"].replace(" ", "")) == 32


def test_wrong_first_code_does_not_enable(service):
    service.enroll("u1", "u1@example.com")
    secret = current_secret(service, pending=True)
    timestamp = int(time.time())
    result = service.confirm("u1", invalid_token(secret, timestamp), for_time=timestamp)
    assert result == {"enabled": False, "reason": "invalid_code"}
    conn = service._connect()
    assert conn.execute("SELECT COUNT(*) FROM totp_credentials").fetchone()[0] == 0


def test_confirmation_code_cannot_be_reused_for_first_login(service, enabled):
    user_id, secret, timestamp, _ = enabled
    first = pyotp.TOTP(secret).at(timestamp)
    assert service.verify(user_id, first, for_time=timestamp).status == "replay"


def test_next_interval_code_is_accepted_once(service, enabled):
    user_id, secret, timestamp, _ = enabled
    token = pyotp.TOTP(secret).at(timestamp + 30)
    first = service.verify(user_id, token, for_time=timestamp + 30)
    second = service.verify(user_id, token, for_time=timestamp + 30)
    assert first.status == "accepted"
    assert first.timecode == (timestamp + 30) // 30
    assert second.status == "replay"


def test_raw_pyotp_is_stateless_but_service_is_not(service, enabled):
    user_id, secret, timestamp, _ = enabled
    token = pyotp.TOTP(secret).at(timestamp + 30)
    totp = pyotp.TOTP(secret)
    assert totp.verify(token, for_time=timestamp + 30, valid_window=1) is True
    assert totp.verify(token, for_time=timestamp + 30, valid_window=1) is True
    assert service.verify(user_id, token, for_time=timestamp + 30).accepted
    assert service.verify(user_id, token, for_time=timestamp + 30).status == "replay"


def test_concurrent_replay_has_exactly_one_winner(tmp_path: Path):
    db = tmp_path / "totp.sqlite3"
    service = TOTPService(db_path=str(db), encryption_key=b"k" * 32)
    service.enroll("u1", "u1@example.com")
    secret = current_secret(service, pending=True)
    timestamp = int(time.time())
    assert service.confirm("u1", pyotp.TOTP(secret).at(timestamp), for_time=timestamp)["enabled"]
    token = pyotp.TOTP(secret).at(timestamp + 30)
    results = []

    def attempt(i: int) -> None:
        worker = TOTPService(db_path=str(db), encryption_key=b"k" * 32)
        results.append(
            worker.verify(
                "u1",
                token,
                rate_limit_key=f"worker-{i}",
                for_time=timestamp + 30,
            ).status
        )

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results.count("accepted") == 1
    assert results.count("replay") == 9


def test_backup_code_is_high_entropy_format_and_single_use(service, enabled):
    user_id, _, timestamp, backup_codes = enabled
    code = backup_codes[0]
    compact = code.replace("-", "")
    assert len(compact) == 26
    assert compact.isalnum()
    assert service.verify(user_id, code, for_time=timestamp + 60).accepted
    assert service.verify(user_id, code, for_time=timestamp + 60).status == "invalid"


def test_rate_limit_blocks_sixth_attempt(service, enabled):
    user_id, secret, timestamp, _ = enabled
    bad = invalid_token(secret, timestamp + 30)
    statuses = [
        service.verify(user_id, bad, rate_limit_key="same-ip", for_time=timestamp + 30).status
        for _ in range(6)
    ]
    assert statuses == ["invalid"] * 5 + ["rate_limited"]


def test_login_challenge_is_single_use(service):
    challenge = service.create_challenge("u1")
    assert service.consume_challenge(challenge, "u1") is True
    assert service.consume_challenge(challenge, "u1") is False
    assert service.consume_challenge(challenge, "u2") is False


def test_audit_log_does_not_contain_secret_or_token(service, enabled):
    user_id, secret, timestamp, _ = enabled
    token = pyotp.TOTP(secret).at(timestamp + 30)
    service.verify(user_id, token, for_time=timestamp + 30)
    rows = service._connect().execute("SELECT event, details FROM audit_events").fetchall()
    rendered = "\n".join(" ".join(str(part) for part in row if part) for row in rows)
    assert "totp.verify.accepted" in rendered
    assert secret not in rendered
    assert token not in rendered
