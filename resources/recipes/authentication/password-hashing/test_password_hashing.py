import json
import subprocess
import sys
from pathlib import Path

import hashlib

ROOT = Path(__file__).resolve().parent


def test_pbkdf2_matches_rfc6070_vector():
    derived = hashlib.pbkdf2_hmac("sha1", b"password", b"salt", 2, dklen=20)
    assert derived.hex() == "ea6c014dc72d6f8ccd1ed92ace1d41f0d8de8957"


def test_python_examples_verify_correct_and_wrong_passwords():
    sys.path.insert(0, str(ROOT))
    import hash_bcrypt
    import hash_argon2
    import hash_pbkdf2

    bcrypt_hash = hash_bcrypt.hash_password("supersecret")
    assert hash_bcrypt.verify_password("supersecret", bcrypt_hash) is True
    assert hash_bcrypt.verify_password("wrong", bcrypt_hash) is False

    argon_hash = hash_argon2.hash_password("supersecret")
    assert hash_argon2.verify_password("supersecret", argon_hash) is True
    assert hash_argon2.verify_password("wrong", argon_hash) is False

    pbkdf_hash = hash_pbkdf2.hash_password("supersecret")
    assert hash_pbkdf2.verify_password("supersecret", pbkdf_hash) is True
    assert hash_pbkdf2.verify_password("wrong", pbkdf_hash) is False


def test_benchmark_cli_emits_stable_json_schema(tmp_path):
    out = tmp_path / "bench.jsonl"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "benchmark_passwords.py"),
            "--algorithm", "pbkdf2",
            "--profile", "owasp-fips",
            "--runs", "2",
            "--warmup", "0",
            "--output", str(out),
        ],
        check=True,
    )
    row = json.loads(out.read_text(encoding="utf-8").strip())
    assert row["language"] == "python"
    assert row["algorithm"] == "pbkdf2"
    assert row["profile"] == "owasp-fips"
    assert row["runs"] == 2
    assert row["median_ms"] > 0
    assert row["p95_ms"] >= row["median_ms"]


def test_migration_demo_upgrades_legacy_md5_only_after_successful_verify(tmp_path):
    out = tmp_path / "migration.json"
    subprocess.run(
        [sys.executable, str(ROOT / "migration_demo.py"), "--output", str(out)],
        check=True,
    )
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["legacy_verified"] is True
    assert result["migrated_format"].startswith("$argon2id$")
    assert result["wrong_password_rejected"] is True
    assert result["missing_user_dummy_verify"] is True


def test_edge_cases_reproduce_bcrypt_72_byte_collision():
    result = subprocess.run(
        [sys.executable, str(ROOT / "edge_cases.py")],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "bcrypt_72_byte_collision=true" in result.stdout
    assert "distinct_passwords=true" in result.stdout
    assert "malformed_hash_rejected=true" in result.stdout

def test_copyable_quickstarts_verify_correct_and_wrong_passwords():
    python_result = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "quickstart.py")],
        check=True,
        capture_output=True,
        text=True,
    )
    node_result = subprocess.run(
        ["node", str(ROOT / "examples" / "quickstart.js")],
        check=True,
        capture_output=True,
        text=True,
    )
    for output in (python_result.stdout, node_result.stdout):
        assert "bcrypt: correct=" in output
        assert "argon2id: correct=" in output
        assert "pbkdf2: correct=" in output
        assert "wrong=False" in output or "wrong=false" in output

