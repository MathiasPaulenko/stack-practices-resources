"""Render and validate the terminal capture/verify evidence video."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".visual-work"
OUTPUTS = ROOT / "outputs"
TAPE = ROOT / "scripts" / "capture-verify-demo.tape"
VIDEO = OUTPUTS / "golden-master-capture-verify.mp4"
PNG = OUTPUTS / "golden-master-capture-verify.png"
POSTER = OUTPUTS / "golden-master-capture-verify-poster.webp"


def run(command, cwd=ROOT, timeout=60):
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True, timeout=timeout)
    return completed.returncode, completed.stdout + completed.stderr


def prepare_workdir():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    shutil.copy2(ROOT / "examples" / "golden_master.py", WORK / "golden_master.py")
    shutil.copy2(ROOT / "examples" / "inputs.txt", WORK / "inputs.txt")
    shutil.copy2(ROOT / "examples" / "line_echo.py", WORK / "original.py")
    source = (ROOT / "examples" / "line_echo.py").read_text(encoding="utf-8")
    old = "print(line.strip().upper()[::-1])"
    if old not in source:
        raise RuntimeError("visual mutation target not found in examples/line_echo.py")
    (WORK / "mutant.py").write_text(source.replace(old, "print(line.strip().upper())", 1), encoding="utf-8", newline="\n")


def validate_scenario():
    capture = run(
        [sys.executable, "golden_master.py", "capture", "inputs.txt", "baseline.tsv", "--", sys.executable, "original.py"],
        cwd=WORK,
    )
    passing = run(
        [sys.executable, "golden_master.py", "verify", "inputs.txt", "baseline.tsv", "--", sys.executable, "original.py"],
        cwd=WORK,
    )
    failing = run(
        [sys.executable, "golden_master.py", "verify", "inputs.txt", "baseline.tsv", "--", sys.executable, "mutant.py"],
        cwd=WORK,
    )
    if capture[0] != 0 or "captured 3 cases" not in capture[1]:
        raise RuntimeError("visual capture command did not capture 3 cases:\n" + capture[1])
    if passing[0] != 0 or "verified 3 cases" not in passing[1]:
        raise RuntimeError("visual verify command did not pass the unchanged target:\n" + passing[1])
    if failing[0] != 1 or failing[1].count("expected ") != 3:
        raise RuntimeError("visual mutant did not produce three hash mismatches:\n" + failing[1])


def optimize_video():
    optimized = VIDEO.with_name(VIDEO.stem + ".optimized.mp4")
    if optimized.exists():
        optimized.unlink()
    code, output = run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(VIDEO),
            "-c:v", "libx264", "-crf", "28", "-preset", "slow",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(optimized),
        ],
        timeout=120,
    )
    if code != 0 or not optimized.exists():
        raise RuntimeError("ffmpeg video optimization failed:\n" + output)
    if optimized.stat().st_size < VIDEO.stat().st_size:
        optimized.replace(VIDEO)
    else:
        optimized.unlink()


def make_poster():
    code, output = run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(PNG), "-c:v", "libwebp", "-quality", "84", str(POSTER)],
        timeout=60,
    )
    if code != 0 or not POSTER.exists():
        raise RuntimeError("ffmpeg poster conversion failed:\n" + output)


def validate_video():
    code, output = run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,pix_fmt:format=duration",
            "-of", "json", str(VIDEO),
        ],
        timeout=30,
    )
    if code != 0:
        raise RuntimeError("ffprobe failed:\n" + output)
    payload = json.loads(output)
    stream = payload["streams"][0]
    duration = float(payload["format"]["duration"])
    if stream["width"] != 1200 or stream["height"] != 600 or stream["pix_fmt"] != "yuv420p":
        raise RuntimeError(f"unexpected video geometry or pixel format: {stream}")
    if duration < 8:
        raise RuntimeError(f"visual evidence video is too short: {duration:.2f}s")
    if VIDEO.stat().st_size < 20_000 or POSTER.stat().st_size < 5_000:
        raise RuntimeError("visual evidence outputs are suspiciously small")
    return duration


def main():
    if not shutil.which("vhs"):
        raise SystemExit("vhs is required to render terminal evidence")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("ffmpeg and ffprobe are required for video validation")
    OUTPUTS.mkdir(exist_ok=True)
    for path in (VIDEO, PNG, POSTER):
        if path.exists():
            path.unlink()
    prepare_workdir()
    try:
        validate_scenario()
        code, output = run(["vhs", str(TAPE)], timeout=240)
        if code != 0 or not VIDEO.exists() or not PNG.exists():
            raise RuntimeError("vhs render failed or did not write outputs:\n" + output)
        optimize_video()
        make_poster()
        duration = validate_video()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    print(f"rendered capture/verify video: {duration:.2f}s, {VIDEO.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
