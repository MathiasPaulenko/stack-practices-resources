"""Run the State pattern demos, tests, and transition-matrix harnesses."""

from pathlib import Path
import csv
import difflib
import io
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


def expect_same_matrix(language, class_matrix, table_matrix):
    if table_matrix == class_matrix:
        return
    diff = "\n".join(
        difflib.unified_diff(
            class_matrix.splitlines(),
            table_matrix.splitlines(),
            fromfile=f"{language} class matrix",
            tofile=f"{language} table-driven matrix",
            lineterm="",
        )
    )
    raise AssertionError(
        f"table-driven transition matrix diverges from class implementation for {language}:\n{diff}"
    )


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
    table_matrices = {
        "python": normalize(run([sys.executable, "python/transition_matrix.py", "table"]).stdout),
        "javascript": normalize(run(["node", "javascript/transition_matrix.js", "table"]).stdout),
    }

    with tempfile.TemporaryDirectory() as classes:
        sources = [str(path) for path in sorted((ROOT / "java").glob("*.java"))]
        run(["javac", "-d", classes, *sources])
        demos["java"] = normalize(run(["java", "-cp", classes, "StatePatternDemo"]).stdout)
        table_demos["java"] = normalize(run(["java", "-cp", classes, "TableDrivenDemo"]).stdout)
        matrices["java"] = normalize(run(["java", "-cp", classes, "TransitionMatrix"]).stdout)
        table_matrices["java"] = normalize(run(["java", "-cp", classes, "TransitionMatrix", "table"]).stdout)
        run(["java", "-cp", classes, "StatePatternTest"])

    expect_identical("demo output", demos)
    expect_identical("table-driven demo output", table_demos)
    if table_demos != demos:
        raise AssertionError("table-driven demos differ from class implementations")
    expect_identical("transition matrix", matrices)
    for language in LANGUAGES:
        expect_same_matrix(language, matrices[language], table_matrices[language])
    expect_identical("table-driven transition matrix", table_matrices)

    matrix_lines = matrices["python"].strip().splitlines()
    if len(matrix_lines) != 13:
        raise AssertionError(f"Expected 12 matrix rows plus header, got {len(matrix_lines) - 1}")
    rows = list(csv.DictReader(io.StringIO(matrices["python"])))
    accepted = 0
    rejected = 0
    for row in rows:
        if row["result"].startswith("error:"):
            rejected += 1
            if row["state_after"] != row["state"]:
                raise AssertionError(f"Rejected transition moved state: {row}")
            if row["effect"] != "-":
                raise AssertionError(f"Rejected transition captured an effect: {row}")
        else:
            accepted += 1
            if row["state_after"] != row["result"]:
                raise AssertionError(f"Accepted transition landed somewhere else: {row}")
            if row["effect"] == "-":
                raise AssertionError(f"Accepted transition captured no effect: {row}")
    if (accepted, rejected) != (4, 8):
        raise AssertionError(f"Expected 4 accepted and 8 rejected transitions, got {accepted}/{rejected}")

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

    run([sys.executable, "make_matrix_chart.py"])
    chart_dir = ROOT / "evidence" / "charts"
    expected_charts = {
        "state-pattern-transition-matrix.svg": (960, 650),
        "state-pattern-transition-matrix.es.svg": (960, 650),
        "state-pattern-transition-matrix-mobile.svg": (390, None),
        "state-pattern-transition-matrix-mobile.es.svg": (390, None),
    }
    for name, (width, height) in expected_charts.items():
        path = chart_dir / name
        if not path.exists():
            raise AssertionError(f"missing generated chart: {name}")
        chart = path.read_text(encoding="utf-8")
        if f'width="{width}"' not in chart:
            raise AssertionError(f"unexpected chart width in {name}")
        if height is not None and f'height="{height}"' not in chart:
            raise AssertionError(f"unexpected chart height in {name}")
        for entity in ("&rarr;", "&middot;", "&nbsp;"):
            if entity in chart:
                raise AssertionError(f"named HTML entity {entity} breaks SVG XML in {name}")
        if chart.count("state_after") < 12:
            raise AssertionError(f"chart does not render the measured state_after evidence: {name}")

    print("demos: same text across Python, JavaScript, Java")
    print("table-driven demos: same behavior as class implementations")
    print("matrix: 12/12 rows identical across Python, JavaScript, Java (4 accepted, 8 rejected unchanged)")
    print("table matrix: 12/12 rows identical to class implementations in Python, JavaScript, Java")
    print("tests: Python unittest, node:test, and Java assertions passed")
    print("evidence: generated outputs match evidence/*.txt")
    print("charts: localized desktop/mobile SVGs regenerated from matrix evidence")


if __name__ == "__main__":
    main()
