"""Render and optimize the terminal evidence capture."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "results" / "captures" / "sql-injection-harness-terminal.mp4"
OPTIMIZED = ROOT / "results" / "captures" / "sql-injection-harness-terminal.optimized.mp4"
POSTER = ROOT / "results" / "captures" / "sql-injection-harness-terminal-poster.webp"


def compose_env():
    env = os.environ.copy()
    env["COMPOSE_PROJECT_NAME"] = "sqlinjectionprevention"
    return env


def run(command):
    print("+ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, env=compose_env(), check=True)


def main():
    run(["docker", "compose", "build"])
    run(["vhs", "scripts/sql-injection-harness-terminal.tape"])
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
        "32",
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
        "55",
        str(POSTER),
    ])
    print("PASS terminal capture: results/captures/sql-injection-harness-terminal.mp4")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
