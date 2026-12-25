"""Generate the controlled pytest suites used by the benchmark harness."""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ShapeSpec:
    files: int
    cases_per_file: int
    fast_share: float
    fast_delay: float
    slow_delay: float
    iterations: int = 0
    session_setup_seconds: float = 0.0

    @property
    def test_count(self) -> int:
        return self.files * self.cases_per_file


SHAPE_SPECS = {
    "unit": ShapeSpec(files=12, cases_per_file=20, fast_share=0.80, fast_delay=0.0, slow_delay=0.0, iterations=9000),
    "io": ShapeSpec(files=12, cases_per_file=12, fast_share=0.83, fast_delay=0.008, slow_delay=0.080),
    "setup-heavy": ShapeSpec(
        files=8,
        cases_per_file=12,
        fast_share=0.75,
        fast_delay=0.015,
        slow_delay=0.035,
        session_setup_seconds=0.70,
    ),
}


TIMING_CONFTEST = '''"""Shared instrumentation for the generated benchmark suites."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

if os.environ.get("PYTEST_LAB_HEAVY_IMPORT") == "1":
    import suitepkg.heavy_import  # noqa: F401


def _timing_file() -> Path | None:
    raw = os.environ.get("PYTEST_TIMING_DIR")
    if not raw:
        return None
    worker = os.environ.get("PYTEST_XDIST_WORKER", "master")
    directory = Path(raw)
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{worker}.jsonl"


def _write_event(item, event: str) -> None:
    path = _timing_file()
    if path is None:
        return
    worker = os.environ.get("PYTEST_XDIST_WORKER", "master")
    record = {
        "event": event,
        "nodeid": item.nodeid,
        "worker": worker,
        "epoch": time.time(),
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\\n")


def pytest_runtest_setup(item) -> None:
    _write_event(item, "start")


def pytest_runtest_teardown(item, nextitem) -> None:
    _write_event(item, "finish")
'''


SETUP_CONFTEST = '''"""Expensive session fixture for the setup-heavy shape."""
from __future__ import annotations

import os
import time

import pytest


@pytest.fixture(scope="session")
def expensive_schema() -> str:
    time.sleep(float(os.environ.get("PYTEST_LAB_SETUP_DELAY", "0.70")))
    return "schema-v1"
'''


SHARED_PORT_TEST = '''from __future__ import annotations

import socket
import time

import pytest


@pytest.fixture(scope="session")
def fixed_port() -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 27654))
    sock.listen(1)
    time.sleep(1.5)
    yield sock
    sock.close()


@pytest.mark.parametrize("case", range(4))
def test_shared_fixed_port(fixed_port: socket.socket, case: int) -> None:
    assert fixed_port.getsockname()[1] == 27654
'''


SAFE_PORT_TEST = '''from __future__ import annotations

import socket
import time

import pytest


@pytest.fixture(scope="session")
def ephemeral_port() -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    time.sleep(1.5)
    yield sock
    sock.close()


@pytest.mark.parametrize("case", range(4))
def test_ephemeral_port_per_worker(ephemeral_port: socket.socket, case: int) -> None:
    assert ephemeral_port.getsockname()[1] > 0
'''


SHARED_DB_TEST = '''from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import pytest

DB_PATH = Path(__file__).resolve().parent / "shared-suite.sqlite3"


@pytest.fixture(scope="session")
def shared_database() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, worker TEXT NOT NULL)")
    connection.commit()
    time.sleep(1.5)
    yield connection
    connection.close()


@pytest.mark.parametrize("case", range(4))
def test_shared_database_file(shared_database: sqlite3.Connection, case: int) -> None:
    shared_database.execute("INSERT INTO orders (worker) VALUES (?)", (str(case),))
    shared_database.commit()
    assert shared_database.execute("SELECT COUNT(*) FROM orders").fetchone()[0] >= 1
'''


SAFE_DB_TEST = '''from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def testrun_id(testrun_uid: str) -> str:
    return os.environ.get("PYTEST_TESTRUN_ID", testrun_uid)


@pytest.fixture(scope="session")
def worker_database(tmp_path_factory, worker_id: str, testrun_id: str) -> sqlite3.Connection:
    path = tmp_path_factory.getbasetemp() / f"app-{testrun_id}-{worker_id}.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, worker TEXT NOT NULL)")
    connection.commit()
    time.sleep(1.5)
    yield connection
    connection.close()


@pytest.mark.parametrize("case", range(4))
def test_worker_database_file(worker_database: sqlite3.Connection, worker_id: str, case: int) -> None:
    worker_database.execute("INSERT INTO orders (worker) VALUES (?)", (worker_id,))
    worker_database.commit()
    assert worker_database.execute("SELECT COUNT(*) FROM orders").fetchone()[0] >= 1
'''


SHARED_FILE_TEST = '''from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

LOCK_PATH = Path(__file__).resolve().parent / "shared-worker.lock"


@pytest.fixture(scope="session")
def shared_lock_file():
    fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, b"locked")
    time.sleep(1.5)
    yield LOCK_PATH
    os.close(fd)
    LOCK_PATH.unlink(missing_ok=True)


@pytest.mark.parametrize("case", range(4))
def test_shared_lock_file(shared_lock_file: Path, case: int) -> None:
    assert shared_lock_file.name == "shared-worker.lock"
'''


