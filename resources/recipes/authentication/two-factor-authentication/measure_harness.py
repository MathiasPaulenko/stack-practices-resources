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

import pyotp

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
        statuses = []

        def attempt(i: int) -> None:
            worker = TOTPService(db_path=db_path, encryption_key=b"k" * 32)
            statuses.append(
                worker.verify(
                    "u1", token, rate_limit_key=f"race-{i}", for_time=timestamp + 30
                ).status
            )

        threads = [threading.Thread(target=attempt, args=(i,)) for i in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        raw_accepts = sum(
            1 for _ in range(workers) if pyotp.TOTP(secret).verify(token, for_time=timestamp + 30, valid_window=1)
        )
        return {
            "workers": workers,
            "raw_library_accepts": raw_accepts,
            "protected_accepts": statuses.count("accepted"),
            "protected_replays": statuses.count("replay"),
            "statuses": sorted(statuses),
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

    (RESULTS / "cross-library.json").write_text(json.dumps(cross, indent=2), encoding="utf-8")
    (RESULTS / "replay-race.json").write_text(json.dumps(race, indent=2), encoding="utf-8")
    (RESULTS / "otpauth-compat.json").write_text(json.dumps(otpauth, indent=2), encoding="utf-8")
    versions = {name: str(probes[name].get("version", "unknown")) for name in probes}
    write_matrix_svgs(matrix, measured_on, versions)
    print(json.dumps({"matrix_rows": len(matrix), "race": race}, indent=2))


if __name__ == "__main__":
    main()
