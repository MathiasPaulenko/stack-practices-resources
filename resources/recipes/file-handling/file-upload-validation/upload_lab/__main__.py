#!/usr/bin/env python3
"""Run the upload validation corpus against the Python, Node.js, and Java implementations."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from .validator import MIME_BY_EXTENSION, detect_binary_mime, extension_for, validate_upload

RUNTIMES = ("python", "nodejs", "java")


def javac_executable() -> str:
    if os.environ.get("JAVAC_CMD"):
        return os.environ["JAVAC_CMD"]
    java = os.environ.get("JAVA_CMD", "java")
    java_path = Path(java)
    if java_path.name.lower() in {"java", "java.exe"}:
        candidate = java_path.with_name("javac.exe" if java_path.suffix.lower() == ".exe" else "javac")
        if candidate.exists():
            return str(candidate)
    return "javac"


@lru_cache(maxsize=1)
def compiled_java_classes(root: str) -> str:
    out_dir = tempfile.mkdtemp(prefix="upload-validator-java-")
    run_command(
        [
            javac_executable(),
            "-d",
            out_dir,
            str(Path(root) / "java" / "UploadValidatorCore.java"),
            str(Path(root) / "java" / "UploadValidator.java"),
        ]
    )
    return out_dir


def run_command(command: list[str], timeout: int = 45) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, timeout=timeout, check=True)


def validator_command(runtime: str, root: Path, fixture_path: Path, filename_hex: str, declared_mime: str) -> list[str]:
    if runtime == "nodejs":
        return [
            "node",
            str(root / "node" / "upload_validator.js"),
            str(fixture_path),
            "--original-filename-hex",
            filename_hex,
            "--declared-mime",
            declared_mime,
        ]
    if runtime == "java":
        java = os.environ.get("JAVA_CMD", "java")
        return [
            java,
            str(root / "java" / "UploadValidator.java"),
            str(fixture_path),
            "--original-filename-hex",
            filename_hex,
            "--declared-mime",
            declared_mime,
        ]
    raise ValueError(f"unknown subprocess runtime: {runtime}")


def validate_with_runtime(runtime: str, root: Path, fixture_path: Path, entry: dict) -> dict:
    filename_hex = entry["original_filename"].encode("utf-8").hex()
    if runtime == "python":
        return validate_upload(fixture_path, entry["original_filename"], entry["declared_mime"])
    if runtime == "java":
        java = os.environ.get("JAVA_CMD", "java")
        completed = run_command(
            [
                java,
                "-cp",
                compiled_java_classes(str(root)),
                "UploadValidator",
                str(fixture_path),
                "--original-filename-hex",
                filename_hex,
                "--declared-mime",
                entry["declared_mime"],
            ]
        )
        return json.loads(completed.stdout)
    completed = run_command(validator_command(runtime, root, fixture_path, filename_hex, entry["declared_mime"]))
    return json.loads(completed.stdout)


def runtime_versions() -> dict:
    versions = {"python": platform.python_version()}
    try:
        versions["nodejs"] = run_command(["node", "--version"], timeout=10).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        versions["nodejs"] = "unavailable"
    java = os.environ.get("JAVA_CMD", "java")
    try:
        completed = subprocess.run([java, "-version"], text=True, capture_output=True, timeout=10, check=True)
        versions["java"] = (completed.stderr or completed.stdout).splitlines()[0]
    except (OSError, subprocess.CalledProcessError):
        versions["java"] = "unavailable"
    return versions


def naive_acceptance(entry: dict, data: bytes, pipeline: str) -> bool:
    if len(data) == 0 or len(data) > 5 * 1024 * 1024:
        return False
    ext = extension_for(entry["original_filename"])
    allowed_mimes = set(MIME_BY_EXTENSION.values())
    if pipeline == "extension_only":
        return ext in MIME_BY_EXTENSION
    if pipeline == "mime_only":
        return entry["declared_mime"] in allowed_mimes
    if pipeline == "magic_only":
        detected = detect_binary_mime(data)
        return detected in allowed_mimes
    raise ValueError(f"unknown naive pipeline: {pipeline}")


def summarize_pipelines(entries: list[dict], manifest_dir: Path, rows: list[dict]) -> dict:
    summary = {}
    for pipeline in ("extension_only", "mime_only", "magic_only"):
        valid_accepted = invalid_accepted = valid_total = invalid_total = 0
        for entry in entries:
            data = (manifest_dir / entry["path"]).read_bytes()
            accepted = naive_acceptance(entry, data, pipeline)
            if entry["kind"] == "valid":
                valid_total += 1
                valid_accepted += int(accepted)
            else:
                invalid_total += 1
                invalid_accepted += int(accepted)
        summary[pipeline] = {
            "valid_accepted": valid_accepted,
            "valid_total": valid_total,
            "invalid_accepted": invalid_accepted,
            "invalid_total": invalid_total,
        }

    valid_accepted = sum(1 for row in rows if row["kind"] == "valid" and row["accepted"])
    invalid_accepted = sum(1 for row in rows if row["kind"] == "invalid" and row["accepted"])
    valid_total = sum(1 for row in rows if row["kind"] == "valid")
    invalid_total = sum(1 for row in rows if row["kind"] == "invalid")
    summary["full_pipeline"] = {
        "valid_accepted": valid_accepted,
        "valid_total": valid_total,
        "invalid_accepted": invalid_accepted,
        "invalid_total": invalid_total,
    }
    return summary


def selected_runtimes(value: str) -> list[str]:
    if value == "all":
        return list(RUNTIMES)
    if value not in RUNTIMES:
        raise ValueError(f"unknown runtime: {value}")
    return [value]


def run_lab(manifest_path: Path, runtime_value: str, out_path: Path) -> dict:
    root = Path.cwd()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_dir = manifest_path.parent
    entries = manifest["fixtures"]
    runtimes = selected_runtimes(runtime_value)
    rows = []
    disagreements = []

    for entry in entries:
        fixture_path = manifest_dir / entry["path"]
        runtime_results = {}
        for runtime in runtimes:
            runtime_results[runtime] = validate_with_runtime(runtime, root, fixture_path, entry)

        canonical = runtime_results["python"] if "python" in runtime_results else next(iter(runtime_results.values()))
        comparisons = {
            runtime: (result["accepted"], result["reject_layer"])
            for runtime, result in runtime_results.items()
        }
        if len(set(comparisons.values())) != 1:
            disagreements.append({"id": entry["id"], "decisions": comparisons})

        rows.append(
            {
                "id": entry["id"],
                "kind": entry["kind"],
                "original_filename": entry["original_filename"],
                "declared_mime": entry["declared_mime"],
                "sha256": entry["sha256"],
                "size_bytes": entry["size_bytes"],
                "accepted": canonical["accepted"],
                "reject_layer": canonical["reject_layer"],
                "reason": canonical["reason"],
                "layers": canonical["layers"],
                "pixels": canonical.get("pixels"),
                "bytes_written_before_rejection": canonical["archive_policy"]["bytes_written_before_rejection"],
                "archive_policy": canonical["archive_policy"],
                "runtimes": runtime_results,
            }
        )

    agreement = {
        "total_fixtures": len(entries),
        "agreeing_fixtures": len(entries) - len(disagreements),
        "disagreements": disagreements,
    }
    evidence = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "manifest_generated_at": manifest["generated_at"],
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "methodology": {
            "command": f"python -m upload_lab --fixtures {manifest_path} --runtime {runtime_value} --out {out_path}",
            "policy": manifest["policy"],
            "versions": runtime_versions(),
            "notes": "Validators inspect archives in memory and never write entries before the complete archive policy passes.",
        },
        "runtimes": runtimes,
        "runtime_agreement": agreement,
        "pipeline_summary": summarize_pipelines(entries, manifest_dir, rows),
        "rows": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"[run] fixtures={len(entries)} runtimes={','.join(runtimes)}")
    print(f"[runtime agreement] {agreement['agreeing_fixtures']}/{agreement['total_fixtures']} fixtures agree")
    for pipeline, result in evidence["pipeline_summary"].items():
        print(
            f"[pipeline] {pipeline}: invalid accepted {result['invalid_accepted']}/{result['invalid_total']}; "
            f"valid accepted {result['valid_accepted']}/{result['valid_total']}"
        )
    print(f"[evidence] wrote {out_path}")
    return evidence


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", default="fixtures/manifest.json", type=Path)
    parser.add_argument("--runtime", default="all", choices=["all", *RUNTIMES])
    parser.add_argument("--out", default="evidence/upload-matrix.json", type=Path)
    args = parser.parse_args()
    run_lab(args.fixtures, args.runtime, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
