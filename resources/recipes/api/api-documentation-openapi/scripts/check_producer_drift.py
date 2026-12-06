"""Check small producer-output invariants that should fail CI when they drift."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
EXPECTED = {
    "fastapi-openapi.json": {
        "producer": "FastAPI 0.165.2",
        "openapi": "3.1.0",
        "paths": ["/books"],
        "operations": {"post /books": "createBook", "get /books": "listBooks"},
    },
    "springdoc-openapi.json": {
        "producer": "SpringDoc 3.2.1",
        "openapi": "3.1.0",
        "paths": ["/books"],
        "operations": {"get /books": "listBooks"},
    },
}


def inspect(filename, expected):
    path = RESULTS / filename
    if not path.exists():
        return {"producer": expected["producer"], "file": filename, "status": "fail", "errors": ["missing output file"]}
    doc = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    if doc.get("openapi") != expected["openapi"]:
        errors.append(f"openapi expected {expected['openapi']} got {doc.get('openapi')}")
    paths = sorted(doc.get("paths", {}))
    if paths != expected["paths"]:
        errors.append(f"paths expected {expected['paths']} got {paths}")
    for operation, operation_id in expected["operations"].items():
        method, api_path = operation.split(" ", 1)
        actual = doc.get("paths", {}).get(api_path, {}).get(method, {}).get("operationId")
        if actual != operation_id:
            errors.append(f"{operation} expected operationId {operation_id} got {actual}")
    return {
        "producer": expected["producer"],
        "file": filename,
        "status": "pass" if not errors else "fail",
        "openapi": doc.get("openapi"),
        "paths": paths,
        "errors": errors,
    }


def main():
    rows = [inspect(filename, expected) for filename, expected in EXPECTED.items()]
    payload = {"generatedAt": "2026-12-06", "rows": rows}
    (RESULTS / "producer-drift.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    for row in rows:
        print(row["producer"], row["status"], row.get("openapi"), row["errors"])
    if any(row["status"] != "pass" for row in rows):
        sys.exit(1)


if __name__ == "__main__":
    main()
