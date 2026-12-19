import csv
import json
import os
import platform
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"
RESULTS_JSON = OUTPUT_DIR / "benchmark-results.json"
SUMMARY_CSV = OUTPUT_DIR / "benchmark-summary.csv"
EXPERIMENT_VERSION = 2
RUNS = 7
WARMUP = 2

PROFILES = {
    "bcrypt": ["cost10", "cost12", "cost14"],
    "argon2id": ["owasp-minimum", "rfc-low-memory", "single-lane-64mib"],
    "pbkdf2": ["210k", "owasp-fips", "1m"],
}


def command_output(command: list[str], cwd: Path = ROOT) -> str:
    return subprocess.check_output(command, cwd=cwd, text=True).strip()


def runtime_versions() -> dict[str, str]:
    try:
        node = command_output(["node", "--version"])
    except Exception:
        node = "unavailable"
    try:
        java = subprocess.run(
            ["java", "-version"], capture_output=True, text=True, check=True
        ).stderr.splitlines()[0]
    except Exception:
        java = "unavailable"
    return {
        "python": platform.python_version(),
        "nodejs": node,
        "java": java,
    }


def machine_metadata() -> dict[str, object]:
    return {
        "os": f"{platform.system()} {platform.release()}",
        "machine": platform.machine(),
        "cpu": os.environ.get("PROCESSOR_IDENTIFIER", platform.processor() or "unknown"),
        "logicalCores": os.cpu_count(),
    }


def existing_measured_at() -> str:
    if RESULTS_JSON.exists():
        try:
            existing = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
            if existing.get("methodology", {}).get("experimentVersion") == EXPERIMENT_VERSION:
                return existing["methodology"]["measuredAt"]
        except Exception:
            pass
    return date.today().isoformat()


def run_one(language: str, algorithm: str, profile: str, output: Path) -> dict:
    args = [
        "--algorithm", algorithm,
        "--profile", profile,
        "--runs", str(RUNS),
        "--warmup", str(WARMUP),
        "--output", str(output),
    ]
    if language == "python":
        command = [sys.executable, str(ROOT / "benchmark_passwords.py"), *args]
    elif language == "nodejs":
        command = ["node", str(ROOT / "benchmark_passwords.js"), *args]
    elif language == "java":
        mvn = os.environ.get("MAVEN_CMD", "mvn")
        if "/" in mvn or "\\" in mvn:
            mvn = str(Path(mvn).resolve())
        if os.name == "nt" and not mvn.lower().endswith(".cmd") and Path(mvn + ".cmd").exists():
            mvn += ".cmd"
        command = [
            mvn,
            "-q",
            "exec:java",
            "-Dexec.mainClass=BenchmarkPasswords",
            "-Dexec.args=" + " ".join(args),
        ]
    else:
        raise ValueError(language)
    subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return json.loads(output.read_text(encoding="utf-8").strip())


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        for language in ("python", "nodejs", "java"):
            for algorithm, profiles in PROFILES.items():
                for profile in profiles:
                    out = temp / f"{language}-{algorithm}-{profile}.json"
                    print(f"measuring {language} {algorithm} {profile}", flush=True)
                    rows.append(run_one(language, algorithm, profile, out))

    methodology = {
        "experimentVersion": EXPERIMENT_VERSION,
        "measuredAt": existing_measured_at(),
        "runs": RUNS,
        "warmup": WARMUP,
        "timing": "in-process wall time per hash; process startup excluded",
        "password": "supersecret-benchmark-input (fixed test input)",
        "machine": machine_metadata(),
        "runtimes": runtime_versions(),
        "libraries": {
            "python": "bcrypt 5.0.0, argon2-cffi 25.1.0, hashlib PBKDF2",
            "nodejs": "bcrypt 6.0.0, argon2 0.45.2, node:crypto PBKDF2",
            "java": "Bouncy Castle bcprov-jdk18on 1.87, javax.crypto PBKDF2",
        },
    }
    document = {"methodology": methodology, "results": rows}
    RESULTS_JSON.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    with SUMMARY_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["language", "algorithm", "profile", "median_ms", "p95_ms", "min_ms", "max_ms", "runs", "warmup"],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in writer.fieldnames})
    print(f"wrote {RESULTS_JSON}")
    print(f"wrote {SUMMARY_CSV}")


if __name__ == "__main__":
    main()
