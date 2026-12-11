import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for parent in ROOT.parents:
    candidate = parent / "scratch" / "totp-jdk" / "jdk-21.0.13.1+2" / "bin" / "java.exe"
    if candidate.exists():
        os.environ.setdefault("JAVA_CMD", str(candidate))
        break


def run_command(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(args),
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    )


@pytest.fixture(scope="session")
def corpus() -> list[dict]:
    run_command(sys.executable, "tools/build_fixtures.py", "--out", "fixtures")
    manifest_path = ROOT / "fixtures" / "manifest.json"
    return json.loads(manifest_path.read_text(encoding="utf-8"))["fixtures"]


@pytest.fixture(scope="session")
def corpus_by_id(corpus: list[dict]) -> dict[str, dict]:
    return {entry["id"]: entry for entry in corpus}


def validate_python(entry: dict) -> dict:
    completed = run_command(
        sys.executable,
        "-m",
        "upload_lab.validator",
        str(ROOT / "fixtures" / entry["path"]),
        "--original-filename",
        entry["original_filename"],
        "--declared-mime",
        entry["declared_mime"],
    )
    return json.loads(completed.stdout)


def test_manifest_entries_have_matching_sha256(corpus: list[dict]) -> None:
    import hashlib

    assert len(corpus) >= 18
    for entry in corpus:
        data = (ROOT / "fixtures" / entry["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"]
        assert len(data) == entry["size_bytes"]


@pytest.mark.parametrize(
    ("fixture_id", "accepted", "reject_layer"),
    [
        ("valid-png", True, None),
        ("valid-jpeg", True, None),
        ("valid-pdf", True, None),
        ("valid-svg", True, None),
        ("valid-archive", True, None),
        ("zero-byte-png", False, "size"),
        ("honest-text-as-png", False, "declared_mime"),
        ("renamed-text-as-png", False, "magic_bytes"),
        ("truncated-png", False, "structure"),
        ("magic-only-png", False, "structure"),
        ("pixel-flood-png", False, "image_dimensions"),
        ("exif-gps-jpeg", False, "image_privacy"),
        ("svg-script", False, "svg_content"),
        ("svg-external-reference", False, "svg_content"),
        ("svg-entity", False, "svg_content"),
        ("zip-slip", False, "archive_policy"),
        ("zip-bomb", False, "archive_policy"),
        ("zip-too-many-entries", False, "archive_policy"),
        ("zip-symlink", False, "archive_policy"),
        ("php-double-extension", False, "filename"),
        ("path-separator-filename", False, "filename"),
        ("windows-reserved-filename", False, "filename"),
        ("unicode-rlo-filename", False, "filename"),
        ("trailing-dot-filename", False, "filename"),
    ],
)
def test_python_validator_layer_decisions(
    corpus_by_id: dict[str, dict], fixture_id: str, accepted: bool, reject_layer: str | None
) -> None:
    result = validate_python(corpus_by_id[fixture_id])
    assert result["accepted"] is accepted
    assert result["reject_layer"] == reject_layer


def test_rejected_archive_is_never_extracted(corpus_by_id: dict[str, dict], tmp_path: Path) -> None:
    entry = corpus_by_id["zip-slip"]
    result = validate_python(entry)
    assert result["accepted"] is False
    assert result["archive_policy"]["bytes_written_before_rejection"] == 0
    assert not (tmp_path / "evil.txt").exists()


def test_runtime_outputs_agree_on_acceptance_and_reject_layer(corpus: list[dict]) -> None:
    completed = run_command(
        sys.executable,
        "-m",
        "upload_lab",
        "--fixtures",
        "fixtures/manifest.json",
        "--runtime",
        "all",
        "--out",
        "evidence/upload-matrix.json",
    )
    assert "runtime agreement" in completed.stdout
    evidence = json.loads((ROOT / "evidence" / "upload-matrix.json").read_text(encoding="utf-8"))
    assert evidence["runtime_agreement"]["agreeing_fixtures"] == len(corpus)
    assert evidence["runtime_agreement"]["disagreements"] == []

    rows = {row["id"]: row for row in evidence["rows"]}
    assert rows["renamed-text-as-png"]["reject_layer"] == "magic_bytes"
    assert rows["magic-only-png"]["reject_layer"] == "structure"
    assert rows["zip-slip"]["bytes_written_before_rejection"] == 0


def test_naive_pipeline_summary_shows_layer_value(corpus: list[dict]) -> None:
    run_command(
        sys.executable,
        "-m",
        "upload_lab",
        "--fixtures",
        "fixtures/manifest.json",
        "--runtime",
        "python",
        "--out",
        "evidence/upload-matrix.json",
    )
    evidence = json.loads((ROOT / "evidence" / "upload-matrix.json").read_text(encoding="utf-8"))
    summary = evidence["pipeline_summary"]
    invalid_total = sum(1 for entry in corpus if entry["kind"] == "invalid")

    assert summary["extension_only"]["invalid_accepted"] > summary["full_pipeline"]["invalid_accepted"]
    assert summary["mime_only"]["invalid_accepted"] > summary["full_pipeline"]["invalid_accepted"]
    assert summary["magic_only"]["invalid_accepted"] > summary["full_pipeline"]["invalid_accepted"]
    assert summary["full_pipeline"]["invalid_accepted"] == 0
    assert summary["full_pipeline"]["invalid_total"] == invalid_total


def test_matrix_renderer_produces_localized_desktop_and_mobile_svgs() -> None:
    run_command(
        sys.executable,
        "-m",
        "upload_lab",
        "--fixtures",
        "fixtures/manifest.json",
        "--runtime",
        "python",
        "--out",
        "evidence/upload-matrix.json",
    )
    run_command(sys.executable, "tools/render_matrix.py", "--evidence", "evidence/upload-matrix.json", "--out", "assets")
    expected = [
        "upload-validation-bypass-matrix.svg",
        "upload-validation-bypass-matrix-mobile.svg",
        "upload-validation-bypass-matrix.es.svg",
        "upload-validation-bypass-matrix-mobile.es.svg",
    ]
    for filename in expected:
        content = (ROOT / "assets" / filename).read_text(encoding="utf-8")
        assert "<svg" in content
        assert "zip-slip" in content
    assert "Matriz" in (ROOT / "assets" / "upload-validation-bypass-matrix.es.svg").read_text(encoding="utf-8")


def test_exif_report_shows_gps_removed_after_reencode() -> None:
    run_command(
        sys.executable,
        "tools/verify_exif.py",
        "fixtures/files/exif-gps.jpg",
        "evidence/exif-report.json",
        "evidence/exif-gps-reencoded.jpg",
    )
    report = json.loads((ROOT / "evidence" / "exif-report.json").read_text(encoding="utf-8"))
    assert report["before"]["has_exif"] is True
    assert report["before"]["has_gps"] is True
    assert report["after"]["has_exif"] is False
    assert report["after"]["has_gps"] is False
    assert (ROOT / "evidence" / "exif-gps-reencoded.jpg").stat().st_size > 0
