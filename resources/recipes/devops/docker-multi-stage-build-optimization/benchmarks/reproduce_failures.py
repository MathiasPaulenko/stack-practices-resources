#!/usr/bin/env python3
"""Reproduce the runtime and build failures cited by the recipe."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPTS = ROOT / "failure-receipts"
MATRIX = ROOT / "benchmarks" / "results" / "build-matrix.json"
PREFIX = "stackp-msopt-failure"
BUILDER_NAME = "stackp-msopt-bench"


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True)


def ensure_builder() -> None:
    exists = run(["docker", "buildx", "inspect", BUILDER_NAME]).returncode == 0
    if not exists:
        created = run(
            [
                "docker",
                "buildx",
                "create",
                "--name",
                BUILDER_NAME,
                "--driver",
                "docker-container",
            ]
        )
        if created.returncode != 0:
            raise RuntimeError("could not create failure-receipt builder\n" + tail(created.stdout + created.stderr))


def build(context: Path, tag: str) -> subprocess.CompletedProcess[str]:
    return run(
        [
            "docker",
            "buildx",
            "build",
            "--builder",
            BUILDER_NAME,
            "--load",
            "--progress=plain",
            "-t",
            tag,
            str(context),
        ]
    )


def cleanup(tag: str) -> None:
    run(["docker", "image", "rm", "-f", tag])


def measured_date() -> str:
    if MATRIX.exists():
        try:
            return json.loads(MATRIX.read_text(encoding="utf-8"))["methodology"]["measuredAt"]
        except (KeyError, json.JSONDecodeError):
            pass
    return "not recorded"


def write_receipt(name: str, title: str, command: str, output: str, correction: str) -> None:
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    text = (
        f"{title}\n"
        f"measurement date: {measured_date()}\n\n"
        f"command:\n{command}\n\n"
        f"observed output:\n{output.strip()}\n\n"
        f"correction:\n{correction}\n"
    )
    (RECEIPTS / name).write_text(text, encoding="utf-8")
    print(RECEIPTS / name)


def tail(text: str, lines: int = 36) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


def java_missing_user(tmp: Path) -> None:
    context = tmp / "java-missing-user"
    context.mkdir()
    (context / "Dockerfile").write_text(
        'FROM eclipse-temurin:21-jre-alpine\nUSER temurin\nENTRYPOINT ["java", "-version"]\n',
        encoding="utf-8",
    )
    tag = f"{PREFIX}-java-user:latest"
    built = build(context, tag)
    if built.returncode != 0:
        raise RuntimeError("java missing-user fixture did not build\n" + tail(built.stdout + built.stderr))
    executed = run(["docker", "run", "--rm", tag])
    cleanup(tag)
    output = executed.stdout + executed.stderr
    if executed.returncode == 0 or "unable to find user" not in output:
        raise RuntimeError("java missing-user fixture did not fail as expected\n" + tail(output))
    write_receipt(
        "java-missing-user.txt",
        "eclipse-temurin Alpine has no convenience 'temurin' user",
        "docker run --rm <image-built-from fixture>",
        tail(output),
        "Create the account before USER (addgroup/adduser), use a numeric UID, or omit USER explicitly.",
    )


def python_copied_venv(tmp: Path) -> None:
    context = tmp / "python-copied-venv"
    context.mkdir()
    (context / "Dockerfile").write_text(
        "FROM python:3.11-slim AS builder\n"
        "RUN python -m venv /opt/venv\n"
        "FROM gcr.io/distroless/python3-debian12\n"
        "COPY --from=builder /opt/venv /opt/venv\n"
        'ENTRYPOINT ["/opt/venv/bin/python", "-c", "print(\'ok\')"]\n',
        encoding="utf-8",
    )
    tag = f"{PREFIX}-python-venv:latest"
    built = build(context, tag)
    if built.returncode != 0:
        raise RuntimeError("python copied-venv fixture did not build\n" + tail(built.stdout + built.stderr))
    executed = run(["docker", "run", "--rm", tag])
    cleanup(tag)
    output = executed.stdout + executed.stderr
    if executed.returncode == 0:
        raise RuntimeError("python copied-venv fixture unexpectedly ran\n" + tail(output))
    write_receipt(
        "python-copied-venv.txt",
        "A copied Python venv points at the builder interpreter path",
        "docker run --rm <image-built-from fixture>",
        tail(output),
        "Install packages with pip --target and copy that directory, or use a runtime that contains the same interpreter path.",
    )


def go_dynamic_scratch(tmp: Path) -> None:
    context = tmp / "go-dynamic-scratch"
    context.mkdir()
    (context / "server.go").write_text(
        'package main\n\nimport (\n    "fmt"\n    "net/http"\n)\n\nfunc main() {\n    http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) { fmt.Fprintln(w, "ok") })\n    _ = http.ListenAndServe(":8080", nil)\n}\n',
        encoding="utf-8",
    )
    (context / "go.mod").write_text("module example.com/dynamicserver\n\ngo 1.22\n", encoding="utf-8")
    (context / "Dockerfile").write_text(
        "FROM golang:1.22-bookworm AS builder\n"
        "WORKDIR /build\n"
        "COPY go.mod server.go .\n"
        "RUN CGO_ENABLED=1 go build -buildvcs=false -ldflags=\"-linkmode=external\" -o server .\n"
        "RUN ldd ./server\n"
        "FROM scratch\n"
        "COPY --from=builder /build/server /server\n"
        'ENTRYPOINT ["/server"]\n',
        encoding="utf-8",
    )
    tag = f"{PREFIX}-go-dynamic:latest"
    built = build(context, tag)
    if built.returncode != 0:
        raise RuntimeError("go dynamic fixture did not build\n" + tail(built.stdout + built.stderr))
    executed = run(["docker", "run", "--rm", tag])
    cleanup(tag)
    output = executed.stdout + executed.stderr
    if executed.returncode == 0:
        raise RuntimeError("go dynamic fixture unexpectedly ran\n" + tail(output))
    write_receipt(
        "go-dynamic-scratch.txt",
        "A dynamically linked Go binary cannot start on scratch",
        "docker run --rm <image-built-from fixture>",
        tail(output),
        "Build with CGO_ENABLED=0 for a static binary, copy the required loader/libraries, or use a minimal glibc/musl base instead of scratch.",
    )


def go_vcs_noise(tmp: Path) -> None:
    context = tmp / "go-vcs-noise"
    context.mkdir()
    (context / "go.mod").write_text("module example.com/vcsnoise\n\ngo 1.22\n", encoding="utf-8")
    (context / "main.go").write_text('package main\n\nfunc main() {}\n', encoding="utf-8")
    for cmd in (
        ["git", "init"],
        ["git", "add", "go.mod", "main.go"],
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "fixture"],
    ):
        proc = run([*cmd[:1], "-C", str(context), *cmd[1:]])
        if proc.returncode != 0:
            raise RuntimeError("could not create git fixture\n" + tail(proc.stdout + proc.stderr))
    objects = context / ".git" / "objects"
    for path in objects.rglob("*"):
        os.chmod(path, stat.S_IWRITE)
    shutil.rmtree(objects)
    (context / "Dockerfile").write_text(
        "FROM golang:1.22-alpine\n"
        "WORKDIR /build\n"
        "RUN apk add --no-cache git\n"
        "COPY . .\n"
        "RUN CGO_ENABLED=0 go build -o server .\n",
        encoding="utf-8",
    )
    tag = f"{PREFIX}-go-vcs:latest"
    built = build(context, tag)
    output = built.stdout + built.stderr
    if built.returncode == 0:
        cleanup(tag)
        raise RuntimeError("go VCS fixture unexpectedly built")
    if "error obtaining VCS status" not in output:
        raise RuntimeError("go VCS fixture failed for another reason\n" + tail(output))
    write_receipt(
        "go-vcs-status.txt",
        "Go 1.18+ VCS stamping fails when copied .git metadata is corrupted inside the builder",
        "docker buildx build --load -t <fixture> .",
        tail(output),
        "Add -buildvcs=false to container builds or exclude .git with .dockerignore; the optimized Dockerfile does both.",
    )


def main() -> int:
    try:
        ensure_builder()
        with tempfile.TemporaryDirectory(prefix="msopt-failures-") as tmpdir:
            tmp = Path(tmpdir)
            java_missing_user(tmp)
            python_copied_venv(tmp)
            go_dynamic_scratch(tmp)
            go_vcs_noise(tmp)
    except Exception as exc:
        print(f"failure reproduction failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
