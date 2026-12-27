from __future__ import annotations

import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

from make_charts import render_charts

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_NAMES = ["cache-matrix.json", "hishel-cases.jsonl", "httpx-cache-cases.jsonl"]
CHART_NAMES = [
    "httpx-cache-request-flow-en.svg",
    "httpx-cache-request-flow-en-mobile.svg",
    "httpx-cache-request-flow-es.svg",
    "httpx-cache-request-flow-es-mobile.svg",
]


def copy_outputs(destination: Path) -> None:
    for name in OUTPUT_NAMES:
        shutil.copy(ROOT / "outputs" / name, destination / name)


def read_case(path: Path, case: str) -> dict:
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["case"] == case:
            return row
    raise AssertionError(f"case not found: {case}")


def test_render_charts_writes_localized_responsive_svgs(tmp_path: Path) -> None:
    copy_outputs(tmp_path)

    written = render_charts(tmp_path)

    assert sorted(path.name for path in written) == sorted(CHART_NAMES)
    for path in written:
        root = ET.parse(path).getroot()
        assert root.tag.endswith("svg")
        assert root.attrib["width"].endswith("px") is False

    en = (tmp_path / "charts" / "httpx-cache-request-flow-en.svg").read_text(encoding="utf-8")
    es = (tmp_path / "charts" / "httpx-cache-request-flow-es.svg").read_text(encoding="utf-8")
    assert "8,192 bytes" in en
    assert "8.192 bytes" in es
    assert "If-None-Match" in en
    assert "origin 304" in en
    assert "POST /item" in en
    assert "httpx-cache" in en
    assert "measured 2026-12-27" in en
    assert "medido el 2026-12-27" in es


def test_rendered_bytes_change_with_source_dataset(tmp_path: Path) -> None:
    copy_outputs(tmp_path)
    cases_path = tmp_path / "hishel-cases.jsonl"
    rows = [json.loads(line) for line in cases_path.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        if row["case"] == "etag-revalidation":
            row["steps"][0]["body_bytes"] = 4096
            row["steps"][1]["body_bytes"] = 4096
            row["origin_events"][0]["origin_body_bytes"] = 4096
    cases_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    render_charts(tmp_path)

    en = (tmp_path / "charts" / "httpx-cache-request-flow-en.svg").read_text(encoding="utf-8")
    assert "4,096 bytes" in en
    assert "8,192 bytes" not in en


def test_unsafe_comparison_reflects_source_cache_flags(tmp_path: Path) -> None:
    copy_outputs(tmp_path)
    cases_path = tmp_path / "httpx-cache-cases.jsonl"
    rows = [json.loads(line) for line in cases_path.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        if row["case"] == "unsafe-invalidation":
            row["steps"][3]["from_cache"] = False
    cases_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    render_charts(tmp_path)

    en = (tmp_path / "charts" / "httpx-cache-request-flow-en.svg").read_text(encoding="utf-8")
    assert "old cached GET" not in en


def test_conditional_revalidation_bytes_change_with_source_dataset(tmp_path: Path) -> None:
    copy_outputs(tmp_path)
    cases_path = tmp_path / "hishel-cases.jsonl"
    rows = [json.loads(line) for line in cases_path.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        if row["case"] == "etag-revalidation":
            row["origin_events"][1]["origin_body_bytes"] = 17
    cases_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    render_charts(tmp_path)

    en = (tmp_path / "charts" / "httpx-cache-request-flow-en.svg").read_text(encoding="utf-8")
    assert "origin 304 · 17 B" in en
