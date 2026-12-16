import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"


def run_command(args):
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"command failed: {' '.join(map(str, args))}\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout


def write_output(name: str, content: str) -> None:
    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / name).write_text(content, encoding="utf-8", newline="")


def java_output() -> str:
    with tempfile.TemporaryDirectory() as tmp:
        compile_result = subprocess.run(
            ["javac", "-d", tmp, str(ROOT / "UserMvc.java")],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        if compile_result.returncode != 0:
            raise RuntimeError(compile_result.stderr)
        return run_command(["java", "-cp", tmp, "UserMvc"])


def main() -> None:
    write_output("active-python.txt", run_command([sys.executable, "mvc.py"]))
    write_output("active-node.txt", run_command(["node", "mvc.js"]))
    write_output("active-java.txt", java_output())
    write_output(
        "passive-flow-python.txt",
        run_command([sys.executable, "experiments/passive_web_flow.py"]),
    )
    write_output("active-flow-node.txt", run_command(["node", "experiments/active_flow.js"]))
    write_output(
        "notification-flood-node.csv",
        run_command(["node", "experiments/notification_flood.js"]),
    )
    write_output(
        "burst-scaling-node.csv",
        run_command(["node", "experiments/burst_scaling.js"]),
    )
    write_output("layer-placement-python.txt", run_command([sys.executable, "layer_placement.py"]))
    print("outputs regenerated in", OUTPUTS)


if __name__ == "__main__":
    main()
