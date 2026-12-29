import importlib.util
import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_stratum_detection_json_matches_key_matrix_cells():
    data = json.loads((ROOT / "outputs" / "stratum-detection.json").read_text(encoding="utf-8"))
    rows = {row["mutation"]: row["cells"] for row in data["rows"]}

    assert rows["rounding-half-even"]["rounding"] == {"changed": 6, "total": 12, "pct": 50.0}
    assert rows["status-threshold-lowered"]["status-threshold"] == {"changed": 8, "total": 14, "pct": 57.14}
    assert rows["vip-discount-cap-removed"]["vip-discount-cap"] == {"changed": 9, "total": 9, "pct": 100.0}
    assert rows["unknown-customer-copy"]["edge"] == {"changed": 1, "total": 6, "pct": 16.67}


def test_stratum_heatmap_svgs_are_localized_and_parseable():
    expected = {
        "golden-master-stratum-heatmap.svg": (780, 584, "Where boundary inputs earn their keep"),
        "golden-master-stratum-heatmap.es.svg": (780, 584, "Dónde rentan los inputs de frontera"),
        "golden-master-stratum-heatmap-mobile.svg": (390, 680, "Where boundary inputs earn their keep"),
        "golden-master-stratum-heatmap-mobile.es.svg": (390, 680, "Dónde rentan los inputs de frontera"),
    }
    for name, (width, height, title) in expected.items():
        path = ROOT / "outputs" / name
        tree = ET.parse(path)
        root = tree.getroot()
        assert root.attrib["width"] == str(width)
        assert root.attrib["height"] == str(height)
        assert title in path.read_text(encoding="utf-8")
        assert "6/12" in path.read_text(encoding="utf-8")
        assert "9/9" in path.read_text(encoding="utf-8")


def test_capture_verify_video_source_and_outputs_exist():
    tape = (ROOT / "scripts" / "capture-verify-demo.tape").read_text(encoding="utf-8")
    assert "python golden_master.py capture inputs.txt baseline.tsv -- python original.py" in tape
    assert "python golden_master.py verify inputs.txt baseline.tsv -- python mutant.py" in tape
    assert "expected 391e" not in tape

    video = ROOT / "outputs" / "golden-master-capture-verify.mp4"
    poster = ROOT / "outputs" / "golden-master-capture-verify-poster.webp"
    screenshot = ROOT / "outputs" / "golden-master-capture-verify.png"
    assert video.stat().st_size > 20_000
    assert poster.stat().st_size > 5_000
    assert screenshot.stat().st_size > 5_000


def test_capture_verify_visual_scenario_still_discriminates():
    spec = importlib.util.spec_from_file_location(
        "render_capture_verify_demo",
        ROOT / "scripts" / "render_capture_verify_demo.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        module.prepare_workdir()
        module.validate_scenario()
    finally:
        shutil.rmtree(ROOT / ".visual-work", ignore_errors=True)
