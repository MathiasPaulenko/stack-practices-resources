"""Validate the Terraform and Fastly artifacts in pinned Docker images."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
OUTPUT_DIR = ROOT / "outputs"
WORK_DIR = ROOT / ".validation"
FALCO_VERSION = "2.3.0"
FALCO_URL = f"https://github.com/ysugimoto/falco/releases/download/v{FALCO_VERSION}/falco-linux-amd64"
TERRAFORM_IMAGE = "hashicorp/terraform:1.17.3"
DEBIAN_IMAGE = "debian:bookworm-slim"
SHELLCHECK_IMAGE = "koalaman/shellcheck:v0.12.0"


def run(command: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, timeout=timeout, check=False)


def docker(args: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return run(["docker", *args], timeout=timeout)


def clean_output(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", text).strip()


def require_success(result: subprocess.CompletedProcess[str], label: str) -> str:
    output = clean_output(result.stdout + result.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"{label} failed with exit {result.returncode}\n{output}")
    return output


def ensure_falco(path: Path) -> None:
    if path.exists() and path.stat().st_size > 1_000_000:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(FALCO_URL, path)


def main() -> int:
    terraform_dir = WORK_DIR / "terraform"
    tools_dir = WORK_DIR / "tools"
    falco = tools_dir / "falco-linux-amd64"
    shutil.rmtree(terraform_dir, ignore_errors=True)
    terraform_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "cloudfront.tf", terraform_dir / "main.tf")
    ensure_falco(falco)

    sections: list[str] = []
    try:
        terraform_version = require_success(docker(["run", "--rm", TERRAFORM_IMAGE, "version"]), "terraform version")
        init_validate = docker(
            [
                "run",
                "--rm",
                "--entrypoint",
                "sh",
                "-v",
                f"{terraform_dir}:/work",
                "-w",
                "/work",
                TERRAFORM_IMAGE,
                "-c",
                "terraform fmt -check -diff && terraform init -backend=false -input=false >/tmp/init.out && terraform validate",
            ],
            timeout=300,
        )
        terraform_output = require_success(init_validate, "terraform validate")

        falco_version = require_success(
            docker(["run", "--rm", "-v", f"{tools_dir}:/tools", DEBIAN_IMAGE, "sh", "-c", "chmod +x /tools/falco-linux-amd64 && /tools/falco-linux-amd64 --version"]),
            "falco version",
        )
        lint = require_success(
            docker(["run", "--rm", "-v", f"{tools_dir}:/tools", "-v", f"{ROOT}:/work", "-w", "/work", DEBIAN_IMAGE, "sh", "-c", "/tools/falco-linux-amd64 lint -v fastly.vcl"]),
            "falco lint",
        )
        tests = require_success(
            docker(["run", "--rm", "-v", f"{tools_dir}:/tools", "-v", f"{ROOT}:/work", "-w", "/work", DEBIAN_IMAGE, "sh", "-c", "/tools/falco-linux-amd64 test -I . fastly.vcl"]),
            "falco test",
        )
        shellcheck_version = require_success(docker(["run", "--rm", SHELLCHECK_IMAGE, "--version"]), "shellcheck version")
        shellcheck = require_success(
            docker(["run", "--rm", "-v", f"{ROOT}:/mnt", SHELLCHECK_IMAGE, "/mnt/purge.sh"]),
            "shellcheck purge.sh",
        ) or "purge.sh: no findings"

        sections.extend(
            [
                "## Terraform",
                "$ docker run --rm hashicorp/terraform:1.17.3 version",
                terraform_version,
                "$ terraform fmt -check -diff && terraform init -backend=false -input=false && terraform validate",
                terraform_output,
                "## Fastly VCL",
                "$ falco --version",
                falco_version,
                "$ falco lint -v fastly.vcl",
                lint,
                "$ falco test -I . fastly.vcl",
                tests,
                "## Shell scripts",
                "$ shellcheck --version",
                shellcheck_version,
                "$ shellcheck purge.sh",
                shellcheck,
            ]
        )
    finally:
        shutil.rmtree(WORK_DIR, ignore_errors=True)

    measured_at = datetime.now(UTC).date().isoformat()
    document = "\n\n".join(
        [
            "CDN edge-cache artifact validation",
            f"date: {measured_at}",
            f"python: {sys.version.split()[0]}",
            "scope: syntax/provider validation only; no cloud resources were created",
            *sections,
        ]
    ) + "\n"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "validation.txt").write_text(document, encoding="utf-8")
    print(document)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
