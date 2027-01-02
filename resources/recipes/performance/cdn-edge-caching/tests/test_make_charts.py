from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHARTS = ROOT / "outputs" / "charts"


def test_localized_chart_set_exists_with_vector_dimensions():
    expected = {
        "cache-key-impact-en.svg": ('width="648pt"', 'height="374.4pt"'),
        "cache-key-impact-en-mobile.svg": ('width="360pt"', 'height="519.84pt"'),
        "cache-key-impact-es.svg": ('width="648pt"', 'height="374.4pt"'),
        "cache-key-impact-es-mobile.svg": ('width="360pt"', 'height="519.84pt"'),
    }
    for name, (width, height) in expected.items():
        svg = (CHARTS / name).read_text(encoding="utf-8")
        assert width in svg
        assert height in svg
        assert "<image" not in svg


def test_chart_uses_measured_values_not_a_generic_illustration():
    svg = (CHARTS / "cache-key-impact-en.svg").read_text(encoding="utf-8")
    assert "20,890 entries" in svg
    assert "10,293 entries" in svg
    assert "240 entries" in svg
    assert "58.2%" in svg
    assert "99.5%" in svg


def test_spanish_chart_is_localized_and_uses_es_number_format():
    svg = (CHARTS / "cache-key-impact-es.svg").read_text(encoding="utf-8")
    assert "La cache key decide el hit ratio" in svg
    assert "20.890 entradas" in svg
    assert re.search(r"58,2%", svg)
