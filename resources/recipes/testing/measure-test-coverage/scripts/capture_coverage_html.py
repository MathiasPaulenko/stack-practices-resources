#!/usr/bin/env python3
"""Capture the real coverage.py HTML report for the combined Python fixture."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / ".lab"
FIGURES = ROOT / "figures"


def run(command: list[str], cwd: Path = ROOT) -> None:
    result = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


def browser_executable() -> str:
    if os.environ.get("CHROME_PATH"):
        return os.environ["CHROME_PATH"]
    candidates = [
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise RuntimeError("Chrome, Chromium, or Edge is required to capture the HTML report")


def ffmpeg_executable() -> str:
    if os.environ.get("FFMPEG_PATH"):
        return os.environ["FFMPEG_PATH"]
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is required to crop and encode the WebP capture")
    return ffmpeg


def capture_variant(report: Path, browser: str, ffmpeg: str, width: int, height: int, crop_width: int, crop_height: int, output_name: str) -> Path:
    raw_png = LAB / f"coverage-html-branch-report-{width}.png"
    run(
        [
            browser,
            "--headless",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={width},{height}",
            f"--screenshot={raw_png}",
            report.as_uri(),
        ]
    )
    output = FIGURES / output_name
    run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(raw_png),
            "-vf",
            f"crop={crop_width}:{crop_height}:0:0",
            "-c:v",
            "libwebp",
            "-quality",
            "92",
            str(output),
        ]
    )
    if not output.exists() or output.stat().st_size < 5_000:
        raise RuntimeError(f"the WebP capture was not written correctly: {output}")
    return output


def main() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import verify_lab

    python = verify_lab.ensure_python_deps()
    verify_lab.verify_python()
    html_dir = LAB / "htmlcov"
    run([str(python), "-m", "coverage", "html", "-d", str(html_dir)], ROOT / "python")
    shipping_pages = sorted(html_dir.glob("z_*_shipping_py.html"))
    if not shipping_pages:
        raise RuntimeError("coverage.py did not generate the shipping.py HTML page")

    FIGURES.mkdir(exist_ok=True)
    browser = browser_executable()
    ffmpeg = ffmpeg_executable()
    outputs = [
        capture_variant(
            shipping_pages[0],
            browser,
            ffmpeg,
            900,
            420,
            900,
            340,
            "measure-test-coverage-html-branch-report.webp",
        ),
        capture_variant(
            shipping_pages[0],
            browser,
            ffmpeg,
            500,
            500,
            485,
            440,
            "measure-test-coverage-html-branch-report-mobile.webp",
        ),
    ]
    print("coverage HTML captures written: " + ", ".join(path.name for path in outputs))


if __name__ == "__main__":
    main()
