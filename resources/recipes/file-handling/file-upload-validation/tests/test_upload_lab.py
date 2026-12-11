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
def fixture_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out_dir = tmp_path_factory.mktemp("upload-fixtures")
    run_command(sys.executable, "tools/build_fixtures.py", "--out", str(out_dir))
    return out_dir


@pytest.fixture(scope="session")
def corpus(fixture_dir: Path) -> list[dict]:
    manifest_path = fixture_dir / "manifest.json"
    return json.loads(manifest_path.read_text(encoding="utf-8"))["fixtures"]


@pytest.fixture(scope="session")
def corpus_by_id(corpus: list[dict]) -> dict[str, dict]:
    return {entry["id"]: entry for entry in corpus}


def validate_python(entry: dict, fixture_dir: Path) -> dict:
    completed = run_command(
        sys.executable,
        "-m",
        "upload_lab.validator",
        str(fixture_dir / entry["path"]),
        "--original-filename",
        entry["original_filename"],
        "--declared-mime",
        entry["declared_mime"],
    )
    return json.loads(completed.stdout)


def test_python_core_module_rejects_zip_slip_without_extraction(corpus_by_id: dict[str, dict], fixture_dir: Path) -> None:
    from upload_validator_core import validate_upload_core

    entry = corpus_by_id["zip-slip"]
    result = validate_upload_core(
        (fixture_dir / entry["path"]).read_bytes(),
        entry["original_filename"],
        entry["declared_mime"],
    )
    assert result["accepted"] is False
    assert result["reject_layer"] == "archive_policy"
    assert result["archive_policy"]["bytes_written_before_rejection"] == 0


def test_manifest_entries_have_matching_sha256(corpus: list[dict], fixture_dir: Path) -> None:
    import hashlib

    assert len(corpus) >= 18
    for entry in corpus:
        data = (fixture_dir / entry["path"]).read_bytes()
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
    corpus_by_id: dict[str, dict], fixture_dir: Path, fixture_id: str, accepted: bool, reject_layer: str | None
) -> None:
    result = validate_python(corpus_by_id[fixture_id], fixture_dir)
    assert result["accepted"] is accepted
    assert result["reject_layer"] == reject_layer


def test_rejected_archive_is_never_extracted(corpus_by_id: dict[str, dict], fixture_dir: Path, tmp_path: Path) -> None:
    entry = corpus_by_id["zip-slip"]
    result = validate_python(entry, fixture_dir)
    assert result["accepted"] is False
    assert result["archive_policy"]["bytes_written_before_rejection"] == 0
    assert not (tmp_path / "evil.txt").exists()


def test_runtime_outputs_agree_on_acceptance_and_reject_layer(corpus: list[dict], fixture_dir: Path, tmp_path: Path) -> None:
    out_path = tmp_path / "upload-matrix.json"
    completed = run_command(
        sys.executable,
        "-m",
        "upload_lab",
        "--fixtures",
        str(fixture_dir / "manifest.json"),
        "--runtime",
        "all",
        "--out",
        str(out_path),
    )
    assert "runtime agreement" in completed.stdout
    evidence = json.loads(out_path.read_text(encoding="utf-8"))
    assert evidence["runtime_agreement"]["agreeing_fixtures"] == len(corpus)
    assert evidence["runtime_agreement"]["disagreements"] == []

    rows = {row["id"]: row for row in evidence["rows"]}
    assert rows["renamed-text-as-png"]["reject_layer"] == "magic_bytes"
    assert rows["magic-only-png"]["reject_layer"] == "structure"
    assert rows["zip-slip"]["bytes_written_before_rejection"] == 0


