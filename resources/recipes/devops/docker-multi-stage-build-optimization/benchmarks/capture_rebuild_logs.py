#!/usr/bin/env python3
"""Capture the cache mechanics of source rebuilds as plain-progress logs.

The matrix measures wall-clock times; this script preserves WHAT the cache
actually does in a naive versus a dependency-first rebuild. It writes full
--progress=plain logs to benchmarks/results/rebuild-excerpts/ without touching
build-matrix.json, and refuses to version excerpts that do not show the
expected contrast — an ordered log without CACHED dependency steps or a naive
log that still hits the dependency cache would mean the excerpt does not
discriminate.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure_builds as mb

OUT_DIR = mb.RESULTS_DIR / "rebuild-excerpts"

# Step fragments that prove the dependency work re-executed or stayed cached.
# In --progress=plain output a step header is followed by its own `CACHED`
# line when the layer hits, so detection has to track steps across lines.
DEPENDENCY_STEP = {
    "node": {"naive": "npm ci", "ordered": "npm ci"},
    "python": {"naive": "pip install", "ordered": "pip install"},
    "go": {"naive": "go mod download", "ordered": "go mod download"},
    "java": {"naive": "bootJar", "ordered": "resolveRuntimeDependencies"},
}


def dependency_step_states(log: str, needle: str) -> dict[str, bool]:
    """Return whether steps matching the needle ran and whether any hit cache."""
    steps: list[tuple[str, bool]] = []
    current: str | None = None
    cached = False
    for line in log.splitlines():
        header = re.match(r"^#\d+ \[[^\]]+\] (.*)", line)
        if header:
            if current is not None:
                steps.append((current, cached))
            current = header.group(1)
            cached = False
            continue
        if re.match(r"^#\d+ CACHED", line):
            cached = True
    if current is not None:
        steps.append((current, cached))
    return {
        "ran": any(needle in head and not hit for head, hit in steps),
        "cached": any(needle in head and hit for head, hit in steps),
    }


def capture(language: str, variant: str, logs: dict[str, str], timings: dict[str, float]) -> None:
    spec = mb.LANGUAGES[language]
    dockerfile = spec["dockerfiles"][variant]
    tag = f"{mb.IMAGE_PREFIX}/{language}-{variant}-excerpt:latest"
    with tempfile.TemporaryDirectory(prefix="msopt-excerpt-") as tmp:
        context = Path(tmp)
        mb.copy_project(language, context, include_dockerignore=variant in {"ordered", "cachemount"})
        mb.write_context_noise(context, language, variant)
        mb.write_run_salt(context)
        _, cold_log, _ = mb.build_image(context, dockerfile, tag, no_cache=True)
        mb.mutate_source(language, context)
        seconds, log, _ = mb.build_image(context, dockerfile, tag)
    mb.run(["docker", "image", "rm", "-f", tag], check=False)
    name = f"{language}-{variant}-source-rebuild"
    logs[name] = log
    logs[f"{language}-{variant}-cold-build"] = cold_log
    timings[name] = round(seconds, 2)


def main() -> int:
    languages = sorted(mb.LANGUAGES)
    try:
        mb.ensure_builder(clean=False)
        all_bases = [base for language in languages for base in mb.LANGUAGES[language]["bases"]]
        mb.prewarm_base_images(all_bases)
        logs: dict[str, str] = {}
        timings: dict[str, float] = {}
        for language in languages:
            for variant in ("naive", "ordered"):
                capture(language, variant, logs, timings)
                print(f"captured {language}/{variant}", flush=True)

        failures = []
        for name, log in logs.items():
            if not name.endswith("source-rebuild"):
                continue
            language, variant = name.split("-")[:2]
            states = dependency_step_states(log, DEPENDENCY_STEP[language][variant])
            if variant == "ordered" and not states["cached"]:
                failures.append(f"{name}: dependency step is not CACHED — excerpt does not show the mechanism")
            if variant == "naive" and states["cached"] and not states["ran"]:
                failures.append(f"{name}: dependency step stayed cached — excerpt does not discriminate")
        if failures:
            for failure in failures:
                print(f"excerpt validation failed: {failure}", file=sys.stderr)
            return 1

        OUT_DIR.mkdir(parents=True, exist_ok=True)
        for name, log in logs.items():
            (OUT_DIR / f"{name}.log").write_text(log, encoding="utf-8")
        metadata = {
            "capturedAt": mb.date.today().isoformat(),
            "environment": mb.collect_environment(all_bases),
            "rebuildSecondsThisCapture": timings,
            "note": (
                "Structural capture of source-edit rebuilds, independent of the timed matrix run. "
                "Wall-clock times here describe this capture only; the benchmark timings live in build-matrix.json. "
                "The cold-build logs contain the full transferring-context lines behind the contextBytes column: "
                "variants without .dockerignore transfer the whole fixture including the noise files, "
                "variants with .dockerignore transfer only a few kilobytes. "
                "The rebuild logs show the cache mechanism (CACHED dependency steps) and the incremental "
                "context re-transfer of a warm rebuild. Each capture writes a unique benchmark-run-salt.txt "
                "into the context so cache entries from previous captures or matrix runs cannot turn these "
                "rebuilds into no-ops."
            ),
        }
        (OUT_DIR / "capture-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    except Exception as exc:
        print(f"capture failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
