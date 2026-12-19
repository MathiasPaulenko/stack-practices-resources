import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from maven_utils import maven_binary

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


def assert_migration_result(result: dict) -> None:
    assert result["legacy_verified"] is True
    assert result["migrated_format"].startswith("$argon2id$")
    assert result["wrong_password_rejected"] is True
    assert result["missing_user_dummy_verify"] is True


def test_migration_demos_upgrade_legacy_md5_only_after_successful_verify(tmp_path):
    implementations = [
        ("python", [sys.executable, str(ROOT / "migration_demo.py"), "--output", str(tmp_path / "python.json")], tmp_path / "python.json"),
        ("nodejs", ["node", str(ROOT / "migration_demo.js"), "--output", str(tmp_path / "node.json")], tmp_path / "node.json"),
        (
            "java",
            maven_command(
                "-q",
                "compile",
                "exec:java",
                "-Dexec.mainClass=MigrationDemo",
                f"-Dexec.args=--output {tmp_path / 'java.json'}",
            ),
            tmp_path / "java.json",
        ),
    ]
    for _language, command, output in implementations:
        subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
        assert_migration_result(json.loads(output.read_text(encoding="utf-8")))


def test_vector_suite_passes_in_all_three_runtimes():
    expected = [
        "pbkdf2_rfc6070_c1=pass",
        "pbkdf2_rfc6070_c2=pass",
        "pbkdf2_sha256_vector=pass",
        "bcrypt_fixture_verify=pass",
        "argon2id_fixture_verify=pass",
    ]
    implementations = [
        [sys.executable, str(ROOT / "verify_vectors.py")],
        ["node", str(ROOT / "verify_vectors.js")],
        maven_command("-q", "compile", "exec:java", "-Dexec.mainClass=VerifyVectors"),
    ]
    outputs = []
    for command in implementations:
        result = subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
        lines = result.stdout.strip().splitlines()
        assert lines[:5] == expected
        assert all("fail" not in line for line in lines)
        outputs.append(lines)
    assert "bouncycastle_default_builder_type=argon2i" in outputs[2]


def test_edge_cases_reproduce_language_specific_boundaries():
    result = subprocess.run(
        [sys.executable, str(ROOT / "edge_cases.py")],
        check=True,
        capture_output=True,
        text=True,
    )
    rows = quickstart_contract_rows(result.stdout)
    assert rows["python_bcrypt_long_input_accepted"] == "false"
    assert rows["python_bcrypt_exactly_72_bytes_accepted"] == "true"
    assert rows["python_bcrypt_72_byte_collision"] == "not-reproducible-input-rejected"
    assert rows["python_malformed_hash_rejected"] == "true"
    assert rows["python_unicode_roundtrip"] == "true"
    assert rows["python_unicode_nfc_nfd_distinct"] == "true"
    for language in ("nodejs", "java"):
        assert rows[f"{language}_bcrypt_long_input_accepted"] == "true"
        assert rows[f"{language}_bcrypt_72_byte_collision"] == "true"
        assert rows[f"{language}_malformed_hash_rejected"] == "true"
        assert rows[f"{language}_unicode_roundtrip"] == "true"
        assert rows[f"{language}_unicode_nfc_nfd_distinct"] == "true"
    assert rows["distinct_passwords"] == "true"
    assert rows["bcrypt_72_byte_collision"] == "true"


def test_reader_requirements_include_pytest():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    assert any(line.startswith("pytest==") for line in requirements)


def maven_command(*args: str) -> list[str]:
    return [maven_binary(), *args]


@pytest.mark.skipif(os.name != "nt", reason="Windows PATHEXT resolution")
def test_maven_resolution_uses_path_on_windows(monkeypatch, tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "mvn.cmd").write_text("", encoding="utf-8")
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("MAVEN_CMD", raising=False)
    assert Path(maven_binary()).name.lower() == "mvn.cmd"


def quickstart_contract_rows(output: str) -> dict[str, str]:
    rows = {}
    for line in output.splitlines():
        if "=" in line:
            key, value = line.strip().split("=", 1)
            rows[key] = value
    return rows


def assert_quickstart_contract(rows: dict[str, str], prefix: str) -> None:
    assert rows[f"{prefix}_fresh"] == "true"
    assert rows[f"{prefix}_correct"] == "true"
    assert rows[f"{prefix}_wrong"] == "true"
    assert rows[f"{prefix}_malformed"] == "true"