SAFE_FILE_TEST = '''from __future__ import annotations

import os
import time
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def testrun_id(testrun_uid: str) -> str:
    return os.environ.get("PYTEST_TESTRUN_ID", testrun_uid)


@pytest.fixture(scope="session")
def worker_lock_file(tmp_path_factory, worker_id: str, testrun_id: str) -> Path:
    path = tmp_path_factory.getbasetemp() / f"worker-port-{testrun_id}-{worker_id}.lock"
    path.write_text(worker_id, encoding="utf-8")
    time.sleep(1.5)
    return path


@pytest.mark.parametrize("case", range(4))
def test_worker_lock_file(worker_lock_file: Path, worker_id: str, case: int) -> None:
    assert worker_lock_file.read_text(encoding="utf-8") == worker_id
'''


def _case_lines(spec: ShapeSpec, shape: str, file_index: int) -> list[str]:
    lines: list[str] = []
    for case_index in range(spec.cases_per_file):
        global_index = file_index * spec.cases_per_file + case_index
        slow = global_index / spec.test_count >= spec.fast_share
        mark = ", marks=pytest.mark.slow" if slow else ", marks=pytest.mark.fast"
        ident = f"{shape[:1]}{file_index:02d}-{case_index:02d}"
        if shape == "unit":
            args = f"{global_index}, {spec.iterations + (global_index % 5) * 700}"
        else:
            delay = spec.slow_delay if slow else spec.fast_delay
            args = f"{global_index}, {delay:.3f}"
        lines.append(f'    pytest.param({args}{mark}, id="{ident}"),')
    return lines


def _write_unit_file(path: Path, spec: ShapeSpec, file_index: int) -> None:
    cases = "\n".join(_case_lines(spec, "unit", file_index))
    path.write_text(
        f'''from __future__ import annotations

import pytest

from suitepkg import unit_work

CASES = [
{cases}
]


@pytest.mark.parametrize("seed,iterations", CASES)
def test_unit_work(seed: int, iterations: int) -> None:
    assert unit_work(seed, iterations) >= 0
''',
        encoding="utf-8",
    )


def _write_io_file(path: Path, spec: ShapeSpec, file_index: int) -> None:
    cases = "\n".join(_case_lines(spec, "io", file_index))
    path.write_text(
        f'''from __future__ import annotations

import pytest

from suitepkg import io_work

CASES = [
{cases}
]


@pytest.mark.parametrize("seed,delay_seconds", CASES)
def test_io_work(seed: int, delay_seconds: float, tmp_path) -> None:
    digest = io_work(tmp_path, seed, delay_seconds)
    assert len(digest) == 64
''',
        encoding="utf-8",
    )


def _write_setup_file(path: Path, spec: ShapeSpec, file_index: int) -> None:
    cases = "\n".join(_case_lines(spec, "setup-heavy", file_index))
    path.write_text(
        f'''from __future__ import annotations

import pytest

from suitepkg import setup_work

CASES = [
{cases}
]


@pytest.mark.parametrize("seed,delay_seconds", CASES)
def test_setup_dependent_work(seed: int, delay_seconds: float, expensive_schema: str) -> None:
    assert expensive_schema == "schema-v1"
    assert setup_work(seed, delay_seconds) >= 0
''',
        encoding="utf-8",
    )


def generate_suite(root: Path) -> dict[str, dict[str, int | float]]:
    """Write the generated suite tree and return its stable manifest."""
    generated = root / "generated"
    if generated.exists():
        shutil.rmtree(generated)
    generated.mkdir(parents=True)

    (generated / "conftest.py").write_text(TIMING_CONFTEST, encoding="utf-8")

    manifest: dict[str, dict[str, int | float]] = {}
    for shape, spec in SHAPE_SPECS.items():
        shape_dir = generated / shape
        shape_dir.mkdir()
        for file_index in range(spec.files):
            target = shape_dir / f"test_{shape.replace('-', '_')}_{file_index:02d}.py"
            if shape == "unit":
                _write_unit_file(target, spec, file_index)
            elif shape == "io":
                _write_io_file(target, spec, file_index)
            else:
                _write_setup_file(target, spec, file_index)
        if shape == "setup-heavy":
            (shape_dir / "conftest.py").write_text(SETUP_CONFTEST, encoding="utf-8")
        manifest[shape] = {
            "files": spec.files,
            "cases_per_file": spec.cases_per_file,
            "test_count": spec.test_count,
            "fast_share": spec.fast_share,
            "fast_delay": spec.fast_delay,
            "slow_delay": spec.slow_delay,
            "iterations": spec.iterations,
            "session_setup_seconds": spec.session_setup_seconds,
        }

    collision = generated / "collision"
    for mode in ("shared", "safe"):
        (collision / mode).mkdir(parents=True)
    (collision / "shared" / "test_port_collision.py").write_text(SHARED_PORT_TEST, encoding="utf-8")
    (collision / "shared" / "test_db_collision.py").write_text(SHARED_DB_TEST, encoding="utf-8")
    (collision / "shared" / "test_file_collision.py").write_text(SHARED_FILE_TEST, encoding="utf-8")
    (collision / "safe" / "test_port_safe.py").write_text(SAFE_PORT_TEST, encoding="utf-8")
    (collision / "safe" / "test_db_safe.py").write_text(SAFE_DB_TEST, encoding="utf-8")
    (collision / "safe" / "test_file_safe.py").write_text(SAFE_FILE_TEST, encoding="utf-8")

    (root / "data").mkdir(exist_ok=True)
    (root / "data" / "suite-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    manifest = generate_suite(root)
    print(json.dumps({shape: values["test_count"] for shape, values in manifest.items()}, sort_keys=True))


if __name__ == "__main__":
    main()
