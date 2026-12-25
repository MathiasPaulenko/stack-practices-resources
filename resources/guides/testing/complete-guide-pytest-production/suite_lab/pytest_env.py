"""Shared pytest subprocess environment for reproducible measurements."""
from __future__ import annotations

import os

PLUGIN_ARGS = ["-p", "xdist", "-p", "pytest_cov"]


def isolated_pytest_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return env
