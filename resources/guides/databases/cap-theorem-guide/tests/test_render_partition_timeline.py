"""Regression tests for partition timeline rendering."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "render_partition_timeline.py"


def test_renderer_produces_bilingual_desktop_and_mobile_svgs(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, str(SCRIPT), "--output-dir", str(tmp_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    expected = {
        "cap-partition-timeline.svg",
        "cap-partition-timeline.es.svg",
        "cap-partition-timeline-mobile.svg",
        "cap-partition-timeline-mobile.es.svg",
    }
    assert {path.name for path in tmp_path.glob("*.svg")} == expected

    chart = (tmp_path / "cap-partition-timeline.svg").read_text(encoding="utf-8")
    assert "CAP partition behavior measured locally" in chart
    assert "Measured 2026-12-19" in chart
    assert "etcd" in chart
    assert "Cassandra" in chart
    assert "7. majority ONE write accepted" in chart
    assert "majority reads majority-write" in chart
    assert "minority reads minority-write" in chart


def test_renderer_date_comes_from_event_data_not_render_time(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, str(SCRIPT), "--output-dir", str(tmp_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    chart = (tmp_path / "cap-partition-timeline.svg").read_text(encoding="utf-8")
    assert "Rendered" not in chart
    assert "Measured 2026-12-19" in chart


def test_cassandra_clustered_events_use_separate_lanes(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, str(SCRIPT), "--output-dir", str(tmp_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    chart = (tmp_path / "cap-partition-timeline.svg").read_text(encoding="utf-8")

    positions = []
    for number in range(8, 13):
        marker = (
            rf'<circle cx="(?P<x>[0-9.]+)" cy="(?P<y>[0-9.]+)" r="[0-9.]+" fill="#[0-9a-f]+"/>\n'
            rf'<text [^>]+>{number}</text>'
        )
        match = __import__("re").search(marker, chart)
        assert match, f"event {number} marker not found"
        positions.append((float(match.group("x")), float(match.group("y"))))

    close_pairs = [(x1, y1, x2, y2) for x1, y1 in positions for x2, y2 in positions if abs(x1 - x2) < 18 and (x1, y1) != (x2, y2)]
    assert close_pairs, "expected clustered Cassandra events in the measured data"
    assert all(abs(y1 - y2) >= 18 for x1, y1, x2, y2 in close_pairs)


def test_mobile_svg_wraps_panel_title_and_keeps_legend_inside_viewbox(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, str(SCRIPT), "--output-dir", str(tmp_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    chart = (tmp_path / "cap-partition-timeline-mobile.svg").read_text(encoding="utf-8")

    assert "Cassandra 5.0.3: both sides accept ONE writes, repair resolves by timestamp</text>" not in chart
    repair_label = __import__("re").search(r'<text x="(?P<x>[0-9.]+)"[^>]+>repair</text>', chart)
    assert repair_label, "repair legend label not found"
    assert float(repair_label.group("x")) < 390


def test_mobile_spanish_title_wraps_inside_viewbox(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, str(SCRIPT), "--output-dir", str(tmp_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    chart = (tmp_path / "cap-partition-timeline-mobile.es.svg").read_text(encoding="utf-8")

    assert "Comportamiento CAP medido localmente bajo partición</text>" not in chart
    assert "localmente bajo partición" in chart
