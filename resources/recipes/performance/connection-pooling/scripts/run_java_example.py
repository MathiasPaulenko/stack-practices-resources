"""Run the HikariCP/OkHttp example against the compose network and capture real output."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
NETWORK = "connection-pooling-lab"


def run(command, check=True):
    return subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=check)


def main():
    run(["docker", "compose", "up", "-d", "--wait"])
    command = [
        "docker", "run", "--rm",
        "--network", NETWORK,
        "-v", f"{(ROOT / 'java').as_posix()}:/workspace",
        "-v", "connection-pooling-m2:/root/.m2",
        "-w", "/workspace",
        "-e", "JDBC_URL=jdbc:postgresql://postgres:5432/bench",
        "-e", "PGUSER=bench",
        "-e", "PGPASSWORD=bench",
        "-e", "HTTP_BASE_URL=http://http-target:8000",
        "maven:3.9.11-eclipse-temurin-21",
        "mvn", "-q", "compile", "exec:java",
    ]
    print("$ " + " ".join(command[:6]) + " ... mvn -q compile exec:java", flush=True)
    completed = run(command, check=False)
    output = (completed.stdout or "") + (completed.stderr or "")
    noise_prefixes = ("Downloading ", "Downloaded ", "Progress ", "[INFO] Scanning")
    program_lines = [
        line for line in output.splitlines()
        if line.strip() and not line.startswith(noise_prefixes) and not line.startswith("WARNING:")
    ]
    header = [
        "java HikariCP/OkHttp example against the compose network",
        "image: maven:3.9.11-eclipse-temurin-21 · mvn compile exec:java",
        "",
    ]
    text = "\n".join(header + program_lines).strip() + "\n"
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "java-run.txt").write_text(text, encoding="utf-8")
    print(text)
    if completed.returncode != 0:
        print(f"java example failed with exit code {completed.returncode}", file=sys.stderr)
        raise SystemExit(completed.returncode)
    if "distinct_backend_pids=" not in text or "http status: 200" not in text:
        print("java example output is missing expected evidence lines", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
