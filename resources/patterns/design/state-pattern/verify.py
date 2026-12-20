"""Run the State pattern demos, tests, and transition-matrix harnesses."""

from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
LANGUAGES = ("python", "javascript", "java")


def run(command, cwd=ROOT):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        command_line = " ".join(str(part) for part in command)
        raise RuntimeError(
            f"Command failed ({result.returncode}): {command_line}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def normalize(text):
    return text.replace("\r\n", "\n")


def expect_identical(label, outputs):
    values = list(outputs.values())
    if len(set(values)) != 1:
        for language, output in outputs.items():
            print(f"--- {label} ({language}) ---")
            print(output)
        raise AssertionError(f"{label} differs between languages")


def main():
    demos = {
        "python": normalize(run([sys.executable, "python/state_pattern.py"]).stdout),
        "javascript": normalize(run(["node", "javascript/state_pattern.js"]).stdout),
    }
    table_demos = {
        "python": normalize(run([sys.executable, "python/table_driven.py"]).stdout),
        "javascript": normalize(run(["node", "javascript/table_driven.js"]).stdout),
    }
    matrices = {
        "python": normalize(run([sys.executable, "python/transition_matrix.py"]).stdout),
        "javascript": normalize(run(["node", "javascript/transition_matrix.js"]).stdout),
    }

    with tempfile.TemporaryDirectory() as classes:
        sources = [str(path) for path in sorted((ROOT / "java").glob("*.java"))]
        run(["javac", "-d", classes, *sources])
        demos["java"] = normalize(run(["java", "-cp", classes, "StatePatternDemo"]).stdout)
        table_demos["java"] = normalize(run(["java", "-cp", classes, "TableDrivenDemo"]).stdout)
        matrices["java"] = normalize(run(["java", "-cp", classes, "TransitionMatrix"]).stdout)
        run(["java", "-cp", classes, "StatePatternTest"])

    expect_identical("demo output", demos)
    expect_identical("table-driven demo output", table_demos)
    if table_demos != demos:
        raise AssertionError("table-driven demos differ from class implementations")
    expect_identical("transition matrix", matrices)

    matrix_lines = matrices["python"].strip().splitlines()
    if len(matrix_lines) != 13:
        raise AssertionError(f"Expected 12 matrix rows plus header, got {len(matrix_lines) - 1}")

    run([sys.executable, "-m", "unittest", "discover", "-s", "python", "-p", "test_*.py"])
    run(["node", "--test", "javascript/test_state_pattern.js"])

    for language in LANGUAGES:
        expected_demo = (ROOT / "evidence" / f"demo-{language}.txt").read_text(encoding="utf-8")
        expected_matrix = (ROOT / "evidence" / f"transition-matrix-{language}.txt").read_text(encoding="utf-8")
        expected_table = (ROOT / "evidence" / f"demo-table-driven-{language}.txt").read_text(encoding="utf-8")
        if normalize(expected_demo) != demos[language]:
            raise AssertionError(f"demo evidence drifted for {language}")
        if normalize(expected_matrix) != matrices[language]:
            raise AssertionError(f"matrix evidence drifted for {language}")
        if normalize(expected_table) != table_demos[language]:
            raise AssertionError(f"table-driven evidence drifted for {language}")

    print("demos: same text across Python, JavaScript, Java")
    print("table-driven demos: same behavior as class implementations")
    print("matrix: 12/12 rows identical across Python, JavaScript, Java")
    print("tests: Python unittest, node:test, and Java assertions passed")
    print("evidence: generated outputs match evidence/*.txt")


if __name__ == "__main__":
    main()
