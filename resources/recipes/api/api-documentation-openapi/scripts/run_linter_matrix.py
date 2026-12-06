"""Run pinned OpenAPI linters against the versioned fixtures and store raw output."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
LOGS = RESULTS / "logs"
SPECS = ["openapi-3.0.yaml", "openapi-3.1.yaml", "openapi-3.2.yaml"]
TOOLS = {
    "redocly": {
        "version": "2.87.0",
        "command": ["npx", "-y", "@redocly/cli@2.87.0", "lint", "--config", "redocly_ruleset.yaml"],
    },
    "spectral": {
        "version": "6.17.1",
        "command": ["npx", "-y", "@stoplight/spectral-cli@6.17.1", "lint", "--ruleset", "spectral.yaml"],
    },
}


def run(command):
    return subprocess.run(command, cwd=ROOT, text=True, capture_output=True, shell=(command[0] == "npx"))


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    rows = []
    for tool, meta in TOOLS.items():
        for spec in SPECS:
            proc = run(meta["command"] + [f"fixtures/{spec}"])
            output = proc.stdout + proc.stderr
            log = LOGS / f"{tool}-{spec.replace('.yaml','')}.log"
            log.write_text(output, encoding="utf-8")
            rows.append({
                "tool": tool,
                "version": meta["version"],
                "spec": spec,
                "status": "pass" if proc.returncode == 0 else "fail",
                "exitCode": proc.returncode,
                "log": str(log.relative_to(ROOT)),
            })
            print(tool, spec, proc.returncode)
    payload = {"generatedAt": datetime.now(timezone.utc).isoformat(), "rows": rows}
    (RESULTS / "linter-matrix.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
