from __future__ import annotations

import os
import threading
from pathlib import Path

from lab_common import append_jsonl, isoformat, utcnow


def write_tick(output_path: str, label: str = "tick", role: str = "job") -> None:
    append_jsonl(
        Path(output_path),
        {
            "record_type": "job_execution",
            "role": role,
            "label": label,
            "observed_at": isoformat(utcnow()),
            "pid": os.getpid(),
            "thread_id": threading.get_ident(),
        },
    )