def test_naive_pipeline_summary_shows_layer_value(corpus: list[dict], fixture_dir: Path, tmp_path: Path) -> None:
    out_path = tmp_path / "upload-matrix.json"
    run_command(
        sys.executable,
        "-m",
        "upload_lab",
        "--fixtures",
        str(fixture_dir / "manifest.json"),
        "--runtime",
        "python",
        "--out",
        str(out_path),
    )
    evidence = json.loads(out_path.read_text(encoding="utf-8"))
    summary = evidence["pipeline_summary"]
    invalid_total = sum(1 for entry in corpus if entry["kind"] == "invalid")

    assert summary["extension_only"]["invalid_accepted"] > summary["full_pipeline"]["invalid_accepted"]
    assert summary["mime_only"]["invalid_accepted"] > summary["full_pipeline"]["invalid_accepted"]
    assert summary["magic_only"]["invalid_accepted"] > summary["full_pipeline"]["invalid_accepted"]
    assert summary["full_pipeline"]["invalid_accepted"] == 0
    assert summary["full_pipeline"]["invalid_total"] == invalid_total


def test_matrix_renderer_produces_localized_desktop_and_mobile_svgs(fixture_dir: Path, tmp_path: Path) -> None:
    evidence_path = tmp_path / "upload-matrix.json"
    assets_dir = tmp_path / "assets"
    run_command(
        sys.executable,
        "-m",
        "upload_lab",
        "--fixtures",
        str(fixture_dir / "manifest.json"),
        "--runtime",
        "python",
        "--out",
        str(evidence_path),
    )
    run_command(sys.executable, "tools/render_matrix.py", "--evidence", str(evidence_path), "--out", str(assets_dir))
    expected = [
        "upload-validation-bypass-matrix.svg",
        "upload-validation-bypass-matrix-mobile.svg",
        "upload-validation-bypass-matrix.es.svg",
        "upload-validation-bypass-matrix-mobile.es.svg",
    ]
    for filename in expected:
        content = (assets_dir / filename).read_text(encoding="utf-8")
        assert "<svg" in content
        assert "zip-slip" in content
    assert "Matriz" in (assets_dir / "upload-validation-bypass-matrix.es.svg").read_text(encoding="utf-8")


def test_exif_report_shows_gps_removed_after_reencode(fixture_dir: Path, tmp_path: Path) -> None:
    report_path = tmp_path / "exif-report.json"
    reencoded_path = tmp_path / "exif-gps-reencoded.jpg"
    run_command(
        sys.executable,
        "tools/verify_exif.py",
        str(fixture_dir / "files" / "exif-gps.jpg"),
        str(report_path),
        str(reencoded_path),
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["before"]["has_exif"] is True
    assert report["before"]["has_gps"] is True
    assert report["after"]["has_exif"] is False
    assert report["after"]["has_gps"] is False
    assert reencoded_path.stat().st_size > 0


def test_evidence_panel_renderer_embeds_real_jpeg_artifacts(fixture_dir: Path, tmp_path: Path) -> None:
    matrix_path = tmp_path / "upload-matrix.json"
    report_path = tmp_path / "exif-report.json"
    reencoded_path = tmp_path / "exif-gps-reencoded.jpg"
    assets_dir = tmp_path / "assets"
    run_command(
        sys.executable,
        "-m",
        "upload_lab",
        "--fixtures",
        str(fixture_dir / "manifest.json"),
        "--runtime",
        "python",
        "--out",
        str(matrix_path),
    )
    run_command(
        sys.executable,
        "tools/verify_exif.py",
        str(fixture_dir / "files" / "exif-gps.jpg"),
        str(report_path),
        str(reencoded_path),
    )
    run_command(
        sys.executable,
        "tools/render_evidence_panel.py",
        "--matrix",
        str(matrix_path),
        "--exif",
        str(report_path),
        "--out",
        str(assets_dir),
    )

    expected = [
        "upload-validation-evidence-panel.svg",
        "upload-validation-evidence-panel-mobile.svg",
        "upload-validation-evidence-panel.es.svg",
        "upload-validation-evidence-panel-mobile.es.svg",
    ]
    for filename in expected:
        content = (assets_dir / filename).read_text(encoding="utf-8")
        assert "<svg" in content
        assert "zip-slip" in content
        assert "data:image/jpeg;base64" in content
    assert "Evidencia" in (assets_dir / "upload-validation-evidence-panel.es.svg").read_text(encoding="utf-8")
