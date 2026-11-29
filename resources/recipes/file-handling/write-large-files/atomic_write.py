"""Atomic file writes and streaming CSV export (Python, stdlib only).

Run: python atomic_write.py
Writes a demo CSV via the temp+rename pattern.
"""
import csv
import os
import tempfile
from pathlib import Path
from typing import Iterable


def atomic_write_lines(path: str | Path, lines: Iterable[str],
                       encoding: str = 'utf-8',
                       buffer_size: int = 8192) -> None:
    """Write lines atomically: write to temp file, then rename."""
    path = Path(path)
    tmp_fd, tmp_path = tempfile.mkstemp(
        dir=path.parent, suffix='.tmp', prefix=path.name
    )
    try:
        with os.fdopen(tmp_fd, 'w', encoding=encoding, buffering=buffer_size) as f:
            for line in lines:
                f.write(line)
                f.write('\n')
        os.replace(tmp_path, path)  # Atomic on POSIX and Windows
    except Exception:
        os.unlink(tmp_path)
        raise


def write_csv_streaming(path: str | Path, rows: Iterable[dict],
                        headers: list[str],
                        chunk_size: int = 10000) -> None:
    """Stream large CSV exports without loading all rows into memory."""
    path = Path(path)
    tmp_fd, tmp_path = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    try:
        with os.fdopen(tmp_fd, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            count = 0
            for row in rows:
                writer.writerow(row)
                count += 1
                if count % chunk_size == 0:
                    f.flush()
        os.replace(tmp_path, path)
        print(f"Wrote {count} rows to {path}")
    except Exception:
        os.unlink(tmp_path)
        raise


if __name__ == '__main__':
    rows = ({'id': i, 'name': f'user{i}'} for i in range(100_000))
    write_csv_streaming('/tmp/users.csv', rows, ['id', 'name'])
