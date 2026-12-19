"""Behavioral tests for the parse-excel-files lab.

Run: python -m pytest tests/test_lab.py -q
The tests assert against the committed evidence in results/ and re-execute
the reader-facing examples — they are the drift detector for everything the
page claims.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
EXAMPLES = ROOT / "examples"


def transcript(name):
    path = RESULTS / name
    if not path.exists():
        pytest.skip(f"{name} not generated yet — run scripts/run_extract_all.py")
    return path.read_text(encoding="utf-8")


# ---------- fixture properties ----------

def test_fixture_exists():
    assert (RESULTS / "fixture.xlsx").exists()
    assert (RESULTS / "fixture-1904.xlsx").exists()


def test_formula_cache_injection():
    from openpyxl import load_workbook
    wb = load_workbook(RESULTS / "fixture.xlsx", data_only=True)
    assert wb["Probe"]["B11"].value == 84  # injected cache
    assert wb["Probe"]["B12"].value is None  # no cache ever written
    wb.close()


def test_epoch_1904_roundtrip():
    import datetime
    from openpyxl import load_workbook
    wb = load_workbook(RESULTS / "fixture-1904.xlsx")
    assert wb.epoch == datetime.datetime(1904, 1, 1)
    assert wb["Probe"]["B2"].value == datetime.datetime(2024, 3, 15)
    wb.close()


# ---------- extraction matrix facts (the page's central claims) ----------

def test_openpyxl_default_returns_formula_strings():
    text = transcript("extract-openpyxl-default.txt")
    assert "formula_cached|B11|str|'=B4*2'" in text


def test_openpyxl_dataonly_cache_split():
    text = transcript("extract-openpyxl-dataonly.txt")
    assert "formula_cached|B11|int|84" in text
    assert "formula_nocache|B12|NoneType|None" in text


def test_sheetjs_dates_are_raw_serials_by_default():
    text = transcript("extract-sheetjs-default.txt")
    assert "date|B6|n|45366" in text  # the serial, not a date object
    assert "date1904_epoch|B2|n|43904" in text  # same date, different serial


def test_sheetjs_drops_uncached_formula_cells():
    text = transcript("extract-sheetjs-default.txt")
    assert "formula_nocache|B12|no-cell-object" in text


def test_sheetjs_celldates_precision_artifact():
    text = transcript("extract-sheetjs-celldates.txt")
    # 14:30:00 comes back one millisecond early — the serial is a float
    assert "datetime|B7|d|2024-03-15T14:29:59.999Z" in text
    # but the 1904 epoch converts correctly when cellDates is on
    assert "date1904_epoch|B2|d|2024-03-15T00:00:00.000Z" in text


def test_pandas_collapses_emptiness_to_nan():
    text = transcript("extract-pandas-default.txt")
    assert "empty_cell|r13c1|NaN-float|NaN" in text
    assert "formula_nocache|r12c1|NaN-float|NaN" in text


def test_poi_empty_cache_becomes_zero():
    text = transcript("extract-poi-raw.txt")
    assert "formula_nocache|B12|FORMULA|formula cached-numeric 0.0" in text
    assert "formula_cached|B11|FORMULA|formula cached-numeric 84.0" in text


def test_matrix_file_covers_all_probes():
    path = RESULTS / "extraction-matrix.json"
    if not path.exists():
        pytest.skip("matrix not built yet")
    matrix = json.loads(path.read_text(encoding="utf-8"))["probes"]
    for probe in ("date", "formula_nocache", "merged_absorbed", "empty_string", "date1904_epoch"):
        assert probe in matrix, probe


# ---------- error transcripts ----------

def test_pandas4warning_captured():
    text = transcript("errors-python.txt")
    assert "Pandas4Warning" in text
    assert "openpyxl' to 'calamine'" in text


def test_xlrd_rejects_xlsx():
    text = transcript("errors-python.txt")
    assert "XLRDError: Excel xlsx file; not supported" in text


def test_esm_trap_captured():
    text = transcript("errors-esm-trap.txt")
    assert "Cannot access file" in text


def test_sheetjs_swallows_corrupt_file():
    text = transcript("errors-javascript.txt")
    assert "corrupt file: no error" in text


def test_dataformatter_locale_divergence():
    text = transcript("locale-probe.txt")
    # the lab machine runs es-ES: the no-arg formatter uses a decimal comma
    assert "new DataFormatter():        3,14" in text
    # explicit locales render the US-style dot — the page's fix
    assert "new DataFormatter(ROOT):    3.14" in text
    assert "getNumericCellValue():      3.14" in text


# ---------- examples execute and demonstrate the divergences ----------

def run_example(cmd, cwd):
    # examples write UTF-8 regardless of platform — decoding with the locale
    # default (cp1252 on Windows) would make this test depend on the system codepage
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert proc.returncode == 0, proc.stderr[-500:]
    return proc.stdout


@pytest.fixture()
def data_dir():
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(RESULTS / "fixture.xlsx", Path(tmp) / "data.xlsx")
        yield tmp


def test_quickstart_python_output(data_dir):
    out = run_example([sys.executable, str(EXAMPLES / "quickstart.py")], data_dir)
    assert "datetime.datetime(2024, 3, 15, 0, 0)" in out  # dates are datetimes
    assert "'=B4*2'" in out  # default mode gives the formula string


def test_quickstart_javascript_output(data_dir):
    out = run_example(["node", str(EXAMPLES / "quickstart.mjs")], data_dir)
    assert "45366" in out  # SheetJS hands you the raw serial


def test_quickstart_java_transcript():
    text = transcript("quickstart-java.txt")
    assert "2024-03-15" in text  # DataFormatter renders display text


# ---------- benchmark consistency ----------

def test_benchmark_checksums_agree():
    path = RESULTS / "benchmark-results.json"
    if not path.exists():
        pytest.skip("benchmark not run yet")
    data = json.loads(path.read_text(encoding="utf-8"))["results"]
    comparable = ["openpyxl-normal", "openpyxl-readonly", "sheetjs-full", "exceljs-stream", "poi-full", "poi-sax"]
    checksums = {op: data[op]["checksum"] for op in comparable if op in data}
    if len(checksums) < 2:
        pytest.skip("not enough ops measured")
    assert len(set(checksums.values())) == 1, checksums


def test_streaming_uses_less_memory_than_full():
    path = RESULTS / "benchmark-results.json"
    if not path.exists():
        pytest.skip("benchmark not run yet")
    data = json.loads(path.read_text(encoding="utf-8"))["results"]
    if "openpyxl-readonly" in data and "openpyxl-normal" in data:
        assert data["openpyxl-readonly"]["peakRssMBMax"] < data["openpyxl-normal"]["peakRssMBMax"]
    if "exceljs-stream" in data and "sheetjs-full" in data:
        assert data["exceljs-stream"]["peakRssMBMax"] < data["sheetjs-full"]["peakRssMBMax"]

def test_rss_series_evidence_covers_all_ops():
    path = RESULTS / "benchmark-rss-series.json"
    if not path.exists():
        pytest.skip("series not captured yet — run scripts/benchmark_series.py")
    data = json.loads(path.read_text(encoding="utf-8"))["results"]
    for op in ("openpyxl-normal", "openpyxl-readonly", "sheetjs-full", "exceljs-stream", "poi-full", "poi-sax"):
        assert op in data, op
        assert len(data[op]["series"]) > 50, op
    # the page's core visual claim: read_only peaks far below normal mode
    assert data["openpyxl-readonly"]["peakRssMB"] < data["openpyxl-normal"]["peakRssMB"] / 3

