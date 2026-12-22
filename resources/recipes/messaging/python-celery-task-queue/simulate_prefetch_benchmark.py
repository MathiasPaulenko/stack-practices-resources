#!/usr/bin/env python3
"""
simulate_prefetch_benchmark.py — Discrete-event queue benchmark comparing
worker starvation under worker_prefetch_multiplier=4 (default) vs
worker_prefetch_multiplier=1 (-O fair).
"""
import heapq


def run_benchmark(multiplier: int, tasks: list, concurrency: int = 2) -> dict:
    queue = list(tasks)
    worker_buffers = [[] for _ in range(concurrency)]
    task_wait_times = {}

    # Prefetch initial tasks
    for w in range(concurrency):
        while len(worker_buffers[w]) < multiplier and queue:
            worker_buffers[w].append(queue.pop(0))

    events = []
    for w in range(concurrency):
        if worker_buffers[w]:
            task = worker_buffers[w].pop(0)
            task_wait_times[task[0]] = 0.0
            heapq.heappush(events, (task[1], w, task[0], task[1], 0.0))

    current_time = 0.0
    while events:
        finish_time, w, tid, dur, start_time = heapq.heappop(events)
        current_time = finish_time

        while len(worker_buffers[w]) < multiplier and queue:
            worker_buffers[w].append(queue.pop(0))

        if worker_buffers[w]:
            next_task = worker_buffers[w].pop(0)
            task_wait_times[next_task[0]] = current_time
            heapq.heappush(events, (current_time + next_task[1], w, next_task[0], next_task[1], current_time))
        elif queue:
            next_task = queue.pop(0)
            task_wait_times[next_task[0]] = current_time
            heapq.heappush(events, (current_time + next_task[1], w, next_task[0], next_task[1], current_time))

    short_waits = [task_wait_times[tid] for tid, dur in tasks if tid.startswith('S')]
    short_waits.sort()

    return {
        'total_drain_time': round(current_time, 2),
        'short_p50_wait': round(short_waits[len(short_waits) // 2], 2),
        'short_max_wait': round(max(short_waits), 2),
        'short_avg_wait': round(sum(short_waits) / len(short_waits), 2),
    }


def main():
    # 4 long CPU/IO tasks (2.0s each) and 16 short tasks (0.05s each)
    tasks = [
        ('L1', 2.0), ('S1', 0.05), ('S2', 0.05), ('S3', 0.05),
        ('L2', 2.0), ('S4', 0.05), ('S5', 0.05), ('S6', 0.05),
        ('L3', 2.0), ('S7', 0.05), ('S8', 0.05), ('S9', 0.05),
        ('L4', 2.0), ('S10', 0.05), ('S11', 0.05), ('S12', 0.05),
        ('S13', 0.05), ('S14', 0.05), ('S15', 0.05), ('S16', 0.05)
    ]

    res_default = run_benchmark(multiplier=4, tasks=tasks, concurrency=2)
    res_optimized = run_benchmark(multiplier=1, tasks=tasks, concurrency=2)

    print("=== Celery Prefetch Starvation Benchmark ===")
    print(f"Workload: 4 long tasks (2.0s) + 16 short tasks (0.05s), 2 workers\n")
    print(f"Default (prefetch=4):")
    print(f"  - Total drain time:   {res_default['total_drain_time']}s")
    print(f"  - Short task p50 wait: {res_default['short_p50_wait']}s")
    print(f"  - Short task max wait: {res_default['short_max_wait']}s")
    print(f"Optimized (prefetch=1, -O fair):")
    print(f"  - Total drain time:   {res_optimized['total_drain_time']}s")
    print(f"  - Short task p50 wait: {res_optimized['short_p50_wait']}s")
    print(f"  - Short task max wait: {res_optimized['short_max_wait']}s")


if __name__ == '__main__':
    main()
