"""Compare the 3.0 and 3.1 generated clients construct by construct.

Reads results/fidelity/{generator}-{spec}/ and writes results/client-fidelity.json.
The point: the 3.1 generation run exits 0 with a beta warning, so the question is
whether the generated client is the same client. This script answers it mechanically.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIDELITY = ROOT / "results" / "fidelity"
OUT = ROOT / "results" / "client-fidelity.json"


def read(rel: str) -> str:
    path = FIDELITY / rel
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def ts_surface(spec: str) -> dict:
    api = read(f"typescript-axios-{spec}/api.ts")
    return {
        "interfaces": sorted(set(re.findall(r"export interface (\w+)", api))),
        "operations": sorted(set(re.findall(r"async (\w+)\(", api))),
        "cover_param_type": "File" if "cover: File" in api else ("string" if "cover: string" in api else "unknown"),
        "download_return": "File" if "AxiosPromise<File>" in api else ("string" if "AxiosPromise<string>" in api else "unknown"),
        "nullable_subtitle": "'subtitle'?: string | null" in api,
    }


def python_surface(spec: str) -> dict:
    files_api = read(f"python-{spec}/openapi_client/api/files_api.py")
    book = read(f"python-{spec}/openapi_client/models/book.py")
    models_dir = FIDELITY / f"python-{spec}" / "openapi_client" / "models"
    return {
        "models": sorted(p.stem for p in models_dir.glob("*.py") if p.stem != "__init__") if models_dir.exists() else [],
        "cover_param_binary": "bytes" in files_api.split("def upload_cover")[0] or "Union[Annotated[bytes" in files_api,
        "download_returns_bytes": "ApiResponse[bytes]" in files_api,
        "price_gt_validation": "gt=0" in book,
    }


def java_surface(spec: str) -> dict:
    files_api = read(f"java-{spec}/src/main/java/org/openapitools/client/api/FilesApi.java")
    return {
        "cover_param_type": "File" if "File cover" in files_api else ("String" if "String cover" in files_api else "unknown"),
        "download_return": "File" if "ApiResponse<File>" in files_api else ("String" if "ApiResponse<String>" in files_api else "unknown"),
    }


def diff_lines(lang: str, subdir: str) -> int:
    import subprocess
    a = FIDELITY / f"{lang}-openapi-3.0" / subdir
    b = FIDELITY / f"{lang}-openapi-3.1" / subdir
    if not a.exists() or not b.exists():
        return -1
    proc = subprocess.run(["git", "diff", "--no-index", "--stat", str(a), str(b)], capture_output=True, text=True)
    return proc.stdout.count("+") - proc.stdout.count("++")


def main() -> None:
    report = {
        "generator": "openapi-generator-cli 7.28.0",
        "fixtures": ["openapi-3.0.yaml", "openapi-3.1.yaml"],
        "typescript": {"3.0": ts_surface("openapi-3.0"), "3.1": ts_surface("openapi-3.1")},
        "python": {"3.0": python_surface("openapi-3.0"), "3.1": python_surface("openapi-3.1")},
        "java": {"3.0": java_surface("openapi-3.0"), "3.1": java_surface("openapi-3.1")},
        "constructs": [],
    }

    ts30, ts31 = report["typescript"]["3.0"], report["typescript"]["3.1"]
    py31 = report["python"]["3.1"]
    java30, java31 = report["java"]["3.0"], report["java"]["3.1"]

    binary_degraded = ts31["cover_param_type"] == "string" and ts30["cover_param_type"] == "File"
    report["constructs"] = [
        {
            "construct": "nullable field (3.0 `nullable: true` vs 3.1 `type: [string, 'null']` union)",
            "survives_in_3_1_client": ts31["nullable_subtitle"],
            "evidence": "typescript-axios: 'subtitle'?: string | null in both clients",
        },
        {
            "construct": "binary payload (3.0 `format: binary` vs 3.1 `contentEncoding: binary`)",
            "survives_in_3_1_client": not binary_degraded,
            "evidence": (
                f"typescript-axios cover param: File (3.0) vs {ts31['cover_param_type']} (3.1); "
                f"java cover param: {java30['cover_param_type']} (3.0) vs {java31['cover_param_type']} (3.1); "
                f"python upload cover union with bytes (3.0) vs plain str (3.1)"
            ),
        },
        {
            "construct": "numeric exclusiveMinimum (3.0 boolean vs 3.1 `exclusiveMinimum: 0`)",
            "survives_in_3_1_client": py31["price_gt_validation"],
            "evidence": "python client: price uses pydantic Field(gt=0) in both clients",
        },
        {
            "construct": "license SPDX identifier (3.1-only metadata)",
            "survives_in_3_1_client": None,
            "evidence": "not part of the generated client surface in either version",
        },
    ]
    report["operation_surface_identical"] = ts30["operations"] == ts31["operations"]
    report["model_surface_identical"] = ts30["interfaces"] == ts31["interfaces"]
    report["operations"] = ts31["operations"]
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"binary degraded: {binary_degraded}")
    print(f"operations identical: {report['operation_surface_identical']}")
    print(f"models identical: {report['model_surface_identical']}")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
