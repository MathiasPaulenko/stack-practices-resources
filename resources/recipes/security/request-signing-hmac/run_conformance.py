#!/usr/bin/env python3
"""Run the HMAC conformance matrix and the vendored AWS SigV4 test suite."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sign_request import sign, verify

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"


def run(command: list[str], cwd: Path = ROOT) -> str:
    completed = subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True)
    return completed.stdout.strip()


def docker_command(image: str, command: str) -> list[str]:
    return [
        "docker", "run", "--rm",
        "-v", f"{ROOT.as_posix()}:/work",
        "-w", "/work",
        image,
        "sh", "-c", command,
    ]


def language_commands() -> dict[str, tuple[list[str], str]]:
    commands: dict[str, tuple[list[str], str]] = {
        "python": ([sys.executable, "sign_request.py", "--conformance", "cases.tsv"], "python sign_request.py --conformance cases.tsv"),
        "javascript": (["node", "sign-request.js", "--conformance", "cases.tsv"], "node sign-request.js --conformance cases.tsv"),
    }
    if shutil.which("javac") and shutil.which("java"):
        commands["java"] = (["sh", "-lc", "javac HmacSigner.java RequestSigner.java && java RequestSigner --conformance cases.tsv"], "javac HmacSigner.java RequestSigner.java && java RequestSigner --conformance cases.tsv; Docker fallback: eclipse-temurin:21-jdk")
    else:
        commands["java"] = (docker_command("eclipse-temurin:21-jdk", "javac HmacSigner.java RequestSigner.java && java RequestSigner --conformance cases.tsv"), "javac HmacSigner.java RequestSigner.java && java RequestSigner --conformance cases.tsv; Docker fallback: eclipse-temurin:21-jdk")
    if shutil.which("go"):
        commands["go"] = (["go", "run", "sign-request.go", "--conformance", "cases.tsv"], "go run sign-request.go --conformance cases.tsv; Docker fallback: golang:1.25-alpine")
    else:
        commands["go"] = (docker_command("golang:1.25-alpine", "go run sign-request.go --conformance cases.tsv"), "go run sign-request.go --conformance cases.tsv; Docker fallback: golang:1.25-alpine")
    return commands


def load_vectors() -> list[dict]:
    return json.loads((ROOT / "golden-vectors.json").read_text(encoding="utf-8"))["vectors"]


def negative_scenarios(vector: dict) -> list[dict]:
    body = vector["body"].encode("utf-8")
    timestamp = datetime.strptime(vector["timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    base = {
        "secret": vector["secret"],
        "method": vector["method"],
        "path": vector["path"],
        "query": vector["query"],
        "timestamp": vector["timestamp"],
        "body": body,
        "signature": vector["signature"],
        "now": timestamp,
    }

    def check(**changes):
        values = {**base, **changes}
        return verify(
            values["secret"], values["method"], values["path"], values["query"], values["timestamp"],
            values["body"], values["signature"], now=values["now"],
        )

    loose_timestamp = "2025-1-2T03:04:06Z"
    loose_signature = sign(
        vector["secret"], vector["method"], vector["path"], vector["query"], loose_timestamp, body
    )

    return [
        {"id": "valid-control", "expected": True, "actual": check()},
        {"id": "reordered-query-parameters", "expected": True, "actual": check(query="a=2&a=1&b=two%20words")},
        {"id": "json-body-whitespace-mutation", "expected": False, "actual": check(body=b'{"item":"book", "qty":1}')},
        {"id": "plus-is-not-percent-encoded-space", "expected": False, "actual": check(query="b=two+words&a=1&a=2")},
        {"id": "stale-timestamp", "expected": False, "actual": check(now=timestamp + timedelta(seconds=301))},
        {"id": "future-timestamp", "expected": False, "actual": check(now=timestamp - timedelta(seconds=301))},
        {"id": "noncanonical-timestamp-format", "expected": False, "actual": check(timestamp=loose_timestamp, signature=loose_signature)},
        {"id": "missing-signature-header", "expected": False, "actual": check(signature="")},
        {"id": "malformed-percent-escape", "expected": False, "actual": check(query="bad=%zz")},
        {"id": "truncated-signature", "expected": False, "actual": check(signature=vector["signature"][:-2])},
        {"id": "wrong-secret", "expected": False, "actual": check(secret="wrong-secret")},
    ]


def main() -> None:
    vectors = load_vectors()
    conformance_rows = []
    commands = language_commands()
    outputs = {}
    for language, (command, printable) in commands.items():
        rows = json.loads(run(command))
        if language == "java":
            for class_file in (ROOT / "HmacSigner.class", ROOT / "RequestSigner.class"):
                class_file.unlink(missing_ok=True)
        outputs[language] = rows
        for row in rows:
            conformance_rows.append(
                {
                    "vector": row["id"],
                    "language": language,
                    "canonicalMatches": row["canonicalMatches"],
                    "signatureMatches": row["signatureMatches"],
                    "verify": row["verify"],
                    "pass": row["canonicalMatches"] and row["signatureMatches"] and row["verify"],
                }
            )
    signatures_by_vector = {}
    for language, rows in outputs.items():
        for row in rows:
            signatures_by_vector.setdefault(row["id"], set()).add(row["signature"])
    interop = [
        {"vector": ident, "distinctSignatures": len(values), "pass": len(values) == 1}
        for ident, values in sorted(signatures_by_vector.items())
    ]
    usage_output = run([sys.executable, "example_usage.py"])
    usage_passed = vectors[1]["signature"] in usage_output and usage_output.splitlines()[-1] == "True"

    scenarios = negative_scenarios(vectors[1])
    scenarios_passed = all(row["expected"] == row["actual"] for row in scenarios)
    matrix = {
        "methodology": {
            "contractVersion": 1,
            "vectors": len(vectors),
            "languages": sorted(commands),
            "commands": {language: printable for language, (_, printable) in sorted(commands.items())},
            "recordedEnvironment": {
                "date": "2026-12-15",
                "python": "3.15.2",
                "node": "v26.13.1",
                "java": "OpenJDK Temurin 21.0.13.1+2 (eclipse-temurin:21-jdk)",
                "go": "go1.25.14 linux/amd64 (golang:1.25-alpine)",
            },
            "note": "Vector timestamps are fixed; verifiers receive the same fixed clock so freshness is tested independently of wall time.",
        },
        "conformance": conformance_rows,
        "interop": interop,
        "behaviorScenarios": scenarios,
        "summary": {
            "languageChecks": len(conformance_rows),
            "languageChecksPassed": sum(row["pass"] for row in conformance_rows),
            "interopVectorsPassed": sum(row["pass"] for row in interop),
            "interopVectors": len(interop),
            "positiveControlsPassed": sum(row["expected"] == row["actual"] for row in scenarios if row["expected"]),
            "positiveControls": sum(1 for row in scenarios if row["expected"]),
            "negativeScenariosPassed": sum(row["expected"] == row["actual"] for row in scenarios if not row["expected"]),
            "negativeScenarios": sum(1 for row in scenarios if not row["expected"]),
            "exampleUsagePassed": usage_passed,
            "pass": all(row["pass"] for row in conformance_rows) and all(row["pass"] for row in interop) and scenarios_passed and usage_passed,
        },
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "conformance-matrix.json").write_text(json.dumps(matrix, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    import importlib.util
    spec = importlib.util.spec_from_file_location("aws_sigv4", ROOT / "aws-sigv4.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sigv4 = module.run_suite(ROOT / "aws4_testsuite")
    (RESULTS / "sigv4-results.json").write_text(json.dumps(sigv4, indent=2, sort_keys=True) + chr(10), encoding="utf-8")

    summary = matrix["summary"]
    print(
        "hmac {}/{} language checks, {}/{} interop vectors, {}/{} positive controls, {}/{} negative scenarios; sigv4 {}/{} vectors".format(
            summary["languageChecksPassed"], summary["languageChecks"],
            summary["interopVectorsPassed"], summary["interopVectors"],
            summary["positiveControlsPassed"], summary["positiveControls"],
            summary["negativeScenariosPassed"], summary["negativeScenarios"],
            sigv4["passed"], sigv4["vectors"],
        )
    )
    if not summary["pass"] or sigv4["passed"] != sigv4["vectors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
