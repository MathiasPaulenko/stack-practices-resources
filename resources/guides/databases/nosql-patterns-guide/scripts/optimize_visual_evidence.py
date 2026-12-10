#!/usr/bin/env python3
"""Crop and compress the captured UI evidence for publication."""

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def save_webp(source, target, crop=None, quality=86):
    image = Image.open(source).convert("RGB")
    if crop:
        image = image.crop(crop)
    image.save(target, "WEBP", quality=quality, method=6)
    print(f"wrote {target} ({target.stat().st_size // 1024} KB, {image.width}x{image.height})")


def main():
    save_webp(
        RESULTS / "redis-insight-memory-browser.png",
        RESULTS / "redis-insight-memory-browser.webp",
        crop=(0, 0, 745, 300),
    )
    save_webp(
        RESULTS / "neo4j-fraud-browser.png",
        RESULTS / "neo4j-fraud-browser.webp",
    )


if __name__ == "__main__":
    main()
