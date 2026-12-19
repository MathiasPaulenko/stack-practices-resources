"""Shared helpers for running the Java side without maven process nesting.

Maven is used once (setup) to compile and resolve the classpath; after that,
everything runs `java` directly — faster, and benchmark measurements are not
polluted by the maven wrapper's own memory and startup time.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLASSES = ROOT / "target" / "classes"
CP_FILE = ROOT / "target" / "cp.txt"

MVN_CMD = r"D:\Proyectos\codigo\stack-practices-web\scratch\parse-excel-files\apache-maven-3.9.16\bin\mvn.cmd"


def find_mvn():
    if Path(MVN_CMD).exists():
        return MVN_CMD
    return shutil.which("mvn") or shutil.which("mvn.cmd")


def java_available():
    return shutil.which("java") is not None


def setup_java():
    """Compile and resolve classpath. Returns True on success."""
    mvn = find_mvn()
    if not mvn:
        return False
    for goal in (["compile"], ["dependency:build-classpath", "-Dmdep.outputFile=target/cp.txt"]):
        proc = subprocess.run(
            " ".join([f'"{mvn}"', "-q", *goal]),
            cwd=ROOT, shell=True, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print(proc.stderr[-1500:], file=sys.stderr)
            return False
    return CP_FILE.exists()


def java_ready():
    return java_available() and CLASSES.exists() and CP_FILE.exists()


def java_cmd(main_class, *args):
    cp = str(CLASSES) + os.pathsep + CP_FILE.read_text(encoding="utf-8").strip()
    return ["java", "-Dstdout.encoding=UTF-8", "-cp", cp, main_class, *args]
