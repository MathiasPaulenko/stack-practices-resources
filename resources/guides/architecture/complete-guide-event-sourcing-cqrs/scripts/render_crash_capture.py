"""Render and optimize the projection-crash terminal evidence capture."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "captures" / "event-sourcing-crash-recovery-terminal.mp4"
OPTIMIZED = ROOT / "captures" / "event-sourcing-crash-recovery-terminal.optimized.mp4"
POSTER = ROOT / "captures" / "event-sourcing-crash-recovery-terminal-poster.webp"


def run(command: list[str]) -> None:
    print("+ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    (ROOT / "captures").mkdir(exist_ok=True)
    run(["docker", "compose", "up", "-d", "--wait"])
    run([sys.executable, "-m", "lab.visual_crash_demo", "--delay", "0"])
    venv_bin = Path(sys.executable).parent
    os.environ["PATH"] = str(venv_bin) + os.pathsep + os.environ.get("PATH", "")
    run(["vhs", "scripts/event-sourcing-crash-terminal.tape"])
    run([
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-i",
        str(CAPTURE),
        "-c:v",
        "libx264",
        "-preset",
        "veryslow",
        "-crf",
        "31",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(OPTIMIZED),
    ])
    OPTIMIZED.replace(CAPTURE)
    run([
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-sseof",
        "-0.1",
        "-i",
        str(CAPTURE),
        "-frames:v",
        "1",
        "-update",
        "1",
        "-quality",
        "58",
        str(POSTER),
    ])
    print("PASS terminal capture: captures/event-sourcing-crash-recovery-terminal.mp4")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
