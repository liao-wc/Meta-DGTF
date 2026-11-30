# -*- coding: utf-8 -*-
"""SA hybrid scheduler: serial / parallel / serial-parallel staged execution.

The scheduler is deliberately conservative:
- explicit serial tasks run alone in order;
- explicit parallel tasks share a bounded worker pool;
- automatic mode groups consecutive tasks by their parallel flag, so a
  mixed workload runs as serial -> parallel -> serial stages and still returns
  results in the original order.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Iterable


def run_staged(tasks: Iterable[dict], fn: Callable[[dict], dict],
               max_parallel: int = 4) -> list:
    """Run tasks by staged parallelism and preserve input order."""
    items = list(tasks or [])
    if not items:
        return []
    try:
        max_parallel = max(1, min(16, int(max_parallel or 4)))
    except (TypeError, ValueError):
        max_parallel = 4
    results = [None] * len(items)
    i = 0
    while i < len(items):
        par = bool(items[i].get('parallel'))
        j = i + 1
        while j < len(items) and bool(items[j].get('parallel')) == par:
            j += 1
        block = list(range(i, j))
        if par and len(block) > 1:
            workers = min(max_parallel, len(block))
            with ThreadPoolExecutor(max_workers=workers,
                                    thread_name_prefix='sa-par') as ex:
                futs = [(idx, ex.submit(fn, items[idx])) for idx in block]
                for idx, fut in futs:
                    try:
                        results[idx] = fut.result()
                    except Exception as exc:  # noqa: BLE001
                        results[idx] = {'ok': False,
                                        'error': '%s: %s' % (
                                            type(exc).__name__, str(exc)[:300]),
                                        'note': 'parallel_step_error'}
        else:
            for idx in block:
                try:
                    results[idx] = fn(items[idx])
                except Exception as exc:  # noqa: BLE001
                    results[idx] = {'ok': False,
                                    'error': '%s: %s' % (
                                        type(exc).__name__, str(exc)[:300]),
                                    'note': 'serial_step_error'}
        i = j
    return results


def describe(tasks: Iterable[dict]) -> dict:
    items = list(tasks or [])
    stages = []
    i = 0
    while i < len(items):
        par = bool(items[i].get('parallel'))
        j = i + 1
        while j < len(items) and bool(items[j].get('parallel')) == par:
            j += 1
        stages.append({'mode': 'parallel' if par and j - i > 1 else 'serial',
                       'count': j - i})
        i = j
    return {'tasks': len(items), 'stages': stages,
            'schema': 'dgtf.sa.hybrid_exec.v1'}


__all__ = ['run_staged', 'describe']