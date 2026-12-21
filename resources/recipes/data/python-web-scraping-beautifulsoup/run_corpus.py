"""Run the frozen table corpus and compare extraction strategies for correctness."""

from __future__ import annotations

import argparse
import json
import platform
import re
import sys
import unicodedata
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Callable

import bs4
import html5lib
import lxml
import pandas as pd
from bs4 import BeautifulSoup

from table_scraper import extract_table, normalize_header, select_table

ROOT = Path(__file__).parent
FIXTURES_DIR = ROOT / "fixtures"
DEFAULT_OUTPUT = ROOT / "corpus-results.json"
MEASURED_AT = "2026-12-21"


@dataclass(frozen=True)
class MethodOutput:
    headers: list[str]
    rows: list[list[str]]
    error: str | None = None


def clean_value(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    text = str(value).replace("\xa0", " ")
    text = "".join(char for char in text if unicodedata.category(char) != "Cf")
    return re.sub(r"\s+", " ", text).strip()


def canonical_headers(headers: list[object]) -> list[str]:
    return [
        normalize_header(str(header), f"column_{index + 1}")
        for index, header in enumerate(headers)
    ]


def load_fixture(fixture: dict) -> bytes:
    return (FIXTURES_DIR / fixture["file"]).read_bytes()


def target_table(html: bytes, fixture: dict):
    soup = BeautifulSoup(html, "html.parser")
    return select_table(
        soup,
        fixture.get("tableSelector"),
        fixture.get("tableIndex"),
    )


def naive_loop(html: bytes, fixture: dict) -> MethodOutput:
    table = target_table(html, fixture)
    rows_html = table.find_all("tr")
    header_cells = rows_html[0].find_all(["th", "td"]) if rows_html else []
    headers = [cell.get_text(" ", strip=True) for cell in header_cells]
    rows = []
    for row in rows_html[1:]:
        rows.append([clean_value(cell.get_text(" ", strip=True)) for cell in row.find_all("td")])
    return MethodOutput(headers=headers, rows=rows)


def zip_headers(html: bytes, fixture: dict) -> MethodOutput:
    table = target_table(html, fixture)
    rows_html = table.find_all("tr")
    header_cells = rows_html[0].find_all(["th", "td"]) if rows_html else []
    headers = [cell.get_text(" ", strip=True) for cell in header_cells]
    rows = []
    for row in rows_html[1:]:
        values = [cell.get_text(" ", strip=True) for cell in row.find_all("td")]
        record = dict(zip(headers, values))
        rows.append([clean_value(record.get(header, "")) for header in dict.fromkeys(headers)])
    return MethodOutput(headers=list(dict.fromkeys(headers)), rows=rows)


def flatten_pandas_column(column: object) -> str:
    if not isinstance(column, tuple):
        return str(column)
    parts = []
    for part in column:
        text = clean_value(part)
        if text and not text.startswith("Unnamed") and text not in parts:
            parts.append(text)
    return " ".join(parts)


def pandas_read_html(html: bytes, fixture: dict) -> MethodOutput:
    frames = pd.read_html(BytesIO(html), flavor="lxml")
    index = fixture.get("tableIndex")
    if index is not None and index < len(frames):
        frame = frames[index]
    else:
        frame = max(frames, key=lambda item: item.shape[0] * item.shape[1])

    headers = [flatten_pandas_column(column) for column in frame.columns]
    rows = [
        [clean_value(value) for value in row]
        for row in frame.itertuples(index=False, name=None)
    ]
    return MethodOutput(headers=headers, rows=rows)


def robust_parser(parser: str) -> Callable[[bytes, dict], MethodOutput]:
    def run(html: bytes, fixture: dict) -> MethodOutput:
        result = extract_table(
            html,
            table_selector=fixture.get("tableSelector"),
            table_index=fixture.get("tableIndex"),
            parser=parser,
        )
        rows = [
            [record.get(header, "") for header in result.headers]
            for record in result.records
        ]
        return MethodOutput(headers=result.headers, rows=rows)

    return run


METHODS: dict[str, tuple[str, Callable[[bytes, dict], MethodOutput]]] = {
    "naive_loop": ("Loop over tr/td", naive_loop),
    "zip_headers": ("dict(zip(headers, cells))", zip_headers),
    "pandas_read_html": ("pandas.read_html", pandas_read_html),
    "robust_html_parser": ("table_scraper + html.parser", robust_parser("html.parser")),
    "robust_lxml": ("table_scraper + lxml", robust_parser("lxml")),
    "robust_html5lib": ("table_scraper + html5lib", robust_parser("html5lib")),
}


def run_method(method: Callable[[bytes, dict], MethodOutput], html: bytes, fixture: dict) -> MethodOutput:
    try:
        return method(html, fixture)
    except Exception as exc:  # corpus records parser failures as evidence
        return MethodOutput(headers=[], rows=[], error=f"{type(exc).__name__}: {exc}")


def sentinels_match(rows: list[list[str]], sentinels: list[dict]) -> bool:
    for sentinel in sentinels:
        row_index = sentinel["row"]
        column_index = sentinel["column"]
        if row_index >= len(rows) or column_index >= len(rows[row_index]):
            return False
        if clean_value(rows[row_index][column_index]) != clean_value(sentinel["value"]):
            return False
    return True


def evaluate(output: MethodOutput, expected: dict) -> dict:
    if output.error:
        return {
            "status": "fail",
            "score": 0,
            "checks": {"rows": False, "columns": False, "headers": False, "sentinels": False},
            "failure": "error",
            "error": output.error,
        }

    row_count = len(output.rows)
    column_count = max((len(row) for row in output.rows), default=len(output.headers))
    checks = {
        "rows": row_count == expected["rows"],
        "columns": column_count == expected["columns"],
        "headers": canonical_headers(output.headers) == expected["headers"],
        "sentinels": sentinels_match(output.rows, expected.get("sentinels", [])),
    }
    score = sum(checks.values())
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "status": "pass" if score == 4 else "partial" if score else "fail",
        "score": score,
        "checks": checks,
        "failure": ",".join(failed) if failed else "none",
        "actual": {"rows": row_count, "columns": column_count, "headers": canonical_headers(output.headers)},
    }


