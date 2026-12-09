from __future__ import annotations

import asyncio
import platform
import shutil
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from typing import TextIO

from cancellation_experiment import run_experiment as run_cancellation
from control_experiment import run_experiment as run_control
from lab_common import OUTPUT_DIR, ROOT, write_json
from latency_experiment import run_experiment as run_latency
from memory_experiment import run_experiment as run_memory
from per_host_experiment import run_experiment as run_per_host


class TeeStdout:
    def __init__(self, stream: TextIO, path: Path) -> None:
        self.stream = stream
        self.path = path
        self.handle: TextIO | None = None

    def __enter__(self) -> TeeStdout:
        self.handle = self.path.open("w", encoding="utf-8")
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:  # type: ignore[no-untyped-def]
        if self.handle is not None:
            self.handle.close()

    def write(self, text: str) -> int:
        self.stream.write(text)
        if self.handle is not None:
            self.handle.write(text)
        return len(text)

    def flush(self) -> None:
        self.stream.flush()
        if self.handle is not None:
            self.handle.flush()


async def run_all_experiments() -> None:
    print("running control experiment")
    await run_control()
    print("running latency experiment")
    await run_latency()
    print("running memory/task-creation experiment")
    await run_memory()
    print("running per-host experiment")
    await run_per_host()
    print("running cancellation/permit experiment")
    await run_cancellation()


def write_metadata() -> None:
    metadata = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "aiohttp_version": version("aiohttp"),
        "aiolimiter_version": version("aiolimiter"),
        "experiments": [
            "control_experiment.py",
            "latency_experiment.py",
            "memory_experiment.py",
            "per_host_experiment.py",
            "cancellation_experiment.py",
        ],
        "methodology_note": (
            "Local microbenchmarks against aiohttp test servers. They compare mechanisms under controlled latency; "
            "they are not universal throughput promises for production networks."
        ),
    }
    write_json(OUTPUT_DIR / "experiment-metadata.json", metadata)


def main() -> None:
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(parents=True)
    original_stdout = sys.stdout
    with TeeStdout(original_stdout, OUTPUT_DIR / "run-log.txt") as tee:
        sys.stdout = tee  # type: ignore[assignment]
        try:
            asyncio.run(run_all_experiments())
        finally:
            sys.stdout = original_stdout
    write_metadata()
    print("wrote outputs/experiment-metadata.json")


if __name__ == "__main__":
    main()
