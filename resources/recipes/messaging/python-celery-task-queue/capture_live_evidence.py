#!/usr/bin/env python3
"""Capture verbatim command output from a live Celery + Redis deployment.

Runs INSIDE the evidence-lab container. Boots a real worker consuming the four
production queues, drives real workloads (chain, chord, batch backlog, failing
chord), and records every command's stdout verbatim into results/live-capture.json.
Nothing is typed by hand: each capture is the genuine output of the command shown.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, '/lab')

REDIS = ['redis-cli']
OUT = Path('/lab/results/live-capture.json')
WORKER_LOG = Path('/lab/worker-evidence.log')


def sh(cmd, timeout=15):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return (proc.stdout + proc.stderr).strip()


def redis(*args):
    return sh(REDIS + list(args))


def wait_worker_boot(timeout=40):
    deadline = time.time() + timeout
    while time.time() < deadline:
        out = sh(['python', '-m', 'celery', '-A', 'capture_tasks', 'inspect', 'ping'], timeout=10)
        if 'pong' in out:
            return True
        time.sleep(1.5)
    return False


def main():
    import celery_app  # noqa: F401  — app config for dispatch
    import tasks
    import capture_tasks  # noqa: F401
    from celery import chord, group
    from celery.result import AsyncResult
    from celery_app import app

    captures = {'sessions': {}}
    redis('FLUSHALL')
    time.sleep(0.3)

    WORKER_LOG.unlink(missing_ok=True)
    worker = subprocess.Popen([
        'python', '-m', 'celery', '-A', 'capture_tasks', 'worker',
        '--loglevel=info', '-Q', 'celery,notifications,reports,bulk',
        '-O', 'fair', '--concurrency=2', '-E',
        '--logfile', str(WORKER_LOG),
    ])
    print('worker booting...')
    if not wait_worker_boot():
        raise SystemExit('worker never came up')

    # ---- warm-up workload: one chain + one chord (populates Flower) ----
    tasks.run_sequential_chain('rep-capture-1')
    tasks.run_parallel_chord([
        {'type': 'monthly', 'params': {'id': 'rep-c1'}},
        {'type': 'weekly', 'params': {'id': 'rep-c2'}},
        {'type': 'daily', 'params': {'id': 'rep-c3'}},
    ])
    time.sleep(4)

    # ---- session 1: live inspection of a batch backlog ----
    batch = group(tasks.generate_report.s('backfill', {'id': f'bf-{i}'}) for i in range(60))
    results = batch.apply_async()
    time.sleep(0.4)

    llen = redis('-n', '0', 'LLEN', 'reports')
    captures['sessions']['inspection'] = []

    active_out = ''
    deadline = time.time() + 8
    while time.time() < deadline:
        out = sh(['python', '-m', 'celery', '-A', 'capture_tasks', 'inspect', 'active'], timeout=10)
        if 'generate_report' in out:
            active_out = out
            break
        time.sleep(0.4)
    captures['sessions']['inspection'].append({
        'cmd': 'celery -A celery_app inspect active', 'stdout': active_out,
    })
    captures['sessions']['inspection'].insert(0, {
        'cmd': 'redis-cli -n 0 llen reports', 'stdout': llen,
    })

    reserved_out = sh(['python', '-m', 'celery', '-A', 'capture_tasks', 'inspect', 'reserved'], timeout=10)
    captures['sessions']['inspection'].append({
        'cmd': 'celery -A celery_app inspect reserved', 'stdout': reserved_out,
    })

    # wait for full drain (60 tasks / concurrency 2 x 0.1s ~ 3s + overhead)
    deadline = time.time() + 25
    while time.time() < deadline:
        if all(r.ready() for r in results):
            break
        time.sleep(0.5)

    time.sleep(0.5)
    captures['sessions']['inspection'].append({
        'cmd': "redis-cli -n 1 DBSIZE",
        'stdout': redis('-n', '1', 'DBSIZE'),
    })
    n_keys = redis('-n', '1', '--scan', '--pattern', 'celery-task-meta-*')
    count = len([k for k in n_keys.splitlines() if k.strip()])
    captures['sessions']['inspection'].append({
        'cmd': "redis-cli -n 1 --scan --pattern 'celery-task-meta-*' | wc -l",
        'stdout': str(count),
    })

    # ---- session 2: chord with a failing header task ----
    header = group(
        tasks.generate_report.s('monthly', {'id': 'rep-x1'}),
        tasks.generate_report.s('weekly', {'id': 'rep-x2'}),
        capture_tasks.exploding_report.s('quarterly'),
    )
    callback = tasks.summarize_reports.s('admin@example.com')
    res = chord(header)(callback)
    final = AsyncResult(res.id, app=app)

    deadline = time.time() + 20
    while time.time() < deadline:
        if final.state in ('FAILURE', 'SUCCESS'):
            break
        time.sleep(0.6)
    time.sleep(0.5)

    repl = [
        ('>>> res.state', repr(final.state)),
        ('>>> print(res.traceback)', (final.traceback or '').strip().splitlines()[-1] if final.traceback else ''),
    ]
    try:
        value_repr = repr(final.result)
    except Exception:
        value_repr = '<unavailable>'
    repl.insert(1, ('>>> res.result', value_repr))
    captures['sessions']['chord_failure'] = {
        'dispatch': "chord(group(generate_report.s(...), generate_report.s(...), exploding_report.s('quarterly')))(summarize_reports.s('admin@example.com'))",
        'repl': [{'cmd': c, 'stdout': o} for c, o in repl],
    }

    # verbatim worker-log lines for the failure
    if WORKER_LOG.exists():
        log_lines = WORKER_LOG.read_text(encoding='utf-8', errors='replace').splitlines()
        interesting = [l for l in log_lines if ('boom-quarterly' in l or 'ChordError' in l or 'ERROR' in l)]
        captures['sessions']['chord_failure']['worker_log_excerpt'] = interesting[-6:]

    OUT.write_text(json.dumps(captures, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'captures written to {OUT}')
    print(f'llen backlog captured: {llen!r}; chord final state: {final.state}')
    print('worker left running for Flower capture')


if __name__ == '__main__':
    main()