def summarize(results: list[dict]) -> dict:
    summary = {}
    for method in METHODS:
        statuses = [fixture["results"][method]["status"] for fixture in results]
        summary[method] = {
            "pass": statuses.count("pass"),
            "partial": statuses.count("partial"),
            "fail": statuses.count("fail"),
            "meanScore": round(
                sum(fixture["results"][method]["score"] for fixture in results) / len(results),
                2,
            ),
        }
    return summary


def run_corpus(output_path: Path) -> dict:
    manifest = json.loads((FIXTURES_DIR / "manifest.json").read_text(encoding="utf-8"))
    fixture_results = []

    for fixture in manifest["fixtures"]:
        html = load_fixture(fixture)
        results = {}
        for method_id, (_label, method) in METHODS.items():
            output = run_method(method, html, fixture)
            results[method_id] = evaluate(output, fixture["expected"])
        fixture_results.append(
            {
                "id": fixture["id"],
                "label": fixture["label"],
                "kind": fixture["kind"],
                "failureModes": fixture["failureModes"],
                "results": results,
            }
        )
        robust = results["robust_html5lib"]
        print(f"{robust['status'].upper():7} {fixture['id']}")

    report = {
        "methodology": {
            **manifest["methodology"],
            "measuredAt": MEASURED_AT,
            "python": platform.python_version(),
            "beautifulsoup4": bs4.__version__,
            "lxml": lxml.__version__,
            "html5lib": html5lib.__version__,
            "pandas": pd.__version__,
            "methods": {key: label for key, (label, _method) in METHODS.items()},
        },
        "summary": summarize(fixture_results),
        "fixtures": fixture_results,
    }
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--no-fail", action="store_true", help="always exit zero")
    args = parser.parse_args()

    report = run_corpus(args.output)
    print(f"wrote {args.output}")
    for method, summary in report["summary"].items():
        print(
            f"{method}: {summary['pass']} pass, "
            f"{summary['partial']} partial, {summary['fail']} fail "
            f"(mean score {summary['meanScore']}/4)"
        )

    robust_failed = [
        fixture["id"]
        for fixture in report["fixtures"]
        if fixture["results"]["robust_html5lib"]["status"] != "pass"
    ]
    if robust_failed and not args.no_fail:
        print("robust_html5lib failed: " + ", ".join(robust_failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
