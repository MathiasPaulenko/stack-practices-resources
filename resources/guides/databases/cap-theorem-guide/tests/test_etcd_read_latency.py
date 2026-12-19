"""Regression tests for the etcd read-latency probe artifacts and renderer."""

import csv
import json
from pathlib import Path
import importlib.util
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "labs" / "etcd" / "probe_etcd_read_latency.py"
RENDERER = ROOT / "scripts" / "render_etcd_read_latency.py"
SUMMARY = ROOT / "results" / "etcd-read-latency-20261219.json"
CSV = ROOT / "results" / "etcd-read-latency-20261219.csv"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_summary_json_is_consistent_with_raw_latency_csv() -> None:
    """Recompute raw-derived evidence exactly; metadata is run provenance, not sample data."""
    probe = load_module(PROBE, "probe_etcd_read_latency")
    rows = []
    with CSV.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            row["latency_ms"] = float(row["latency_ms"])
            row["value_matches"] = row["value_matches"] == "True"
            rows.append(row)

    payload = json.loads(SUMMARY.read_text(encoding="utf-8"))
    derived_stats = probe.summarize(rows)
    derived_groups = {(row["member"], row["role"], row["mode"], row["count"]) for row in derived_stats}
    summarized_groups = {(row["member"], row["role"], row["mode"], row["count"]) for row in payload["stats"]}
    assert derived_groups == summarized_groups
    assert len(rows) == sum(int(row["count"]) for row in derived_stats)
    assert derived_stats == payload["stats"]

    derived_insights = probe.latency_insights(derived_stats)
    for key in ["by_member", "follower_median_delta_ms", "follower_median_ratio"]:
        assert payload["insights"][key] == derived_insights[key]


def test_percentile_interpolates_without_reordering_the_source() -> None:
    probe = load_module(PROBE, "probe_etcd_read_latency")
    values = [4.0, 1.0, 3.0, 2.0]
    assert probe.percentile(values, 0) == 1.0
    assert probe.percentile(values, 50) == 2.5
    assert probe.percentile(values, 100) == 4.0
    assert values == [4.0, 1.0, 3.0, 2.0]


def test_summary_groups_by_member_and_mode_and_detects_overhead() -> None:
    probe = load_module(PROBE, "probe_etcd_read_latency")
    rows = []
    for member in ["cap-etcd1", "cap-etcd2"]:
        role = "leader" if member == "cap-etcd2" else "follower"
        for mode, latency in [("linearizable", 1.0), ("serializable", 0.4)]:
            rows.append(
                {
                    "measured_at": "2026-12-19T00:00:00.000Z",
                    "target_member": member,
                    "target_role": role,
                    "mode": mode,
                    "iteration": 0,
                    "order": "linearizable-first",
                    "latency_ms": latency,
                    "http_status": 200,
                    "revision": 2,
                    "value_matches": True,
                }
            )
    stats = probe.summarize(rows)
    assert len(stats) == 4
    linear = next(row for row in stats if row["member"] == "cap-etcd1" and row["mode"] == "linearizable")
    assert linear["p50_ms"] == 1.0
    insights = probe.latency_insights(stats)
    follower = next(row for row in insights["by_member"] if row["member"] == "cap-etcd1")
    assert follower["median_delta_ms"] == 0.6
    assert follower["median_ratio"] == 2.5


def test_latency_evidence_files_exist_and_cover_all_members_and_modes() -> None:
    assert SUMMARY.exists()
    assert CSV.exists()
    text = CSV.read_text(encoding="utf-8")
    for member in ["cap-etcd1", "cap-etcd2", "cap-etcd3"]:
        for mode in ["linearizable", "serializable"]:
            assert f"{member}," in text
            assert f",{mode}," in text


def test_renderer_produces_bilingual_desktop_and_mobile_svgs(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, str(RENDERER), "--input", str(SUMMARY), "--output-dir", str(tmp_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    expected = {
        "cap-etcd-read-latency.svg",
        "cap-etcd-read-latency.es.svg",
        "cap-etcd-read-latency-mobile.svg",
        "cap-etcd-read-latency-mobile.es.svg",
    }
    assert {path.name for path in tmp_path.glob("*.svg")} == expected

    chart = (tmp_path / "cap-etcd-read-latency.svg").read_text(encoding="utf-8")
    assert "The healthy-network cost of a linearizable etcd read" in chart
    assert "Measured 2026-12-19" in chart
    assert "Median follower overhead" in chart
    assert "cap-etcd1" in chart
    assert "linearizable" in chart
    assert "serializable" in chart
    assert "+0.61 ms (2.4×)" in chart
    assert "1.04" in chart
    assert "0.43" in chart
    assert "Local Docker evidence, not a production benchmark" in chart


def test_renderer_date_comes_from_measured_data_not_render_time(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, str(RENDERER), "--input", str(SUMMARY), "--output-dir", str(tmp_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    chart = (tmp_path / "cap-etcd-read-latency.svg").read_text(encoding="utf-8")
    assert "Rendered" not in chart
    assert "Measured 2026-12-19" in chart


def test_mobile_spanish_chart_uses_compact_width_and_spanish_annotations(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, str(RENDERER), "--input", str(SUMMARY), "--output-dir", str(tmp_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    chart = (tmp_path / "cap-etcd-read-latency-mobile.es.svg").read_text(encoding="utf-8")
    assert 'width="390"' in chart
    assert "Sobrecoste mediano en followers" in chart
    assert "milisegundos por lectura" in chart
    assert " líder" in chart or " follower" in chart
