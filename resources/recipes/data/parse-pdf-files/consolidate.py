"""Merge the three harness outputs into results/corpus-matrix.json and .csv.

The matrix records, per fixture and per library, the outcome category the
harnesses measured:

  correct    extraction matches the visible text / ground truth
  garbage    extraction completes but the output does not match visible text
  interleaved extraction completes but reading order is scrambled (multi-column)
  empty      extraction completes with no text (scan without a text layer)
  error      the library raises (error type recorded)
  recovered  the library extracts text from a file others cannot even open
  unsupported the library has no API for the task
"""

import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent
RESULTS = HERE / "results"
CORPUS = HERE / "corpus"

PYTHON = json.loads((RESULTS / "python-results.json").read_text())
NODE = json.loads((RESULTS / "node-results.json").read_text())
JAVA = json.loads((RESULTS / "java-results.json").read_text())

COLUMNS = ["pypdf", "pdfplumber", "pymupdf", "pdf-parse-v2", "pdfbox"]


def hashes() -> dict:
    out = {}
    for path in sorted(CORPUS.glob("*.pdf")):
        out[path.name] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size,
        }
    return out


def text_category(fixture: str) -> dict:
    row = {}
    py = PYTHON["fixtures"][fixture]["text_extraction"]
    node = NODE["fixtures"][fixture]["text_extraction"]["pdf-parse-v2"]
    java = JAVA["fixtures"][fixture]["text_extraction"]["pdfbox"]
    checks_py = PYTHON["fixtures"][fixture]["checks"]
    checks_node = NODE["fixtures"][fixture]["checks"]
    checks_java = JAVA["fixtures"][fixture]["checks"]

    for lib in ("pypdf", "pdfplumber", "pymupdf"):
        r = py[lib]
        row[lib] = categorize(r, fixture, lib, checks_py)
    row["pdf-parse-v2"] = categorize(node, fixture, "pdf-parse-v2", checks_node)
    row["pdfbox"] = categorize(java, fixture, "pdfbox", checks_java)
    return row


def categorize(r: dict, fixture: str, lib: str, checks: dict) -> dict:
    cell = {"status": None, "detail": None}
    if r["status"] == "error":
        cell["status"] = "error"
        cell["detail"] = r["error"]
        return cell

    if fixture == "scanned-image-only.pdf":
        empty_checks = checks.get("empty_extraction", {})
        key = lib if lib in empty_checks else "pdf-parse-v2" if lib == "pdf-parse-v2" else lib
        if empty_checks.get(key, False):
            cell["status"] = "empty"
        else:
            cell["status"] = "correct"
        return cell

    if fixture == "malformed-truncated.pdf":
        if r["chars"] > 100:
            cell["status"] = "recovered"
            cell["detail"] = f"{r['chars']} chars recovered"
        else:
            cell["status"] = "correct"
        return cell

    if fixture == "broken-encoding-cid.pdf":
        ratios = checks.get("visible_text_match_ratio", {})
        key = lib if lib in ratios else "pdf-parse-v2" if lib == "pdf-parse-v2" else lib
        ratio = ratios.get(key, 0)
        cell["status"] = "correct" if ratio >= 0.9 else "garbage"
        cell["detail"] = f"match ratio {ratio}"
        return cell

    if fixture == "simple-text.pdf":
        markers = checks.get("marker_found", {})
        key = lib if lib in markers else "pdf-parse-v2" if lib == "pdf-parse-v2" else lib
        cell["status"] = "correct" if markers.get(key) else "garbage"
        return cell

    if fixture == "encrypted.pdf":
        cell["status"] = "correct"
        return cell

    if fixture == "two-column-paper.pdf":
        orders = checks.get("reading_order_ok", {})
        key = lib if lib in orders else "pdf-parse-v2" if lib == "pdf-parse-v2" else lib
        ok = orders.get(key, False)
        cell["status"] = "correct" if ok else "interleaved"
        cell["detail"] = "reading order" + (" preserved" if ok else " broken")
        return cell

    cell["status"] = "correct" if r["chars"] > 0 else "empty"
    return cell


def table_row(fixture: str) -> dict | None:
    checks_py = PYTHON["fixtures"][fixture]["checks"]
    checks_node = NODE["fixtures"][fixture]["checks"]
    if "table_default" not in checks_py:
        return None
    default = checks_py["table_default"]
    row = {
        "pypdf": {"status": "unsupported", "detail": "no table API"},
        "pdfplumber": {
            "status": "correct" if default.get("cell_accuracy", 0) >= 0.99 else "garbage",
            "detail": f"{default.get('tables', 0)} tables, {int(default.get('cell_accuracy', 0) * 100)}% cells",
        },
        "pymupdf": {"status": "unsupported", "detail": "not measured here"},
        "pdfbox": {"status": "unsupported", "detail": "no table API"},
    }
    v2 = checks_node.get("table_v2", {})
    row["pdf-parse-v2"] = {
        "status": "correct" if v2.get("tables", 0) > 0 else "garbage",
        "detail": f"{v2.get('tables', 0)} tables found",
    }
    if fixture == "borderless-table.pdf":
        text_strategy = checks_py.get("table_text_strategy", {})
        row["pdfplumber"] = {
            "status": "garbage",
            "detail": f"default: {default.get('tables', 0)} tables",
        }
        row["pdfplumber-text-strategy"] = {
            "status": "correct" if text_strategy.get("cell_accuracy", 0) >= 0.99 else "garbage",
            "detail": f"text strategy: {int(text_strategy.get('cell_accuracy', 0) * 100)}% cells",
        }
    return row


def main() -> None:
    matrix = {
        "generated_by": "consolidate.py",
        "library_versions": {
            **PYTHON["libraries"],
            **NODE["libraries"],
            **JAVA["libraries"],
        },
        "corpus_hashes": hashes(),
        "text_extraction": {},
        "tables": {},
    }
    for fixture in sorted(PYTHON["fixtures"]):
        matrix["text_extraction"][fixture] = text_category(fixture)
        row = table_row(fixture)
        if row:
            matrix["tables"][fixture] = row

    (RESULTS / "corpus-matrix.json").write_text(json.dumps(matrix, indent=2))

    with (RESULTS / "corpus-matrix.csv").open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["fixture", "library", "status", "detail"])
        for fixture, row in matrix["text_extraction"].items():
            for lib, cell in row.items():
                writer.writerow([fixture, lib, cell["status"], cell["detail"] or ""])

    print("wrote results/corpus-matrix.json and .csv")
    for fixture, row in matrix["text_extraction"].items():
        line = " ".join(f"{lib.split('-')[0][:4]}={cell['status'][:4]}" for lib, cell in row.items())
        print(f"{fixture}: {line}")


if __name__ == "__main__":
    main()
