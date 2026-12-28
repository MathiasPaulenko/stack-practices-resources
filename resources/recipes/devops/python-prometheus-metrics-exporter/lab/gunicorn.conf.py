"""Gunicorn config for the multiproc lab.

`child_exit` is the piece everyone forgets: without it, dead workers leave
their *.db files in PROMETHEUS_MULTIPROC_DIR and their last gauge values keep
being exported forever — 'live*' modes ignore them, plain modes don't.
"""

from prometheus_client import multiprocess

workers = 3


def child_exit(server, worker):
    multiprocess.mark_process_dead(worker.pid)
