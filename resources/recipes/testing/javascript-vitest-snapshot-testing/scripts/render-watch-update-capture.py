"""Render and optimize the watch-mode snapshot update capture."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "artifacts" / "vitest-watch-update.mp4"
OPTIMIZED = ROOT / "artifacts" / "vitest-watch-update.optimized.mp4"
POSTER = ROOT / "artifacts" / "vitest-watch-update-poster.webp"
METADATA = ROOT / "artifacts" / "watch-update-capture.json"
UPDATED_SNAPSHOT = (
    ROOT
    / ".tmp"
    / "watch-update-demo"
    / "__snapshots__"
    / "Scenario.test.jsx.snap"
)


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    print("+ " + " ".join(command), flush=True)
    return subprocess.run(
        command,
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def first_output_line(command: list[str]) -> str:
    result = subprocess.run(
        command,
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout.strip().splitlines()[0]


def main() -> None:
    run(["vhs", "scripts/watch-update-demo.tape"])

    if not UPDATED_SNAPSHOT.exists():
        raise RuntimeError("watch demo did not leave an updated snapshot")
    updated = UPDATED_SNAPSHOT.read_text(encoding="utf-8")
    if "scenario-card--warning" not in updated or "<strong>" not in updated:
        raise RuntimeError("watch demo snapshot does not contain the approved changed output")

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
        "30",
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
        "60",
        str(POSTER),
    ])

    probe = run([
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration,size",
        "-of",
        "json",
        str(CAPTURE),
    ])
    probe_data = json.loads(probe.stdout)["format"]
    vitest_package = json.loads((ROOT / "node_modules" / "vitest" / "package.json").read_text(encoding="utf-8"))
    metadata = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "environment": {
            "platform": sys.platform,
            "node": first_output_line(["node", "--version"]),
            "vitest": vitest_package["version"],
            "vhs": first_output_line(["vhs", "--version"]),
            "ffmpeg": first_output_line(["ffmpeg", "-version"]),
            "captureShell": "bash",
        },
        "sourceTape": "scripts/watch-update-demo.tape",
        "fixture": ".tmp/watch-update-demo",
        "capture": "artifacts/vitest-watch-update.mp4",
        "poster": "artifacts/vitest-watch-update-poster.webp",
        "durationSeconds": round(float(probe_data["duration"]), 2),
        "captureBytes": int(probe_data["size"]),
        "posterBytes": POSTER.stat().st_size,
        "captureSha256": sha256(CAPTURE),
        "posterSha256": sha256(POSTER),
        "verification": "The .tmp watch fixture snapshot contains the changed scenario-card--warning output after the real `u` keypress.",
    }
    METADATA.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print("PASS watch capture: artifacts/vitest-watch-update.mp4")


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, RuntimeError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
