"""Measure cross-module seams in NetBox at a pinned commit.

The script performs three kinds of measurement:

1. Static Python import edges between NetBox app modules.
2. Current Django model relationship fields whose target model belongs to a
   different app module.
3. Git churn per app module over the fixed twelve-month measurement window.

It writes CSV/JSON artifacts consumed by the guide and by render_figures.py.
The measurement window and commit are pinned in netbox-modules.yml, so a later
run reproduces the historical measurement instead of silently moving it.

Example:
    python analysis/analyze_netbox_seams.py \
        --repo .cache/netbox \
        --out results
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml

MODEL_FIELD_TYPES = {"ForeignKey", "OneToOneField", "ManyToManyField"}
GENERATED_DIR_NAMES = {"migrations", "data"}
TEST_DIR_NAMES = {"tests"}

BASE_FRICTION_WEIGHTS = {
    "data": 0.50,
    "imports": 0.30,
    "cohesion": 0.20,
}


def load_config() -> dict[str, Any]:
    config_path = Path(__file__).with_name("netbox-modules.yml")
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def posix_rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def is_generated(path: Path) -> bool:
    return any(part in GENERATED_DIR_NAMES for part in path.parts)


def is_test(path: Path) -> bool:
    return any(part in TEST_DIR_NAMES for part in path.parts)


def production_python(path: Path) -> bool:
    test_file = path.name == "tests.py" or path.name.startswith("test_")
    return path.suffix == ".py" and not test_file and not is_generated(path) and not is_test(path)


def maintenance_python(path: Path) -> bool:
    return path.suffix == ".py" and not is_generated(path)


def module_for_path(path: Path, netbox_root: Path, modules: set[str]) -> str | None:
    try:
        rel = path.relative_to(netbox_root)
    except ValueError:
        return None
    if len(rel.parts) >= 2 and rel.parts[0] in modules:
        return rel.parts[0]
    return None


def module_parts_for_file(path: Path, netbox_root: Path) -> list[str]:
    rel = path.relative_to(netbox_root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return parts


def resolve_import_from(path: Path, netbox_root: Path, level: int, module: str | None) -> str | None:
    """Resolve a relative import to the project module namespace.

    NetBox places its project root on sys.path, so `netbox/dcim/models/foo.py`
    is logically `dcim.models.foo`, not `netbox.dcim.models.foo`.
    """
    parts = module_parts_for_file(path, netbox_root)
    package = parts if path.name == "__init__.py" else parts[:-1]
    keep = len(package) - (level - 1)
    if keep < 0:
        return None
    resolved = package[:keep]
    if module:
        resolved.extend(module.split("."))
    return ".".join(resolved) if resolved else None


def module_implementation_exists(netbox_root: Path, dotted_module: str) -> bool:
    parts = dotted_module.split(".")
    parent = netbox_root.joinpath(*parts[:-1])
    if not parent.is_dir():
        return False
    entries = {entry.name for entry in parent.iterdir()}
    name = parts[-1]
    return name in entries or f"{name}.py" in entries


def refine_import_from(module: str, aliases: list[ast.alias], netbox_root: Path) -> str:
    if len(aliases) != 1:
        return module
    candidate = f"{module}.{aliases[0].name}"
    if module_implementation_exists(netbox_root, candidate):
        return candidate
    return module


def import_nodes(tree: ast.AST, path: Path, netbox_root: Path):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                resolved = resolve_import_from(path, netbox_root, node.level, node.module)
                if resolved:
                    yield node.lineno, resolved
            elif node.module:
                yield node.lineno, refine_import_from(node.module, node.names, netbox_root)


def called_field_type(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Attribute):
        name = node.func.attr
    elif isinstance(node.func, ast.Name):
        name = node.func.id
    else:
        return None
    return name if name in MODEL_FIELD_TYPES else None


def relation_target(node: ast.Call) -> str | None:
    value = None
    for keyword in node.keywords:
        if keyword.arg == "to":
            value = keyword.value
            break
    if value is None and node.args:
        value = node.args[0]
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return value.value
    return None


def is_model_file(path: Path) -> bool:
    return path.name == "models.py" or "models" in path.parts


def imported_layer(imported_module: str) -> str:
    parts = imported_module.split(".")
    return parts[1] if len(parts) > 1 else "root"


def imported_layer_group(imported_module: str) -> str:
    layer = imported_layer(imported_module)
    if layer == "models":
        return "model"
    if layer in {"api", "graphql"}:
        return "api/graphql"
    if layer in {
        "forms",
        "formfields",
        "filtersets",
        "base_filtersets",
        "filterset_mixins",
        "tables",
        "ui",
        "views",
        "object_actions",
    }:
        return "form/filter/ui"
    return "other"


def summarize_edge_layers(import_edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts: Counter[tuple[str, str, str, str]] = Counter()
    for edge in import_edges:
        layer = imported_layer(edge["import_module"])
        group = imported_layer_group(edge["import_module"])
        counts[(edge["source_module"], "outgoing", layer, group)] += 1
        counts[(edge["target_module"], "incoming", layer, group)] += 1
    return [
        {
            "module": module,
            "direction": direction,
            "target_layer": layer,
            "target_layer_group": group,
            "edge_touchpoints": count,
        }
        for (module, direction, layer, group), count in sorted(counts.items())
    ]


def percentile(values: list[float]) -> list[float]:
    """Midrank percentile in (0, 1), stable for tiny samples."""
    ordered = sorted(values)
    result: list[float] = []
    for value in values:
        indexes = [i for i, item in enumerate(ordered) if item == value]
        result.append((sum(indexes) / len(indexes) + 1) / (len(ordered) + 1))
    return result


def perturb_weights(base: dict[str, float], key: str) -> dict[str, float]:
    scaled = dict(base)
    scaled[key] *= 1.2
    total = sum(scaled.values())
    return {name: value / total for name, value in scaled.items()}


def friction(row: dict[str, Any], weights: dict[str, float]) -> float:
    return (
        weights["data"] * row["data_coupling_pct"]
        + weights["imports"] * row["import_coupling_pct"]
        + weights["cohesion"] * (1.0 - row["cohesion_ratio"])
    )


def score_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    candidates = [row for row in rows if row["extraction_candidate"]]
    for metric in ("churn_commits_12m", "import_coupling_total", "data_coupling_total"):
        percentiles = percentile([float(row[metric]) for row in candidates])
        output_key = {
            "churn_commits_12m": "pressure_pct",
            "import_coupling_total": "import_coupling_pct",
            "data_coupling_total": "data_coupling_pct",
        }[metric]
        for row, value in zip(candidates, percentiles):
            row[output_key] = value

    for row in rows:
        if not row["extraction_candidate"]:
            row["pressure_pct"] = None
            row["import_coupling_pct"] = None
            row["data_coupling_pct"] = None
            row["friction"] = None
            row["ease"] = None
            row["priority_score"] = None
            continue
        row["friction"] = friction(row, BASE_FRICTION_WEIGHTS)
        row["ease"] = 1.0 - row["friction"]
        row["priority_score"] = 100.0 * math.sqrt(row["pressure_pct"] * row["ease"])

    ranked = sorted(candidates, key=lambda row: row["priority_score"], reverse=True)
    for rank, row in enumerate(ranked, start=1):
        row["priority_rank"] = rank
    for row in rows:
        if not row["extraction_candidate"]:
            row["priority_rank"] = None

    variants: dict[str, dict[str, float]] = {
        "base": BASE_FRICTION_WEIGHTS,
        "data_weight_plus_20pct": perturb_weights(BASE_FRICTION_WEIGHTS, "data"),
        "imports_weight_plus_20pct": perturb_weights(BASE_FRICTION_WEIGHTS, "imports"),
        "cohesion_weight_plus_20pct": perturb_weights(BASE_FRICTION_WEIGHTS, "cohesion"),
        "equal_weights": {"data": 1 / 3, "imports": 1 / 3, "cohesion": 1 / 3},
    }
    sensitivity: list[dict[str, Any]] = []
    for variant, weights in variants.items():
        scored = []
        for row in candidates:
            variant_friction = friction(row, weights)
            variant_score = 100.0 * math.sqrt(row["pressure_pct"] * (1.0 - variant_friction))
            scored.append((variant_score, row))
        for rank, (variant_score, row) in enumerate(sorted(scored, reverse=True, key=lambda item: item[0]), start=1):
            sensitivity.append({
                "variant": variant,
                "data_weight": round(weights["data"], 4),
                "import_weight": round(weights["imports"], 4),
                "cohesion_weight": round(weights["cohesion"], 4),
                "module": row["module"],
                "score": round(variant_score, 2),
                "rank": rank,
            })
    return rows, sensitivity


def read_churn(repo: Path, since: str, modules: set[str]) -> tuple[dict[str, Counter], int]:
    output = subprocess.check_output(
        ["git", "log", f"--since={since}", "--format=--COMMIT--%H", "--name-only"],
        cwd=repo,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    stats = {module: Counter() for module in modules}
    distinct_files = {module: set() for module in modules}
    current_hash: str | None = None
    current_files: set[str] = set()
    total_commits = 0

    def flush() -> None:
        nonlocal total_commits
        if not current_hash:
            return
        total_commits += 1
        touched: dict[str, set[str]] = defaultdict(set)
        for file_name in current_files:
            parts = file_name.split("/")
            if len(parts) < 3 or parts[0] != "netbox" or parts[1] not in modules:
                continue
            if any(part in GENERATED_DIR_NAMES for part in parts):
                continue
            module = parts[1]
            touched[module].add(file_name)
        for module, files in touched.items():
            stats[module]["churn_commits_12m"] += 1
            distinct_files[module].update(files)

    for line in output.splitlines():
        if line.startswith("--COMMIT--"):
            flush()
            current_hash = line.removeprefix("--COMMIT--").strip()
            current_files = set()
        elif line.strip():
            current_files.add(line.strip())
    flush()
    for module, files in distinct_files.items():
        stats[module]["churn_files_12m"] = len(files)
    return stats, total_commits


def analyze(repo: Path, out_dir: Path) -> dict[str, Any]:
    config = load_config()
    measurement = config["measurement"]
    modules_config = config["modules"]
    modules = set(modules_config)
    netbox_root = repo / "netbox"
    if not netbox_root.is_dir():
        raise SystemExit(f"NetBox source tree not found at {netbox_root}")

    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if head != measurement["commit"]:
        raise SystemExit(
            "The checkout is not at the pinned commit. Run: "
            f"git -C {repo} checkout {measurement['commit']}"
        )

    counts = {module: Counter() for module in modules}
    import_edges: list[dict[str, Any]] = []
    data_edges: list[dict[str, Any]] = []

    for path in sorted(netbox_root.rglob("*.py")):
        source_module = module_for_path(path, netbox_root, modules)
        if not source_module:
            continue
        if maintenance_python(path):
            counts[source_module]["python_files"] += 1
            counts[source_module]["loc"] += len(path.read_text(encoding="utf-8", errors="ignore").splitlines())
        if production_python(path) and (
            "api" in path.parts or "graphql" in path.parts or path.name == "urls.py"
        ):
            counts[source_module]["api_surface_files"] += 1
        if not production_python(path):
            continue

        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except (SyntaxError, UnicodeDecodeError):
            continue

        rel_file = posix_rel(path, repo)
        for line_number, imported_module in import_nodes(tree, path, netbox_root):
            target_module = imported_module.split(".")[0] if imported_module else None
            if target_module not in modules:
                continue
            if target_module == source_module:
                counts[source_module]["internal_import_edges"] += 1
            else:
                counts[source_module]["outgoing_import_edges"] += 1
                counts[target_module]["incoming_import_edges"] += 1
                import_edges.append({
                    "source_module": source_module,
                    "target_module": target_module,
                    "file": rel_file,
                    "line": line_number,
                    "import_module": imported_module,
                    "target_layer": imported_layer(imported_module),
                    "target_layer_group": imported_layer_group(imported_module),
                })

        if is_model_file(path):
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                field_type = called_field_type(node)
                if not field_type:
                    continue
                target = relation_target(node)
                if not target or "." not in target:
                    continue
                target_module, target_model = target.split(".", 1)
                if target_module not in modules:
                    continue
                if target_module == source_module:
                    counts[source_module]["internal_data_edges"] += 1
                else:
                    counts[source_module]["outgoing_data_edges"] += 1
                    counts[target_module]["incoming_data_edges"] += 1
                    data_edges.append({
                        "source_module": source_module,
                        "target_module": target_module,
                        "file": rel_file,
                        "line": node.lineno,
                        "target_model": target,
                        "field_type": field_type,
                    })

    churn, total_commits = read_churn(repo, measurement["since"], modules)
    rows: list[dict[str, Any]] = []
    for module in sorted(modules):
        module_config = modules_config[module]
        counter = counts[module]
        churn_counter = churn[module]
        internal_imports = counter["internal_import_edges"]
        outgoing_imports = counter["outgoing_import_edges"]
        total_own_imports = internal_imports + outgoing_imports
        cohesion = internal_imports / total_own_imports if total_own_imports else 0.0
        row: dict[str, Any] = {
            "module": module,
            "role": module_config["role"],
            "extraction_candidate": bool(module_config["extraction_candidate"]),
            "role_rationale": module_config["rationale"],
            "python_files": counter["python_files"],
            "loc": counter["loc"],
            "api_surface_files": counter["api_surface_files"],
            "churn_commits_12m": churn_counter["churn_commits_12m"],
            "churn_files_12m": churn_counter["churn_files_12m"],
            "internal_import_edges": internal_imports,
            "outgoing_import_edges": outgoing_imports,
            "incoming_import_edges": counter["incoming_import_edges"],
            "import_coupling_total": outgoing_imports + counter["incoming_import_edges"],
            "internal_data_edges": counter["internal_data_edges"],
            "outgoing_data_edges": counter["outgoing_data_edges"],
            "incoming_data_edges": counter["incoming_data_edges"],
            "data_coupling_total": counter["outgoing_data_edges"] + counter["incoming_data_edges"],
            "cohesion_ratio": cohesion,
        }
        rows.append(row)

    rows, sensitivity = score_rows(rows)

    out_dir.mkdir(parents=True, exist_ok=True)
    edge_fields = [
        "source_module",
        "target_module",
        "file",
        "line",
        "import_module",
        "target_layer",
        "target_layer_group",
    ]
    with (out_dir / "netbox-import-edges.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=edge_fields)
        writer.writeheader()
        writer.writerows(import_edges)

    edge_layer_rows = summarize_edge_layers(import_edges)
    edge_layer_fields = ["module", "direction", "target_layer", "target_layer_group", "edge_touchpoints"]
    with (out_dir / "netbox-edge-layers.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=edge_layer_fields)
        writer.writeheader()
        writer.writerows(edge_layer_rows)

    data_fields = ["source_module", "target_module", "file", "line", "target_model", "field_type"]
    with (out_dir / "netbox-data-edges.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=data_fields)
        writer.writeheader()
        writer.writerows(data_edges)

    metric_fields = [
        "module",
        "role",
        "extraction_candidate",
        "python_files",
        "loc",
        "api_surface_files",
        "churn_commits_12m",
        "churn_files_12m",
        "internal_import_edges",
        "outgoing_import_edges",
        "incoming_import_edges",
        "import_coupling_total",
        "internal_data_edges",
        "outgoing_data_edges",
        "incoming_data_edges",
        "data_coupling_total",
        "cohesion_ratio",
        "pressure_pct",
        "import_coupling_pct",
        "data_coupling_pct",
        "friction",
        "ease",
        "priority_score",
        "priority_rank",
    ]

    def rounded(row: dict[str, Any]) -> dict[str, Any]:
        output = {key: value for key, value in row.items() if key in metric_fields}
        for key in ("cohesion_ratio", "pressure_pct", "import_coupling_pct", "data_coupling_pct", "friction", "ease", "priority_score"):
            output[key] = "" if row[key] is None else round(float(row[key]), 4)
        output["priority_rank"] = "" if row["priority_rank"] is None else row["priority_rank"]
        return output

    with (out_dir / "netbox-seam-metrics.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=metric_fields)
        writer.writeheader()
        writer.writerows(rounded(row) for row in rows)

    with (out_dir / "netbox-sensitivity.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(sensitivity[0].keys()))
        writer.writeheader()
        writer.writerows(sensitivity)

    manifest = {
        "methodology": {
            "repository": measurement["repository"],
            "commit": measurement["commit"],
            "since": measurement["since"],
            "measuredAt": measurement["measured_at"],
            "window": "twelve months ending on measuredAt; git history is fixed by the pinned commit",
            "module_scope": "NetBox app modules listed in analysis/netbox-modules.yml; netbox/ and utilities/ are shared framework code and are not scored as extraction candidates",
            "generated_code_excluded": "migrations/ and data/ directories are excluded from edge and churn measurements",
            "test_policy": "test files count toward maintenance surface and churn; they are not import-edge sources",
            "import_policy": "static import statements in production Python files; star imports count once; dynamic imports are not visible; each edge records the first package below the imported module as its target layer",
            "data_policy": "current Django ForeignKey, OneToOneField and ManyToManyField declarations in model files with string app.Model targets; migrations are excluded",
            "total_commits_in_window": total_commits,
        },
        "scoring": {
            "pressure": "percentile rank of churn_commits_12m among extraction candidates",
            "friction": "0.50 * data coupling percentile + 0.30 * import coupling percentile + 0.20 * (1 - cohesion ratio)",
            "priority": "100 * sqrt(pressure * (1 - friction)); geometric mean penalizes candidates that are either quiet or deeply entangled",
            "interpretation": "screening aid for discussion, not a universal extraction oracle",
        },
        "modules": rows,
    }
    (out_dir / "netbox-seam-metrics.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Deterministic validation sample: every Nth edge, never random.
    sample_rows = []
    import_step = max(1, len(import_edges) // 20)
    data_step = max(1, len(data_edges) // 10)
    for index, edge in enumerate(import_edges):
        if len(sample_rows) < 20 and index % import_step == 0:
            sample_rows.append({"kind": "import", **edge})
    data_sample_count = 0
    for index, edge in enumerate(data_edges):
        if data_sample_count < 10 and index % data_step == 0:
            sample_rows.append({"kind": "data", **edge})
            data_sample_count += 1
    sample_fields = sorted({key for row in sample_rows for key in row})
    with (out_dir / "validation-sample.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=sample_fields)
        writer.writeheader()
        writer.writerows(sample_rows)

    candidates = sorted(
        (row for row in rows if row["extraction_candidate"]),
        key=lambda row: row["priority_score"],
        reverse=True,
    )
    lines = [
        "NetBox seam analysis",
        f"commit: {measurement['commit']}",
        f"window: {measurement['since']} through {measurement['measured_at']}",
        f"total commits in window: {total_commits}",
        f"import edges: {len(import_edges)}",
        f"data edges: {len(data_edges)}",
        "",
        "module           score  rank  churn  imports out/in  data out/in  cohesion",
    ]
    for row in candidates:
        lines.append(
            f"{row['module']:<15} {row['priority_score']:>5.1f} {row['priority_rank']:>5} "
            f"{row['churn_commits_12m']:>6} {row['outgoing_import_edges']:>8}/{row['incoming_import_edges']:<3} "
            f"{row['outgoing_data_edges']:>7}/{row['incoming_data_edges']:<3} {row['cohesion_ratio']:>8.2f}"
        )
    run_name = f"analysis-run-{measurement['measured_at'].replace('-', '')}.txt"
    (out_dir / run_name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, help="NetBox checkout at the pinned commit")
    parser.add_argument("--out", required=True, help="Output directory for CSV/JSON artifacts")
    args = parser.parse_args()
    analyze(Path(args.repo).resolve(), Path(args.out).resolve())
    print(f"Wrote seam analysis artifacts to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
