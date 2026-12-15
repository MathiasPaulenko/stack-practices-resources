"""Behavioral tests for the python-excel-read-write companion lab.

These tests intentionally exercise the command-line artifacts readers run. They do not
test private helpers; if a script or output file changes, the page must change too.
"""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import re

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def run_script(name: str, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


def test_quickstart_produces_verified_report_and_exact_output(tmp_path: Path) -> None:
    result = run_script("quickstart.py", tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == (
        "wrote quickstart-report.xlsx\n"
        "read back 3 rows, 3 columns\n"
        "top scorer: Bob (92)\n"
    )

    workbook = tmp_path / "quickstart-report.xlsx"
    assert workbook.exists()
    wb = openpyxl.load_workbook(workbook)
    ws = wb["Summary"]
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:C4"
    assert ws["A1"].font.bold is True
    assert ws.max_row == 4
    wb.close()


def test_formula_cache_lab_distinguishes_missing_and_injected_cache(tmp_path: Path) -> None:
    result = run_script("formula_cache.py", tmp_path)

    assert result.returncode == 0, result.stderr
    data = json.loads((tmp_path / "formula-cache.json").read_text(encoding="utf-8"))
    assert data["no_cache"]["openpyxl_data_only"]["A4"] is None
    assert data["with_cache"]["openpyxl_data_only"]["A4"] == 60
    assert data["with_cache"]["openpyxl_data_only"]["A5"] == 20
    assert data["no_cache"]["pandas_shape"] == [3, 1]
    assert data["with_cache"]["pandas_shape"] == [5, 1]
    assert data["no_cache"]["sheet_xml"]["A4_has_formula"] is True
    assert data["no_cache"]["sheet_xml"]["A4_has_cached_value"] is False
    assert data["with_cache"]["sheet_xml"]["A4_cached_value"] == "60"


def test_append_fidelity_measures_simple_objects_and_marks_unknowns(tmp_path: Path) -> None:
    result = run_script("append_fidelity.py", tmp_path)

    assert result.returncode == 0, result.stderr
    data = json.loads((tmp_path / "append-fidelity.json").read_text(encoding="utf-8"))
    for mode in ("openpyxl", "pandas"):
        measured = data["modes"][mode]
        assert measured["appended_sheet"] is True
        assert measured["header_fill"] is True
        assert measured["column_width"] is True
        assert measured["freeze_panes"] is True
        assert measured["autofilter"] is True
        assert measured["formula_string"] is True
        assert measured["data_validation"] is True
        assert measured["conditional_formatting"] is True
        assert measured["simple_chart"] is True
        assert measured["simple_image"] is True
    assert data["not_measured"] == ["macros", "pivot_tables", "shapes_and_form_controls"]


def test_type_roundtrip_records_openpyxl_none_vs_pandas_nan(tmp_path: Path) -> None:
    result = run_script("roundtrip_types.py", tmp_path)

    assert result.returncode == 0, result.stderr
    data = json.loads((tmp_path / "type-roundtrip.json").read_text(encoding="utf-8"))
    assert data["leading zeros"]["openpyxl"] == {"value": "00123", "type": "str"}
    assert data["empty"]["openpyxl"]["value"] is None
    assert data["empty"]["pandas_openpyxl"]["type"] == "float"
    assert data["empty"]["pandas_openpyxl"]["is_nan"] is True
    assert data["date"]["pandas_calamine"]["type"] == "datetime"


def test_error_lab_reproduces_real_exception_types(tmp_path: Path) -> None:
    result = run_script("errors_lab.py", tmp_path)

    assert result.returncode == 0, result.stderr
    data = json.loads((tmp_path / "errors.json").read_text(encoding="utf-8"))
    assert data["xls_with_openpyxl"]["type"] == "InvalidFileException"
    assert "old .xls file format" in data["xls_with_openpyxl"]["message"]
    assert data["missing_sheet"]["type"] == "ValueError"
    assert data["missing_sheet"]["message"] == "Worksheet named 'Missing' not found"
    assert data["append_collision"]["type"] == "ValueError"
    assert "if_sheet_exists is set to 'error'" in data["append_collision"]["message"]


def test_security_lab_shows_equal_sign_becomes_formula_unless_explicitly_string(tmp_path: Path) -> None:
    result = run_script("security_lab.py", tmp_path)

    assert result.returncode == 0, result.stderr
    data = json.loads((tmp_path / "security-lab.json").read_text(encoding="utf-8"))
    assert data["openpyxl_naive"]["stored_as"] == "formula"
    assert data["openpyxl_forced_string"]["stored_as"] == "string"
    assert data["xlsxwriter_default_write"]["stored_as"] == "formula"
    assert data["xlsxwriter_safe_option"]["stored_as"] == "string"
    assert data["xlsxwriter_write_string"]["stored_as"] == "string"
    assert data["zip_guard"]["entries_checked"] > 0
    assert data["zip_guard"]["rejected"] is False


@pytest.mark.parametrize("rows", [200])
def test_benchmark_one_smoke_writes_metrics(tmp_path: Path, rows: int) -> None:
    fixture = tmp_path / "bench-input.xlsx"
    make_fixture = run_script("make_fixture.py", tmp_path, "--bench-rows", str(rows))
    assert make_fixture.returncode == 0, make_fixture.stderr
    assert fixture.exists()

    result = run_script(
        "benchmark_one.py",
        tmp_path,
        "openpyxl-readonly-read",
        str(rows),
        str(fixture),
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["operation"] == "openpyxl-readonly-read"
    assert payload["rows"] == rows
    assert payload["row_count"] == rows


def test_read_sheets_uses_fixture_and_prints_real_selections(tmp_path: Path) -> None:
    fixture = run_script("make_fixture.py", tmp_path, "--bench-rows", "200")
    assert fixture.returncode == 0, fixture.stderr

    result = run_script("read_sheets.py", tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        "sheet names: Orders, Returns\n"
        "Orders rows: 4\n"
        "first order_id: 00123 (str)\n"
        "selected columns: order_id, quantity\n"
        "all sheets: Orders=4, Returns=1\n"
    )


def test_write_report_creates_formatted_multisheet_workbook(tmp_path: Path) -> None:
    fixture = run_script("make_fixture.py", tmp_path, "--bench-rows", "200")
    assert fixture.returncode == 0, fixture.stderr

    result = run_script("write_report.py", tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        "wrote sales-report.xlsx\n"
        "sheets: Summary, Details\n"
        "summary rows: 4\n"
    )
    wb = openpyxl.load_workbook(tmp_path / "sales-report.xlsx")
    assert wb.sheetnames == ["Summary", "Details"]
    ws = wb["Summary"]
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:H5"
    assert ws["A1"].font.bold is True
    assert ws["E2"].number_format == "0.00"
    wb.close()


def test_make_charts_generates_bilingual_desktop_and_mobile_svgs(tmp_path: Path) -> None:
    payload = {
        "measured_at": "2026-12-15T00:00:00+00:00",
        "summary": [
            {
                "operation": "pandas-openpyxl-read",
                "rows": 10000,
                "median_seconds": 0.2,
                "median_peak_rss_bytes": 80_000_000,
                "output_bytes": None,
            },
            {
                "operation": "pandas-openpyxl-read",
                "rows": 100000,
                "median_seconds": 2.0,
                "median_peak_rss_bytes": 500_000_000,
                "output_bytes": None,
            },
        ],
    }
    source = tmp_path / "benchmark-results.json"
    source.write_text(json.dumps(payload), encoding="utf-8")
    output_dir = tmp_path / "charts"

    result = run_script(
        "make_charts.py",
        tmp_path,
        "--input",
        str(source),
        "--output-dir",
        str(output_dir),
    )

    assert result.returncode == 0, result.stderr
    for name in [
        "excel-engine-benchmark.svg",
        "excel-engine-benchmark-mobile.svg",
        "excel-engine-benchmark.es.svg",
        "excel-engine-benchmark-mobile.es.svg",
    ]:
        chart = output_dir / name
        assert chart.exists()
        assert "<svg" in chart.read_text(encoding="utf-8")


def test_mobile_chart_legend_labels_have_readable_spacing(tmp_path: Path) -> None:
    output_dir = tmp_path / "charts"
    result = run_script(
        "make_charts.py",
        tmp_path,
        "--input",
        str(ROOT / "results" / "benchmark-results.json"),
        "--output-dir",
        str(output_dir),
    )

    assert result.returncode == 0, result.stderr
    chart = (output_dir / "excel-engine-benchmark-mobile.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 360 1060"' in chart
    legend_rows = []
    for match in re.finditer(
        r'<text x="([0-9.]+)" y="([0-9.]+)" font-size="([0-9.]+)"[^>]*>([^<]+)</text>',
        chart,
    ):
        x, y, size, label = match.groups()
        if float(size) == 12 and "·" in label:
            legend_rows.append((float(y), float(x), float(size), label))
    legend_rows.sort()

    assert len(legend_rows) == 18
    gaps = [
        second[0] - first[0]
        for first, second in zip(legend_rows, legend_rows[1:])
    ]
    assert min(gaps) >= 17
    assert all(x + len(label) * size * 0.55 <= 350 for _, x, size, label in legend_rows)


def test_append_sheet_snippet_adds_sheet_without_replacing_workbook(tmp_path: Path) -> None:
    result = run_script("append_sheet.py", tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stdout == "wrote append-demo.xlsx with sheets: Summary, Notes\n"
    wb = openpyxl.load_workbook(tmp_path / "append-demo.xlsx")
    assert wb.sheetnames == ["Summary", "Notes"]
    assert wb["Summary"]["A1"].value == "name"
    assert wb["Notes"]["A1"].value == "note"
    wb.close()


def test_stream_large_snippet_counts_rows_and_closes_workbook(tmp_path: Path) -> None:
    fixture = run_script("make_fixture.py", tmp_path, "--bench-rows", "200")
    assert fixture.returncode == 0, fixture.stderr

    result = run_script("stream_large.py", tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stdout == "streamed 200 data rows from bench-input.xlsx\n"


def test_make_series_chart_generates_bilingual_desktop_and_mobile_svgs(tmp_path: Path) -> None:
    output_dir = tmp_path / "charts"
    result = run_script(
        "make_series_chart.py",
        tmp_path,
        "--input",
        str(ROOT / "results" / "benchmark-series.json"),
        "--output-dir",
        str(output_dir),
    )

    assert result.returncode == 0, result.stderr
    for name in [
        "excel-write-memory-timeline.svg",
        "excel-write-memory-timeline-mobile.svg",
        "excel-write-memory-timeline.es.svg",
        "excel-write-memory-timeline-mobile.es.svg",
    ]:
        chart = output_dir / name
        assert chart.exists()
        content = chart.read_text(encoding="utf-8")
        assert "<svg" in content
        assert content.count("<polyline") == 4

    desktop = (output_dir / "excel-write-memory-timeline.svg").read_text(encoding="utf-8")
    mobile = (output_dir / "excel-write-memory-timeline-mobile.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 900 540"' in desktop
    assert 'viewBox="0 0 360 580"' in mobile


def test_series_chart_legend_does_not_collide_with_source(tmp_path: Path) -> None:
    output_dir = tmp_path / "charts"
    result = run_script(
        "make_series_chart.py",
        tmp_path,
        "--input",
        str(ROOT / "results" / "benchmark-series.json"),
        "--output-dir",
        str(output_dir),
    )

    assert result.returncode == 0, result.stderr
    for name, width in [
        ("excel-write-memory-timeline.svg", 900),
        ("excel-write-memory-timeline-mobile.svg", 360),
        ("excel-write-memory-timeline.es.svg", 900),
        ("excel-write-memory-timeline-mobile.es.svg", 360),
    ]:
        chart = (output_dir / name).read_text(encoding="utf-8")
        rows = []
        for match in re.finditer(
            r'<text x="([0-9.]+)" y="([0-9.]+)" font-size="([0-9.]+)"[^>]*>([^<]+)</text>',
            chart,
        ):
            x, y, size, label = match.groups()
            rows.append((float(y), float(x), float(size), label))
        legend_rows = sorted(row for row in rows if "·" in row[3] and "MB" in row[3])
        assert len(legend_rows) == 4, f"{name}: expected 4 legend rows"
        gaps = [second[0] - first[0] for first, second in zip(legend_rows, legend_rows[1:])]
        assert min(gaps) >= 17, f"{name}: legend rows too close"
        source_rows = [row for row in rows if row[3].startswith(("Source:", "Fuente:"))]
        assert source_rows, f"{name}: missing source line"
        assert max(row[0] for row in legend_rows) < min(row[0] for row in source_rows), (
            f"{name}: legend collides with source line"
        )
        for _, x, size, label in legend_rows:
            assert x + len(label) * size * 0.55 <= width - 8, f"{name}: legend label overflows"
