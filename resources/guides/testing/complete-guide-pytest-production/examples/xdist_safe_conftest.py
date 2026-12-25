"""Compact xdist-safe fixture namespace for suites that touch shared resources."""
from __future__ import annotations

import os
import socket
from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def testrun_id(testrun_uid: str) -> str:
    return os.environ.get("PYTEST_TESTRUN_ID", testrun_uid)


@pytest.fixture(scope="session")
def worker_namespace(testrun_id: str, worker_id: str) -> str:
    return f"{testrun_id}-{worker_id}"


@pytest.fixture(scope="session")
def worker_database_path(tmp_path_factory, worker_namespace: str) -> Path:
    return tmp_path_factory.getbasetemp() / f"app-{worker_namespace}.sqlite3"


@pytest.fixture
def ephemeral_tcp_listener() -> Iterator[socket.socket]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        yield sock
