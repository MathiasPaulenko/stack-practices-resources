#!/usr/bin/env python3
"""Measure the size and rebuild cost of Docker build optimization levers."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "benchmarks"
RESULTS_DIR = BENCH_DIR / "results"
BUILDER_NAME = "stackp-msopt-bench"
IMAGE_PREFIX = "stackp-msopt-bench"

LANGUAGES = {
    "node": {
        "files": ["package.json", "package-lock.json", "index.js"],
        "source_file": "index.js",
        "dependency_file": "package.json",
        "bases": ["node:20-bookworm", "node:20-alpine"],
        "dockerfiles": {
            "baseline": BENCH_DIR / "node" / "Dockerfile.baseline",
            "naive": BENCH_DIR / "node" / "Dockerfile.naive",
            "ordered": BENCH_DIR / "node" / "Dockerfile.ordered",
            "cachemount": ROOT / "Dockerfile.node",
        },
    },
    "python": {
        "files": ["requirements.txt", "app.py"],
        "source_file": "app.py",
        "dependency_file": "requirements.txt",
        "bases": ["python:3.12", "python:3.12-slim"],
        "dockerfiles": {
            "baseline": BENCH_DIR / "python" / "Dockerfile.baseline",
            "naive": BENCH_DIR / "python" / "Dockerfile.naive",
            "ordered": BENCH_DIR / "python" / "Dockerfile.ordered",
            "cachemount": ROOT / "Dockerfile.python",
        },
    },
    "go": {
        "files": ["go.mod", "go.sum", "server.go"],
        "source_file": "server.go",
        "dependency_file": "go.mod",
        "bases": ["golang:1.22-bookworm", "golang:1.22-alpine"],
        "dockerfiles": {
            "baseline": BENCH_DIR / "go" / "Dockerfile.baseline",
            "naive": BENCH_DIR / "go" / "Dockerfile.naive",
            "ordered": BENCH_DIR / "go" / "Dockerfile.ordered",
            "cachemount": ROOT / "Dockerfile.go-optimized",
        },
    },
    "java": {
        "files": ["build.gradle", "settings.gradle", "src"],
        "source_file": "src/main/java/com/example/demo/DemoApplication.java",
        "dependency_file": "build.gradle",
        "bases": [
            "gradle:8.7-jdk21",
            "gradle:8.7-jdk21-alpine",
            "eclipse-temurin:21-jre-alpine",
        ],
        "dockerfiles": {
            "baseline": BENCH_DIR / "java" / "Dockerfile.baseline",
            "naive": BENCH_DIR / "java" / "Dockerfile.naive",
            "ordered": BENCH_DIR / "java" / "Dockerfile.ordered",
            "cachemount": ROOT / "Dockerfile.java",
        },
    },
}

VARIANTS = ("baseline", "naive", "ordered", "cachemount")


def run(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(
            "command failed: {}\n{}".format(
                " ".join(cmd), (proc.stdout + proc.stderr)[-4000:]
            )
        )
    return proc


def ensure_builder(clean: bool) -> None:
    exists = run(
        ["docker", "buildx", "inspect", BUILDER_NAME], check=False
    ).returncode == 0
    if exists and clean:
        run(["docker", "buildx", "rm", BUILDER_NAME])
        exists = False
    if not exists:
        run(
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
    run(["docker", "buildx", "inspect", "--bootstrap", BUILDER_NAME])


def copy_project(language: str, destination: Path, include_dockerignore: bool) -> None:
    spec = LANGUAGES[language]
    for item in spec["files"]:
        src = ROOT / item
        dst = destination / item
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    if include_dockerignore:
        shutil.copy2(ROOT / ".dockerignore", destination / ".dockerignore")


def write_context_noise(context: Path, language: str, variant: str) -> None:
    rng = random.Random(f"20261221:{language}:{variant}")
    noise_files = {
        ".git/objects/pack/pack-benchmark.pack": 12 * 1024 * 1024,
        "coverage/lcov.info": 1024 * 1024,
    }
    for relative, size in noise_files.items():
        path = context / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(rng.randbytes(size))


def write_run_salt(context: Path) -> None:
    """Write a unique-per-run file so cache entries never carry over between runs.

    The fixture is otherwise deterministic: identical noise and mutation content produce
    byte-identical contexts, and BuildKit's content-addressed cache would silently turn a
    second run's rebuilds into no-ops.
    """
    token = f"{time.time()}-{random.SystemRandom().getrandbits(64):016x}"
    (context / "benchmark-run-salt.txt").write_text(f"{token}" + chr(10), encoding="utf-8")


def mutate_source(language: str, context: Path) -> None:
    path = context / LANGUAGES[language]["source_file"]
    with path.open("a", encoding="utf-8") as fh:
        if language == "python":
            fh.write("\n# benchmark source change\n")
        else:
            fh.write("\n// benchmark source change\n")


def mutate_dependency_manifest(language: str, context: Path) -> None:
    path = context / LANGUAGES[language]["dependency_file"]
    if language == "node":
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("scripts", {})["benchmark-dependency-change"] = "true"
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    elif language in {"python", "go"}:
        with path.open("a", encoding="utf-8") as fh:
            fh.write("\n# benchmark dependency manifest change\n" if language == "python" else "\n// benchmark dependency manifest change\n")
    else:
        with path.open("a", encoding="utf-8") as fh:
            fh.write("\n// benchmark dependency manifest change\n")


def parse_context_bytes(log: str) -> int | None:
    in_context_block = False
    found: list[int] = []
    units = {"B": 1, "kB": 1000, "MB": 1000**2, "GB": 1000**3}
    for line in log.splitlines():
        if re.match(r"^#\d+ \[internal\] load build context", line):
            in_context_block = True
            continue
        if in_context_block and re.match(r"^#\d+ \[", line):
            in_context_block = False
        if in_context_block and "transferring context:" in line:
            match = re.search(r"transferring context:\s*([0-9.]+)(B|kB|MB|GB)", line)
            if match:
                found.append(int(float(match.group(1)) * units[match.group(2)]))
    return max(found) if found else None


def directory_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def build_image(
    context: Path,
    dockerfile: Path,
    tag: str,
    *,
    no_cache: bool = False,
) -> tuple[float, str, int]:
    cmd = [
        "docker",
        "buildx",
        "build",
        "--builder",
        BUILDER_NAME,
        "--load",
        "--progress=plain",
        "-f",
        str(dockerfile),
        "-t",
        tag,
    ]
    if no_cache:
        cmd.append("--no-cache")
    cmd.append(str(context))
    started = time.monotonic()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = time.monotonic() - started
    output = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"build failed for {tag}\n{output[-5000:]}")
    context_bytes = parse_context_bytes(output)
    if context_bytes is None:
        context_bytes = directory_bytes(context)
    return elapsed, output, context_bytes


def image_size(tag: str) -> int:
    proc = run(["docker", "image", "inspect", tag, "--format", "{{.Size}}"])
    return int(proc.stdout.strip())


def smoke_test(language: str, tag: str) -> str:
    container_port = {"node": 3000, "python": 8000, "go": 8080, "java": 8080}[language]
    proc = run(
        ["docker", "run", "-d", "-p", f"127.0.0.1:0:{container_port}", tag]
    )
    container = proc.stdout.strip()
    try:
        inspect = run(["docker", "port", container, f"{container_port}/tcp"])
        host_port = inspect.stdout.strip().splitlines()[0].rsplit(":", 1)[1]
        url = f"http://127.0.0.1:{host_port}/"
        last_error: Exception | None = None
        for _ in range(30):
            try:
                body = urllib.request.urlopen(url, timeout=1).read().decode("utf-8")
                if "ok" in body:
                    return body.strip()
            except Exception as exc:  # service may still be starting
                last_error = exc
            time.sleep(1)
        raise RuntimeError(f"smoke test failed for {tag}: {last_error}")
    finally:
        run(["docker", "rm", "-f", container], check=False)


def image_history_lines(tag: str) -> list[str]:
    proc = run(
        [
            "docker",
            "history",
            tag,
            "--no-trunc",
            "--format",
            "{{.Size}}\t{{.CreatedBy}}",
        ]
    )
    return proc.stdout.splitlines()[:12]


def prune_cache_mounts() -> None:
    run(
        [
            "docker",
            "buildx",
            "prune",
            "--builder",
            BUILDER_NAME,
            "--filter",
            "type=exec.cachemount",
            "-f",
        ]
    )


def prewarm_base_images(images: list[str]) -> None:
    with tempfile.TemporaryDirectory(prefix="msopt-prewarm-") as tmp:
        tmp_path = Path(tmp)
        for image in sorted(set(images)):
            dockerfile = tmp_path / "Dockerfile"
            dockerfile.write_text(f"FROM {image}\n", encoding="utf-8")
            run(
                [
                    "docker",
                    "buildx",
                    "build",
                    "--builder",
                    BUILDER_NAME,
                    "--progress=plain",
                    "-f",
                    str(dockerfile),
                    str(tmp_path),
                ]
            )


def image_digest(image: str) -> str | None:
    proc = run(["docker", "buildx", "imagetools", "inspect", image], check=False)
    if proc.returncode != 0:
        return None
    match = re.search(r"^Digest:\s*(sha256:[a-f0-9]+)", proc.stdout, re.MULTILINE)
    return match.group(1) if match else None


def collect_environment(images: list[str]) -> dict[str, object]:
    server = run(["docker", "version", "--format", "{{.Server.Version}}"]).stdout.strip()
    buildx = run(["docker", "buildx", "version"]).stdout.strip().split()[1]
    return {
        "dockerServer": server,
        "buildx": buildx,
        "hostOs": platform.system().lower(),
        "hostArch": platform.machine().lower(),
        "baseImageDigests": {
            image: image_digest(image) for image in sorted(set(images))
        },
    }


def write_csv(rows: list[dict[str, object]], path: Path) -> None:
    fields = [
        "language",
        "variant",
        "imageBytes",
        "contextBytes",
        "coldBuildSeconds",
        "sourceRebuildSeconds",
        "dependencyRebuildSeconds",
    ]
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row[field] for field in fields})


def read_inventory_histories(path: Path) -> dict[tuple[str, str], list[str]]:
    if not path.exists():
        return {}
    histories: dict[tuple[str, str], list[str]] = {}
    current: tuple[str, str] | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            language, variant = line[3:].split(" / ", 1)
            current = (language, variant)
            histories[current] = []
        elif current and line and not line.startswith("image bytes: "):
            histories[current].append(line)
    return histories


def write_inventory(rows: list[dict[str, object]], path: Path) -> None:
    previous = read_inventory_histories(path)
    lines = []
    for row in rows:
        key = (str(row["language"]), str(row["variant"]))
        history = row.get("history") or previous.get(key, [])
        lines.append(f"## {row['language']} / {row['variant']}")
        lines.append(f"image bytes: {row['imageBytes']}")
        lines.extend(str(line) for line in history)
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def measure(languages: list[str], variants: list[str], clean: bool, clean_cache_mounts: bool) -> dict[str, object]:
    ensure_builder(clean=clean)
    if clean_cache_mounts:
        prune_cache_mounts()
    all_bases = [
        base
        for language in languages
        for base in LANGUAGES[language]["bases"]
    ]
    prewarm_base_images(all_bases)

    rows: list[dict[str, object]] = []
    tags: list[str] = []
    for language in languages:
        for variant in variants:
            dockerfile = LANGUAGES[language]["dockerfiles"][variant]
            tag = f"{IMAGE_PREFIX}/{language}-{variant}:latest"
            tags.append(tag)
            with tempfile.TemporaryDirectory(prefix="msopt-context-") as tmp:
                context = Path(tmp)
                copy_project(
                    language,
                    context,
                    include_dockerignore=variant in {"ordered", "cachemount"},
                )
                write_context_noise(context, language, variant)
                write_run_salt(context)

                cold_seconds, cold_log, context_bytes = build_image(
                    context, dockerfile, tag, no_cache=True
                )
                size_bytes = image_size(tag)

                mutate_source(language, context)
                source_seconds, _, _ = build_image(context, dockerfile, tag)

                mutate_dependency_manifest(language, context)
                dependency_seconds, _, _ = build_image(context, dockerfile, tag)

                smoke_output = smoke_test(language, tag)

                rows.append(
                    {
                        "language": language,
                        "variant": variant,
                        "imageBytes": size_bytes,
                        "contextBytes": context_bytes,
                        "coldBuildSeconds": round(cold_seconds, 2),
                        "sourceRebuildSeconds": round(source_seconds, 2),
                        "dependencyRebuildSeconds": round(dependency_seconds, 2),
                        "smokeOutput": smoke_output,
                        "history": image_history_lines(tag),
                        "tag": tag,
                        "coldLogTail": cold_log.splitlines()[-12:],
                    }
                )
                print(f"measured {language}/{variant}", flush=True)

    environment = collect_environment(all_bases)
    previous_path = RESULTS_DIR / "build-matrix.json"
    measured_at = date.today().isoformat()
    previous_rows: list[dict[str, object]] = []
    previous_methodology: dict[str, object] = {}
    if previous_path.exists():
        try:
            previous = json.loads(previous_path.read_text(encoding="utf-8"))
            previous_methodology = previous["methodology"]
            previous_rows = previous["rows"]
        except (KeyError, json.JSONDecodeError):
            pass

    previous_digests = previous_methodology.get("baseImageDigests", {})
    if isinstance(previous_digests, dict):
        environment["baseImageDigests"] = {
            **previous_digests,
            **environment["baseImageDigests"],
        }

    measured_cases = {(row["language"], row["variant"]) for row in rows}
    rows = [
        row
        for row in previous_rows
        if (row.get("language"), row.get("variant")) not in measured_cases
    ] + rows
    language_order = {language: index for index, language in enumerate(sorted(LANGUAGES))}
    variant_order = {variant: index for index, variant in enumerate(VARIANTS)}
    rows.sort(
        key=lambda row: (
            language_order[str(row["language"])],
            variant_order[str(row["variant"])],
        )
    )

    result = {
        "methodology": {
            "measuredAt": measured_at,
            **environment,
            "runsPerConfiguration": 1,
            "elapsedTime": "wall-clock seconds for docker buildx build --load, including image export/import",
            "cacheProtocol": "dedicated docker-container builder; cold builds use --no-cache after base-image prewarm; rebuilds reuse that builder cache",
            "cacheMountsPrunedBeforeRun": clean_cache_mounts,
            "contextFixture": "each run copies only the language project and adds deterministic per-case ignored noise: a 12 MiB fake .git pack plus 1 MiB coverage output",
            "dependencyChange": "the manifest is edited so the dependency layer invalidates; installed dependency versions remain constant",
            "caveat": "single-run timings on one workstation are decision evidence, not universal benchmarks; rerun the harness on your own runner before sizing CI SLOs",
        },
        "rows": [
            {key: value for key, value in row.items() if key != "history"}
            for row in rows
        ],
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "build-matrix.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(rows, RESULTS_DIR / "build-matrix.csv")
    write_inventory(rows, RESULTS_DIR / "image-inventory.txt")

    for tag in tags:
        run(["docker", "image", "rm", "-f", tag], check=False)

    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--languages", nargs="+", choices=sorted(LANGUAGES), default=sorted(LANGUAGES))
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    parser.add_argument("--clean", action="store_true", help="recreate the dedicated builder before measuring")
    parser.add_argument("--builder-name", default=BUILDER_NAME, help="dedicated buildx builder name")
    parser.add_argument("--clean-cache-mounts", action="store_true", help="prune cache mounts inside the dedicated builder before measuring")
    return parser.parse_args()


def main() -> int:
    global BUILDER_NAME
    args = parse_args()
    BUILDER_NAME = args.builder_name
    try:
        measure(args.languages, args.variants, args.clean, args.clean_cache_mounts)
    except Exception as exc:
        print(f"measurement failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
