import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

from lab.render_figures import compact_ms, main, render_snapshot_budget_chart

ROOT = Path(__file__).resolve().parents[1]


def test_snapshot_budget_chart_contains_all_measured_cells() -> None:
    svg = render_snapshot_budget_chart(ROOT / "data", "en", mobile=False)

    assert "Snapshot cadence decides which replay budgets are reachable" in svg
    assert "≤10 ms" in svg
    assert "&gt;100 ms" in svg
    assert svg.count('data-budget-cell="true"') == 64
    ET.fromstring(svg)


def test_snapshot_budget_chart_is_localized() -> None:
    svg = render_snapshot_budget_chart(ROOT / "data", "es", mobile=True)

    assert "La cadencia de snapshots decide qué presupuestos de replay son alcanzables" in svg
    assert "medido el" in svg
    assert ",5" in svg or ",0" in svg
    ET.fromstring(svg)


def test_renderer_main_writes_all_figure_families(tmp_path: Path) -> None:
    shutil.copytree(ROOT / "data", tmp_path / "data")

    main(tmp_path)

    figures = tmp_path / "figures"
    for stem in [
        "event-sourcing-replay-cost",
        "event-sourcing-projection-catchup",
        "event-sourcing-snapshot-budget",
    ]:
        for suffix in ["", ".es"]:
            for mobile in ["", "-mobile"]:
                name = f"{stem}{mobile}{suffix}.svg"
                assert (figures / name).is_file(), name
                ET.parse(figures / name)


def test_compact_ms_preserves_significant_trailing_zeros() -> None:
    assert compact_ms(120.336, "en") == "120"
    assert compact_ms(499.173, "es") == "499"