def test_copyable_quickstarts_fresh_salts_correct_wrong_and_malformed():
    sys.path.insert(0, str(ROOT / "examples"))
    import quickstart

    python_rows = {}
    for prefix, hash_function, verify_function in (
        ("bcrypt", quickstart.bcrypt_hash, quickstart.bcrypt_verify),
        ("argon2", quickstart.argon2_hash, quickstart.argon2_verify),
        ("pbkdf2", quickstart.pbkdf2_hash, quickstart.pbkdf2_verify),
    ):
        first = hash_function("supersecret")
        second = hash_function("supersecret")
        python_rows[f"{prefix}_fresh"] = str(first != second).lower()
        python_rows[f"{prefix}_correct"] = str(verify_function("supersecret", first)).lower()
        python_rows[f"{prefix}_wrong"] = str(not verify_function("wrong-password", first)).lower()
        python_rows[f"{prefix}_malformed"] = str(not verify_function("supersecret", "not-a-hash")).lower()
    for prefix in ("bcrypt", "argon2", "pbkdf2"):
        assert_quickstart_contract(python_rows, prefix)

    node_script = r"""
const q = require('./examples/quickstart.js');
(async () => {
  for (const [prefix, hashFunction, verifyFunction] of [
    ['bcrypt', q.bcryptHash, q.bcryptVerify],
    ['argon2', q.argon2Hash, q.argon2Verify],
    ['pbkdf2', q.pbkdf2Hash, q.pbkdf2Verify],
  ]) {
    const first = await hashFunction('supersecret');
    const second = await hashFunction('supersecret');
    console.log(`${prefix}_fresh=${first !== second}`);
    console.log(`${prefix}_correct=${await verifyFunction('supersecret', first)}`);
    console.log(`${prefix}_wrong=${!(await verifyFunction('wrong-password', first))}`);
    console.log(`${prefix}_malformed=${!(await verifyFunction('supersecret', 'not-a-hash'))}`);
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
"""
    node_result = subprocess.run(
        ["node", "-e", node_script],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    node_rows = quickstart_contract_rows(node_result.stdout)
    for prefix in ("bcrypt", "argon2", "pbkdf2"):
        assert_quickstart_contract(node_rows, prefix)

    java_result = subprocess.run(
        maven_command("-q", "compile", "exec:java", "-Dexec.mainClass=QuickstartContract"),
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    java_rows = quickstart_contract_rows(java_result.stdout)
    for prefix in ("bcrypt", "argon2", "pbkdf2"):
        assert_quickstart_contract(java_rows, prefix)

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


def test_memory_trace_cell_collects_peak_and_time_series():
    from measure_argon2_memory_trace import collect_trace_cell

    profile = {"name": "smoke", "memoryCostKiB": 1024, "timeCost": 1, "parallelism": 1}
    cell = collect_trace_cell(profile, concurrency=1, trials=1, sample_interval_ms=1, tail_ms=4)

    assert cell["profile"] == "smoke"
    assert cell["concurrency"] == 1
    assert cell["trials"] == 1
    assert len(cell["rawSamples"]) == 1
    assert cell["peakRssDeltaMiBMedian"] > 0
    trace = cell["memoryTrace"]
    assert len(trace) >= 3
    assert all(set(point) == {"elapsedMs", "rssDeltaMiB"} for point in trace)
    assert [point["elapsedMs"] for point in trace] == sorted(point["elapsedMs"] for point in trace)
    assert trace[-1]["elapsedMs"] >= cell["wallMsMedian"]
    assert max(point["rssDeltaMiB"] for point in trace) <= cell["rawSamples"][0]["peakRssDeltaMiB"] + 0.5
    assert 0.5 <= cell["medianSampleIntervalMs"] <= 3


def test_memory_trace_chart_renders_real_time_series():
    from make_charts import memory_trace_chart

    svg = memory_trace_chart("en", mobile=False)
    data = json.loads((ROOT / "outputs" / "argon2-memory-trace.json").read_text(encoding="utf-8"))

    assert "Argon2id memory is transient" in svg
    assert data["methodology"]["measuredAt"] in svg
    assert "concurrent verifications" in svg
    assert svg.count("<polyline") >= 8
