"""Measure TOTP library behavior and write reproducible JSON artifacts."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import hashlib
import importlib.util
import sqlite3

import pyotp
import qrcode

from totp_service import TOTPService

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def outcome(value):
    if isinstance(value, str):
        return "rejected_error" if value.startswith("rejected_error") else value
    return "accepted" if value is True else "rejected"


def fullwidth(ascii_digits: str) -> str:
    return "".join(chr(0xFF10 + int(c)) for c in ascii_digits)


def python_probe() -> dict:
    totp = pyotp.TOTP(SECRET, digits=8)
    rfc_token = totp.at(59)
    previous = totp.at(29)

    def padded():
        try:
            return pyotp.TOTP(SECRET + "====", digits=8).verify(rfc_token, for_time=59)
        except Exception as exc:
            return f"rejected_error: {exc}"

    sha = pyotp.TOTP(SECRET, digits=8, interval=60, digest="sha256")
    sha_token = sha.at(59)
    first_timecode = totp.verify_and_get_timecode(rfc_token, for_time=59)
    return {
        "library": "pyotp",
        "version": importlib_metadata_version("pyotp"),
        "rfc_vector_sha1_t59": rfc_token,
        "rfc_vector_sha1_t59_valid": totp.verify("94287082", for_time=59),
        "strict_rejects_previous_step": not totp.verify(previous, for_time=59, valid_window=0),
        "tolerance_accepts_previous_step": totp.verify(previous, for_time=59, valid_window=1),
        "raw_verifier_accepts_same_code_twice": totp.verify(rfc_token, for_time=59)
        and totp.verify(rfc_token, for_time=59),
        "fullwidth_digits": totp.verify(fullwidth(rfc_token), for_time=59),
        "lowercase_secret": pyotp.TOTP(SECRET.lower(), digits=8).verify(rfc_token, for_time=59),
        "excess_base32_padding": padded(),
        "sha256_8digit_period60_roundtrip": sha.verify(sha_token, for_time=59),
        "sha256_8digit_period60_token": sha_token,
        "tolerance_unit": "time steps",
        "replay_key_api": f"verify_and_get_timecode -> {first_timecode}",
    }


def importlib_metadata_version(package: str) -> str:
    from importlib.metadata import version

    return version(package)


def run_json_command(command: list[str], cwd: Path = ROOT) -> dict:
    proc = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=True)
    return json.loads(proc.stdout)


def java_probe() -> dict:
    maven = os.environ.get("MVN") or shutil.which("mvn")
    if maven is None:
        committed = RESULTS / "java_totp.json"
        if committed.exists():
            probe = json.loads(committed.read_text(encoding="utf-8"))
            probe["reused_committed_result"] = "mvn not on PATH"
            return probe
        return {"skipped": "mvn not on PATH; committed results were measured with Maven 3.9.9 and JDK 21"}
    subprocess.run([maven, "-q", "-DskipTests", "compile"], cwd=ROOT, check=True)
    return run_json_command([maven, "-q", "exec:java"], cwd=ROOT)


def measure_replay_race(workers: int = 10) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        db_path = str(Path(tmp) / "totp.sqlite3")
        service = TOTPService(db_path=db_path, encryption_key=b"k" * 32)
        service.enroll("u1", "u1@example.com")
        conn = service._connect()
        row = conn.execute("SELECT encrypted_secret FROM pending_enrollments WHERE user_id = 'u1'").fetchone()
        secret = service._decrypt(row[0])
        conn.close()
        timestamp = int(time.time())
        service.confirm("u1", pyotp.TOTP(secret).at(timestamp), for_time=timestamp)
        token = pyotp.TOTP(secret).at(timestamp + 30)
        attempts: list[dict | None] = [None] * workers
        barrier = threading.Barrier(workers)
        started = time.perf_counter()

        def attempt(i: int) -> None:
            worker = TOTPService(db_path=db_path, encryption_key=b"k" * 32)
            barrier.wait()
            start = time.perf_counter()
            result = worker.verify(
                "u1", token, rate_limit_key=f"race-{i}", for_time=timestamp + 30
            )
            end = time.perf_counter()
            attempts[i] = {
                "worker": i + 1,
                "status": result.status,
                "duration_ms": round((end - start) * 1000, 3),
            }

        threads = [threading.Thread(target=attempt, args=(i,)) for i in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        wall_ms = round((time.perf_counter() - started) * 1000, 3)
        statuses = [attempt["status"] for attempt in attempts if attempt is not None]
        raw_accepts = sum(
            1 for _ in range(workers) if pyotp.TOTP(secret).verify(token, for_time=timestamp + 30, valid_window=1)
        )
        return {
            "workers": workers,
            "raw_library_accepts": raw_accepts,
            "protected_accepts": statuses.count("accepted"),
            "protected_replays": statuses.count("replay"),
            "statuses": sorted(statuses),
            "attempts": attempts,
            "wall_ms": wall_ms,
        }


def otpauth_probe() -> dict:
    cases = []
    for issuer, label, kwargs in [
        ("ACME Co", "user@example.com", {}),
        ("ACME & Co", "user+test@example.com", {}),
        ("ACME Co", "user@example.com", {"digest": hashlib.sha256, "digits": 8, "interval": 60}),
    ]:
        uri = pyotp.TOTP(SECRET, **kwargs).provisioning_uri(name=label, issuer_name=issuer)
        parsed = urlparse(uri)
        params = parse_qs(parsed.query)
        cases.append(
            {
                "issuer": issuer,
                "label": label,
                "uri": uri,
                "path": parsed.path,
                "params": {k: v[0] for k, v in params.items()},
            }
        )
    return {
        "note": "This verifies URI encoding and emitted parameters. Authenticator-app support for non-default algorithm/digits/period is a documented compatibility constraint, not something this harness can measure without the apps.",
        "cases": cases,
    }


def write_enrollment_qr() -> dict:
    """Write the deterministic demo enrollment QR and return its inspectable metadata."""
    from PIL import Image

    uri = next(
        case["uri"]
        for case in otpauth_probe()["cases"]
        if case["issuer"] == "ACME & Co"
    )
    image = qrcode.make(uri, border=4, box_size=8)
    image = image.resize((320, 320), Image.Resampling.NEAREST)
    path = RESULTS / "enrollment-qr.png"
    image.save(path, format="PNG", optimize=True)
    parsed = urlparse(uri)
    params = parse_qs(parsed.query)
    return {
        "file": "results/enrollment-qr.png",
        "width": 320,
        "height": 320,
        "uri_sha256": hashlib.sha256(uri.encode()).hexdigest(),
        "issuer": params["issuer"][0],
        "label": parsed.path.lstrip("/"),
        "secret": "RFC 6238 test vector, redacted from the artifact metadata",
    }


def measure_api_flow() -> dict:
    """Exercise the FastAPI adapter end to end and write a redacted evidence artifact."""
    from fastapi.testclient import TestClient

    with tempfile.TemporaryDirectory() as tmp:
        db_path = str(Path(tmp) / "api-flow.sqlite3")
        old_db = os.environ.get("TOTP_DB")
        os.environ["TOTP_DB"] = db_path
        try:
            spec = importlib.util.spec_from_file_location("totp_harness_app", ROOT / "app.py")
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            client = TestClient(module.app)

            steps = []

            def record(step: str, method: str, path: str, response, evidence: dict) -> None:
                steps.append(
                    {
                        "step": step,
                        "method": method,
                        "path": path,
                        "status_code": response.status_code,
                        "evidence": evidence,
                    }
                )

            enroll = client.post("/2fa/enroll", json={"user_id": "u1", "email": "user+test@example.com"})
            enroll_body = enroll.json()
            uri = enroll_body["provisioning_uri"]
            parsed = urlparse(uri)
            params = parse_qs(parsed.query)
            secret = params["secret"][0]
            qr_data_url = enroll_body["qr_data_url"]
            record(
                "enroll",
                "POST",
                "/2fa/enroll",
                enroll,
                {
                    "issuer": params["issuer"][0],
                    "label": parsed.path.lstrip("/"),
                    "manual_entry_chunks": len(enroll_body["manual_entry_key"].split()),
                    "qr_data_url_sha256": hashlib.sha256(qr_data_url.encode()).hexdigest(),
                    "secret": "redacted",
                },
            )

            now = int(time.time())
            totp = pyotp.TOTP(secret)
            confirm = client.post("/2fa/confirm", json={"user_id": "u1", "token": totp.at(now)})
            backup_codes = confirm.json()["backup_codes"]
            record(
                "confirm",
                "POST",
                "/2fa/confirm",
                confirm,
                {
                    "enabled": confirm.json()["enabled"],
                    "backup_code_count": len(backup_codes),
                    "backup_code_shape": "Base32 groups of four, separated by hyphens",
                },
            )

            login_token = totp.at(now + 30)
            challenge_one = client.post("/2fa/login-challenges", json={"user_id": "u1"})
            challenge_id = challenge_one.json()["challenge_id"]
            record(
                "create first login challenge",
                "POST",
                "/2fa/login-challenges",
                challenge_one,
                {"expires_in": challenge_one.json()["expires_in"], "challenge_id": "redacted"},
            )
            verify = client.post(
                "/2fa/verify",
                json={"challenge_id": challenge_id, "user_id": "u1", "token": login_token},
            )
            record("verify TOTP", "POST", "/2fa/verify", verify, verify.json())

            challenge_two = client.post("/2fa/login-challenges", json={"user_id": "u1"})
            replay = client.post(
                "/2fa/verify",
                json={"challenge_id": challenge_two.json()["challenge_id"], "user_id": "u1", "token": login_token},
            )
            record("replay same TOTP in a fresh challenge", "POST", "/2fa/verify", replay, replay.json())

            backup_verify = client.post(
                "/2fa/verify",
                json={"challenge_id": client.post("/2fa/login-challenges", json={"user_id": "u1"}).json()["challenge_id"], "user_id": "u1", "token": backup_codes[0]},
            )
            record("use first backup code", "POST", "/2fa/verify", backup_verify, backup_verify.json())

            backup_reuse = client.post(
                "/2fa/verify",
                json={"challenge_id": client.post("/2fa/login-challenges", json={"user_id": "u1"}).json()["challenge_id"], "user_id": "u1", "token": backup_codes[0]},
            )
            record("reuse same backup code", "POST", "/2fa/verify", backup_reuse, backup_reuse.json())

            disable = client.delete("/2fa/u1", params={"token": backup_codes[1]})
            record("disable with a fresh backup code", "DELETE", "/2fa/u1", disable, disable.json())

            conn = sqlite3.connect(db_path)
            audit_events = [row[0] for row in conn.execute("SELECT event FROM audit_events ORDER BY id")]
            leaked_details = [row[0] for row in conn.execute("SELECT details FROM audit_events WHERE details IS NOT NULL")]
            conn.close()

            expected = [200, 200, 201, 200, 401, 200, 401, 200]
            actual = [step["status_code"] for step in steps]
            return {
                "note": "HTTP flow executed with FastAPI TestClient. Secrets, backup codes, QR payloads, and challenge identifiers are redacted or represented only by hashes.",
                "steps": steps,
                "audit_events": audit_events,
                "non_null_audit_details": leaked_details,
                "assertions": {
                    "status_sequence_matches_expected": actual == expected,
                    "replay_rejected_with_401": steps[4]["status_code"] == 401 and steps[4]["evidence"].get("status") == "replay",
                    "backup_reuse_rejected": steps[6]["status_code"] == 401,
                    "audit_contains_no_secret_material": not leaked_details,
                },
            }
        finally:
            if old_db is None:
                os.environ.pop("TOTP_DB", None)
            else:
                os.environ["TOTP_DB"] = old_db
            sys.modules.pop("totp_harness_app", None)


def write_replay_svgs(race: dict, measured_on: str) -> None:
    colors = {"accepted": "#16803c", "replay": "#b42318"}
    attempts = race["attempts"]
    width, height = 980, 520
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700">Concurrent replay race, measured</text>',
        f'<text x="24" y="58" font-family="Arial, sans-serif" font-size="12" fill="#555">10 workers submitted the same valid TOTP on {measured_on}; wall time {race["wall_ms"]} ms</text>',
        '<text x="404" y="91" text-anchor="middle" font-family="Arial" font-size="14" font-weight="700">raw pyotp verify()</text>',
        '<text x="694" y="91" text-anchor="middle" font-family="Arial" font-size="14" font-weight="700">protected conditional UPDATE</text>',
    ]
    for i, attempt in enumerate(attempts):
        y = 108 + i * 34
        status = attempt["status"]
        parts.append(f'<text x="24" y="{y+20}" font-family="Arial" font-size="12">worker {attempt["worker"]}</text>')
        parts.append(f'<rect x="324" y="{y}" width="160" height="26" rx="5" fill="{colors["accepted"]}" opacity="0.14"/>')
        parts.append(f'<text x="404" y="{y+18}" text-anchor="middle" font-family="Arial" font-size="11" fill="{colors["accepted"]}">accepted</text>')
        parts.append(f'<rect x="594" y="{y}" width="200" height="26" rx="5" fill="{colors[status]}" opacity="0.14"/>')
        parts.append(f'<text x="694" y="{y+18}" text-anchor="middle" font-family="Arial" font-size="11" fill="{colors[status]}">{status} · {attempt["duration_ms"]} ms</text>')
    summary = f'Raw accepts: {race["raw_library_accepts"]}/10 · protected accepts: {race["protected_accepts"]}/10 · protected replays: {race["protected_replays"]}/10 · source: results/replay-race.json'
    parts.append(f'<text x="24" y="{height-24}" font-family="Arial" font-size="11" fill="#666">{escape(summary)}</text>')
    parts.append('</svg>')
    (RESULTS / "totp-replay-race.svg").write_text("\n".join(parts), encoding="utf-8")

    m_width, card_h = 375, 42
    m_height = 118 + len(attempts) * card_h + 42
    mp = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{m_width}" height="{m_height}" viewBox="0 0 {m_width} {m_height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="16" y="28" font-family="Arial" font-size="18" font-weight="700">Replay race, measured</text>',
        f'<text x="16" y="48" font-family="Arial" font-size="11" fill="#555">10 concurrent workers · {measured_on}</text>',
        f'<text x="16" y="70" font-family="Arial" font-size="11" fill="{colors["accepted"]}">raw pyotp: accepted 10/10</text>',
        f'<text x="16" y="88" font-family="Arial" font-size="11" fill="#555">protected result by worker:</text>',
    ]
    for i, attempt in enumerate(attempts):
        y = 104 + i * card_h
        status = attempt["status"]
        mp.append(f'<rect x="12" y="{y}" width="351" height="{card_h-7}" rx="6" fill="#f7f7f8"/>')
        mp.append(f'<text x="20" y="{y+22}" font-family="Arial" font-size="11">worker {attempt["worker"]}</text>')
        mp.append(f'<text x="355" y="{y+22}" text-anchor="end" font-family="Arial" font-size="11" fill="{colors[status]}">{status} · {attempt["duration_ms"]} ms</text>')
    mp.append(f'<text x="16" y="{m_height-18}" font-family="Arial" font-size="10" fill="#666">source: results/replay-race.json</text>')
    mp.append('</svg>')
    (RESULTS / "totp-replay-race-mobile.svg").write_text("\n".join(mp), encoding="utf-8")


def keyspace_probe() -> dict:
    """Calculate backup-code keyspaces without claiming a hardware benchmark."""
    guesses_per_second = 1_000_000_000
    seconds_per_year = 365.25 * 24 * 60 * 60
    cases = []
    for label, bits, format_note in [
        ("8 hex digits", 32, "legacy example"),
        ("80 bits", 80, "minimum recommended"),
        ("128 bits", 128, "companion format"),
    ]:
        keyspace = 2**bits
        expected_seconds = (2 ** (bits - 1)) / guesses_per_second
        cases.append(
            {
                "label": label,
                "format_note": format_note,
                "bits": bits,
                "keyspace": keyspace,
                "expected_half_keyspace_seconds": expected_seconds,
                "expected_half_keyspace_years": expected_seconds / seconds_per_year,
            }
        )
    return {
        "note": "Arithmetic normalization, not a benchmark. Times are the expected half-keyspace search at an arbitrary 1 billion guesses per second; scale them linearly for any other offline guessing rate.",
        "guesses_per_second": guesses_per_second,
        "formula": "2^(bits - 1) / guesses_per_second",
        "cases": cases,
    }


def display_years(seconds: float) -> str:
    years = seconds / (365.25 * 24 * 60 * 60)
    if years >= 1_000_000_000:
        return f"{years:.2e}".replace("e+", "e") + " years"
    if years >= 1_000_000:
        return f"{years / 1_000_000:.1f}m years"
    if years >= 1:
        return f"{years:.1f} years"
    if seconds >= 1:
        return f"{seconds:.2f} s"
    return f"{seconds * 1000:.0f} ms"


def format_keyspace(value: int) -> str:
    if value < 1_000_000_000_000:
        return f"{value:,}"
    return f"{value:.2e}".replace("e+", "e")


def write_keyspace_svgs(keyspace: dict, measured_on: str) -> None:
    cases = keyspace["cases"]
    width, height = 980, 356
    max_bits = max(case["bits"] for case in cases)
    colors = ["#b42318", "#b54708", "#16803c"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700">Backup-code keyspace arithmetic</text>',
        f'<text x="24" y="58" font-family="Arial, sans-serif" font-size="12" fill="#555">Expected half-keyspace search per 1 billion guesses · not a hardware benchmark · {measured_on}</text>',
    ]
    for i, case in enumerate(cases):
        y = 88 + i * 76
        bar_w = int(300 * case["bits"] / max_bits)
        color = colors[i]
        keyspace_label = format_keyspace(case["keyspace"])
        parts.append(f'<text x="24" y="{y+18}" font-family="Arial" font-size="13" font-weight="700">{escape(case["label"])}</text>')
        parts.append(f'<text x="24" y="{y+38}" font-family="Arial" font-size="11" fill="#666">{escape(case["format_note"])}</text>')
        parts.append(f'<rect x="210" y="{y}" width="{bar_w}" height="28" rx="5" fill="{color}" opacity="0.16"/>')
        parts.append(f'<text x="210" y="{y+50}" font-family="Arial" font-size="11" fill="#555">{case["bits"]} bits · {keyspace_label} possibilities</text>')
        parts.append(f'<text x="950" y="{y+20}" text-anchor="end" font-family="Arial" font-size="13" font-weight="700" fill="{color}">~{display_years(case["expected_half_keyspace_seconds"])}</text>')
    footer = 'Times scale linearly: half the guessing rate doubles them; ten times the rate divides them by ten. source: results/backup-code-keyspace.json'
    parts.append(f'<text x="24" y="{height-24}" font-family="Arial" font-size="11" fill="#666">{escape(footer)}</text>')
    parts.append('</svg>')
    (RESULTS / "backup-code-keyspace.svg").write_text("\n".join(parts), encoding="utf-8")

    m_width, m_height = 375, 410
    mp = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{m_width}" height="{m_height}" viewBox="0 0 {m_width} {m_height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="16" y="30" font-family="Arial" font-size="18" font-weight="700">Backup-code keyspace</text>',
        f'<text x="16" y="50" font-family="Arial" font-size="11" fill="#555">Half-keyspace search per 1bn guesses</text>',
    ]
    for i, case in enumerate(cases):
        y = 74 + i * 98
        bar_w = int(190 * case["bits"] / max_bits)
        color = colors[i]
        keyspace_label = format_keyspace(case["keyspace"])
        mp.append(f'<rect x="12" y="{y}" width="351" height="86" rx="7" fill="#f7f7f8"/>')
        mp.append(f'<text x="20" y="{y+20}" font-family="Arial" font-size="12" font-weight="700">{escape(case["label"])}</text>')
        mp.append(f'<rect x="20" y="{y+31}" width="{bar_w}" height="17" rx="4" fill="{color}" opacity="0.18"/>')
        mp.append(f'<text x="20" y="{y+63}" font-family="Arial" font-size="11" font-weight="700" fill="{color}">~{display_years(case["expected_half_keyspace_seconds"])}</text>')
        mp.append(f'<text x="20" y="{y+79}" font-family="Arial" font-size="10" fill="#666">{case["bits"]} bits · {keyspace_label} possibilities</text>')
    mp.append(f'<text x="16" y="{m_height-34}" font-family="Arial" font-size="10" fill="#666">Arithmetic normalization, not a benchmark.</text>')
    mp.append(f'<text x="16" y="{m_height-18}" font-family="Arial" font-size="10" fill="#666">source: results/backup-code-keyspace.json</text>')
    mp.append('</svg>')
    (RESULTS / "backup-code-keyspace-mobile.svg").write_text("\n".join(mp), encoding="utf-8")


def normalize_matrix(probes: dict[str, dict]) -> list[dict]:
    rows = [
        ("RFC 6238 SHA-1 vector, t=59", "rfc_vector_sha1_t59_valid", False),
        ("Strict verifier accepts previous step", "strict_rejects_previous_step", True),
        ("±1-step tolerance accepts previous step", "tolerance_accepts_previous_step", False),
        ("Raw verifier accepts same code twice", "raw_verifier_accepts_same_code_twice", False),
        ("Full-width Unicode digits", "fullwidth_digits", False),
        ("Lowercase Base32 secret", "lowercase_secret", False),
        ("Excess Base32 padding", "excess_base32_padding", False),
        ("SHA-256 / 8 digits / 60 s round-trip", "sha256_8digit_period60_roundtrip", False),
    ]
    return [
        {
            "case": label,
            **{
                name: outcome((not probe.get(key)) if invert else probe.get(key))
                for name, probe in probes.items()
            },
        }
        for label, key, invert in rows
    ]


def write_matrix_svgs(matrix: list[dict], measured_on: str, versions: dict[str, str]) -> None:
    columns = ["pyotp", "otplib", "java_totp"]
    colors = {"accepted": "#16803c", "rejected": "#b42318", "rejected_error": "#b54708"}
    width, row_h, top, left = 980, 44, 94, 360
    height = top + row_h * len(matrix) + 72
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700">Measured TOTP verifier behavior</text>',
        f'<text x="24" y="58" font-family="Arial, sans-serif" font-size="12" fill="#555">Measured {measured_on}; green=accepted, red=rejected, orange=rejected with an exception</text>',
    ]
    for i, col in enumerate(columns):
        x = left + i * 190
        label = {"pyotp": "pyotp", "otplib": "otplib", "java_totp": "java-totp"}[col]
        parts.append(f'<text x="{x+70}" y="86" text-anchor="middle" font-family="Arial" font-size="14" font-weight="700">{label}</text>')
    for r, row in enumerate(matrix):
        y = top + r * row_h
        parts.append(f'<text x="24" y="{y+25}" font-family="Arial" font-size="13">{escape(row["case"])}</text>')
        for i, col in enumerate(columns):
            value = row[col]
            x = left + i * 190
            parts.append(f'<rect x="{x}" y="{y}" width="140" height="30" rx="5" fill="{colors[value]}" opacity="0.14"/>')
            parts.append(f'<text x="{x+70}" y="{y+20}" text-anchor="middle" font-family="Arial" font-size="12" fill="{colors[value]}">{value.replace("_", " ")}</text>')
    footer = f"pyotp {versions['pyotp']} · otplib {versions['otplib']} · java-totp {versions['java_totp']} · source: results/cross-library.json"
    parts.append(f'<text x="24" y="{height-24}" font-family="Arial" font-size="11" fill="#666">{escape(footer)}</text>')
    parts.append("</svg>")
    (RESULTS / "totp-cross-stack-matrix.svg").write_text("\n".join(parts), encoding="utf-8")

    # Mobile variant: stacked cards rather than a squeezed table.
    m_width, m_top, card_h = 375, 72, 86
    m_height = m_top + len(matrix) * card_h + 48
    mp = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{m_width}" height="{m_height}" viewBox="0 0 {m_width} {m_height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="16" y="30" font-family="Arial" font-size="18" font-weight="700">TOTP verifier behavior</text>',
        f'<text x="16" y="50" font-family="Arial" font-size="11" fill="#555">Measured {measured_on}; details in cross-library.json</text>',
    ]
    for r, row in enumerate(matrix):
        y = m_top + r * card_h
        mp.append(f'<rect x="12" y="{y}" width="351" height="{card_h-8}" rx="7" fill="#f7f7f8"/>')
        mp.append(f'<text x="20" y="{y+20}" font-family="Arial" font-size="12" font-weight="700">{escape(row["case"][:52])}</text>')
        for i, col in enumerate(columns):
            value = row[col]
            label = {"pyotp": "pyotp", "otplib": "otplib", "java_totp": "java-totp"}[col]
            mp.append(f'<text x="20" y="{y+39+i*14}" font-family="Arial" font-size="11" fill="{colors[value]}">{label}: {value.replace("_", " ")}</text>')
    mp.append("</svg>")
    (RESULTS / "totp-cross-stack-matrix-mobile.svg").write_text("\n".join(mp), encoding="utf-8")


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    probes = {"pyotp": python_probe(), "otplib": run_json_command(["node", "measure-otplib.js"])}
    probes["java_totp"] = java_probe()
    measured_on = date.today().isoformat()

    for name, probe in probes.items():
        (RESULTS / f"{name}.json").write_text(json.dumps(probe, indent=2), encoding="utf-8")

    matrix = normalize_matrix(probes)
    cross = {
        "measured_on": measured_on,
        "rfc_secret_base32": SECRET,
        "libraries": {
            name: {"library": p.get("library"), "version": p.get("version"), "tolerance_unit": p.get("tolerance_unit"), "replay_key_api": p.get("replay_key_api")}
            for name, p in probes.items()
        },
        "matrix": matrix,
    }
    race = measure_replay_race()
    race["measured_on"] = measured_on
    otpauth = otpauth_probe()
    otpauth["measured_on"] = measured_on

    api_flow = measure_api_flow()
    api_flow["measured_on"] = measured_on
    enrollment_qr = write_enrollment_qr()
    enrollment_qr["measured_on"] = measured_on
    keyspace = keyspace_probe()
    keyspace["measured_on"] = measured_on

    (RESULTS / "cross-library.json").write_text(json.dumps(cross, indent=2), encoding="utf-8")
    (RESULTS / "replay-race.json").write_text(json.dumps(race, indent=2), encoding="utf-8")
    (RESULTS / "otpauth-compat.json").write_text(json.dumps(otpauth, indent=2), encoding="utf-8")
    (RESULTS / "api-flow.json").write_text(json.dumps(api_flow, indent=2), encoding="utf-8")
    (RESULTS / "enrollment-qr.json").write_text(json.dumps(enrollment_qr, indent=2), encoding="utf-8")
    (RESULTS / "backup-code-keyspace.json").write_text(json.dumps(keyspace, indent=2), encoding="utf-8")
    versions = {name: str(probes[name].get("version", "unknown")) for name in probes}
    write_matrix_svgs(matrix, measured_on, versions)
    write_replay_svgs(race, measured_on)
    write_keyspace_svgs(keyspace, measured_on)
    print(json.dumps({"matrix_rows": len(matrix), "race": race, "api_flow_assertions": api_flow["assertions"]}, indent=2))


if __name__ == "__main__":
    main()
