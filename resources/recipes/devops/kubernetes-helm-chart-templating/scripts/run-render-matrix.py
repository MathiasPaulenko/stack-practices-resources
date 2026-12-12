#!/usr/bin/env python3
"""Render the chart matrix and capture evidence for the StackPractices recipe."""

from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import platform
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class Case:
    name: str
    args: tuple[str, ...]
    mutation: str | None = None
    values_file: str | None = None
    expected_exit: int = 0
    note: str = ""


CASES = [
    Case(
        "valid-default",
        (),
        note="baseline render with chart defaults",
    ),
    Case(
        "valid-production",
        ("-f", "my-chart/values/production.yaml"),
        note="production override renders ingress and production values",
    ),
    Case(
        "precedence-order",
        (
            "-f",
            "my-chart/values/staging.yaml",
            "-f",
            "my-chart/values/production.yaml",
            "--set",
            "replicaCount=7",
            "--set-string",
            "config.BUILD_SHA=abc123",
        ),
        note="production is passed after staging, so production wins; --set wins last",
    ),
    Case(
        "precedence-reverse",
        (
            "-f",
            "my-chart/values/production.yaml",
            "-f",
            "my-chart/values/staging.yaml",
        ),
        note="reversing the same two files makes staging win",
    ),
    Case(
        "merge-null-array",
        ("-f", "case-values.yaml"),
        values_file="merge-null-array.yaml",
        note="null deletes OPTIONAL_ENDPOINT; the hosts array is replaced, not merged",
    ),
    Case(
        "multidoc-values",
        ("-f", "case-values.yaml"),
        values_file="multidoc.yaml",
        note="Helm 3 reads only the first YAML document; Helm 4 merges all documents",
    ),
    Case(
        "subchart-global",
        ("-f", "case-values.yaml"),
        values_file="subchart-global.yaml",
        note="parent values reach the cache subchart scope and global values stay global",
    ),
    Case(
        "optional-default",
        ("-f", "case-values.yaml"),
        values_file="optional-default.yaml",
        note="a deleted optional LOG_LEVEL falls back to the template default",
    ),
    Case(
        "missing-no-guard",
        ("-f", "case-values.yaml"),
        mutation="unguarded-log-deployment",
        values_file="optional-default.yaml",
        note="without default or required, the missing value renders as an empty YAML scalar",
    ),
    Case(
        "unquoted-types",
        ("-f", "case-values.yaml"),
        mutation="unquoted-configmap",
        values_file="unquoted-types.yaml",
        note="without quote, off becomes false and 2.0 becomes 2 in the rendered YAML",
    ),
    Case(
        "bad-whitespace",
        (),
        mutation="bad-whitespace",
        expected_exit=1,
        note="bad indentation produces a YAML parse error before anything is installed",
    ),
    Case(
        "indent-vs-nindent",
        (),
        mutation="indent-deployment",
        expected_exit=1,
        note="indent without a leading newline makes the rendered Deployment invalid YAML",
    ),
    Case(
        "schema-wrong-type",
        ("-f", "case-values.yaml"),
        values_file="schema-wrong-types.yaml",
        expected_exit=1,
        note="values.schema.json rejects a string in service.port",
    ),
    Case(
        "schema-invalid-enum",
        ("-f", "case-values.yaml"),
        values_file="schema-invalid-enum.yaml",
        expected_exit=1,
        note="values.schema.json rejects a LOG_LEVEL outside the enum",
    ),
    Case(
        "schema-missing-required",
        ("-f", "case-values.yaml"),
        values_file="missing-required.yaml",
        expected_exit=1,
        note="the schema rejects the deleted APP_VERSION before template execution",
    ),
    Case(
        "template-missing-required",
        ("-f", "case-values.yaml"),
        mutation="remove-schema",
        values_file="missing-required.yaml",
        expected_exit=1,
        note="without the schema, the required function fails during template execution",
    ),
    Case(
        "scope-dot-in-range",
        ("-f", "case-values.yaml"),
        mutation="scope-dot-ingress",
        values_file="merge-null-array.yaml",
        expected_exit=1,
        note="using dot instead of dollar inside range loses the root scope",
    ),
    Case(
        "helper-collision",
        (),
        mutation="helper-collision",
        note="one globally registered helper name wins in both parent and subchart",
    ),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helm3", type=Path, help="Path to a Helm 3 binary")
    parser.add_argument("--helm4", type=Path, help="Path to a Helm 4 binary")
    parser.add_argument("--helm", type=Path, help="Path to a single Helm binary")
    return parser.parse_args()


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def sha256_text(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def normalized_sha256(content: str) -> str:
    lines = [line.rstrip() for line in content.splitlines() if line.strip()]
    return sha256_text("\n".join(lines) + "\n")


def copy_case_template(root: Path, chart: Path, source_name: str, target: str) -> None:
    shutil.copyfile(root / "cases" / "templates" / source_name, chart / target)


def mutate_chart(root: Path, chart: Path, mutation: str | None) -> None:
    if mutation is None:
        return
    if mutation == "unquoted-configmap":
        copy_case_template(root, chart, "unquoted-configmap.yaml", "templates/configmap.yaml")
        (chart / "values.schema.json").unlink()
    elif mutation == "bad-whitespace":
        copy_case_template(root, chart, "bad-whitespace-configmap.yaml", "templates/configmap.yaml")
    elif mutation == "indent-deployment":
        copy_case_template(root, chart, "indent-deployment.yaml", "templates/deployment.yaml")
    elif mutation == "remove-schema":
        (chart / "values.schema.json").unlink()
    elif mutation == "unguarded-log-deployment":
        copy_case_template(root, chart, "unguarded-log-deployment.yaml", "templates/deployment.yaml")
        (chart / "values.schema.json").unlink()
    elif mutation == "scope-dot-ingress":
        copy_case_template(root, chart, "scope-dot-ingress.yaml", "templates/ingress.yaml")
    elif mutation == "helper-collision":
        copy_case_template(root, chart, "collision-parent.tpl", "templates/collision.tpl")
        copy_case_template(root, chart, "collision-cache.tpl", "charts/cache/templates/collision.tpl")
        copy_case_template(root, chart, "collision-parent.yaml", "templates/collision.yaml")
        copy_case_template(root, chart, "collision-cache.yaml", "charts/cache/templates/collision.yaml")
    else:
        raise ValueError(f"Unknown mutation: {mutation}")


def helm_label(path: Path, explicit: str | None) -> str:
    if explicit:
        return explicit
    version = run([str(path), "version", "--short"], Path.cwd()).stdout.strip()
    if version.startswith("v3."):
        return "helm3"
    if version.startswith("v4."):
        return "helm4"
    return "helm"


def main() -> int:
    args = parse_args()
    root = Path(__file__).resolve().parents[1]
    evidence = root / "evidence"
    evidence.mkdir(exist_ok=True)

    binaries: list[tuple[str, Path]] = []
    if args.helm:
        binaries.append((helm_label(args.helm, None), args.helm))
    if args.helm3:
        binaries.append(("helm3", args.helm3))
    if args.helm4:
        binaries.append(("helm4", args.helm4))
    if not binaries:
        default_helm = shutil.which("helm")
        if not default_helm:
            print("No Helm binary found. Pass --helm, --helm3, and/or --helm4.", file=sys.stderr)
            return 2
        binaries.append((helm_label(Path(default_helm), None), Path(default_helm)))

    rows: list[dict[str, str | int]] = []
    outputs: dict[tuple[str, str], str] = {}
    failures: list[str] = []
    versions: list[str] = []

    for label, binary in binaries:
        version_proc = run([str(binary), "version", "--short"], root)
        version = version_proc.stdout.strip()
        versions.append(f"{label}: {version}")

        lint_proc = run([str(binary), "lint", "./my-chart"], root)
        write_text(evidence / f"lint-{label}.txt", lint_proc.stdout + lint_proc.stderr)

        for case in CASES:
            with tempfile.TemporaryDirectory(prefix="helm-render-matrix-") as tmp_name:
                tmp = Path(tmp_name)
                chart = tmp / "my-chart"
                shutil.copytree(root / "my-chart", chart)
                mutate_chart(root, chart, case.mutation)

                case_args = list(case.args)
                if case.values_file:
                    shutil.copyfile(root / "cases" / "values" / case.values_file, tmp / "case-values.yaml")

                command = [str(binary), "template", "my-app", "./my-chart", *case_args]
                display_command = "helm template my-app ./my-chart" + (" " + " ".join(case_args) if case_args else "")
                proc = run(command, tmp)

                stdout_name = f"{case.name}-{label}-stdout.txt"
                stderr_name = f"{case.name}-{label}-stderr.txt"
                write_text(evidence / stdout_name, proc.stdout)
                write_text(evidence / stderr_name, proc.stderr)
                outputs[(case.name, label)] = proc.stdout

                first_error = next((line for line in proc.stderr.splitlines() if line.strip()), "")
                row = {
                    "scenario": case.name,
                    "helm_label": label,
                    "helm_version": version,
                    "exit_code": proc.returncode,
                    "expected_exit": case.expected_exit,
                    "command": display_command,
                    "stdout_file": stdout_name,
                    "stderr_file": stderr_name,
                    "stdout_sha256": sha256_text(proc.stdout),
                    "normalized_sha256": normalized_sha256(proc.stdout),
                    "error_excerpt": first_error,
                    "note": case.note,
                }
                rows.append(row)
                if proc.returncode != case.expected_exit:
                    failures.append(
                        f"{case.name}/{label}: expected exit {case.expected_exit}, got {proc.returncode}"
                    )

    labels = [label for label, _ in binaries]
    if "helm3" in labels and "helm4" in labels:
        for case in CASES:
            h3 = outputs.get((case.name, "helm3"), "")
            h4 = outputs.get((case.name, "helm4"), "")
            diff = "\n".join(
                difflib.unified_diff(
                    h3.splitlines(),
                    h4.splitlines(),
                    fromfile=f"{case.name}/helm3",
                    tofile=f"{case.name}/helm4",
                    lineterm="",
                )
            )
            write_text(evidence / f"diff-{case.name}-helm3-helm4.txt", diff + ("\n" if diff else ""))

    fieldnames = [
        "scenario",
        "helm_label",
        "helm_version",
        "exit_code",
        "expected_exit",
        "command",
        "stdout_file",
        "stderr_file",
        "stdout_sha256",
        "normalized_sha256",
        "error_excerpt",
        "note",
    ]
    with (evidence / "render-matrix.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    environment = [
        f"generated_at_utc: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"python: {sys.version.split()[0]}",
        f"platform: {platform.platform()}",
        *versions,
    ]
    write_text(evidence / "environment.txt", "\n".join(environment) + "\n")

    if failures:
        print("Unexpected matrix results:", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        return 1

    print(f"Wrote {len(rows)} matrix rows to {evidence / 'render-matrix.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
