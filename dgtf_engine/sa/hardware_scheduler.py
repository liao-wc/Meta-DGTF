# -*- coding: utf-8 -*-
"""Hardware-aware local compute scheduler.

Measures how many local workers this machine can sustain, runs a real
CPU-bound benchmark serially vs in parallel, and records the result. This is
the "use hardware to strengthen the body" loop: measure -> choose -> use ->
measure again.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "dgtf_memory" / "self" / "compute_state.json"
INTERVAL = 3600.0


def _sha_work(rounds: int) -> int:
    h = hashlib.sha256
    n = 0
    for _ in range(int(rounds)):
        h(b"meta-dgtf-body").hexdigest()
        n += 1
    return n


def choose_workers() -> dict:
    try:
        import psutil
        cpu = psutil.cpu_count(logical=True) or 4
        load = float(psutil.cpu_percent(interval=0.15))
        mem = psutil.virtual_memory()
        body = {}
        try:
            body = json.loads((ROOT / "dgtf_memory" / "self" / "body_profile.json")
                              .read_text(encoding="utf-8"))
        except Exception:
            pass
        suggested = int(body.get("recommended_workers") or max(2, cpu // 2))
        if load > 90:
            suggested = max(1, suggested - 2)
        elif load > 60:
            suggested = max(1, suggested - 1)
        if mem.available / (1024 ** 3) < 2.0:
            suggested = 1
        return {"ok": True, "workers": max(1, min(8, suggested)),
                "cpu_logical": cpu, "load_percent": load,
                "memory_available_gb": round(mem.available / (1024 ** 3), 2),
                "source": "body_profile"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "workers": 2, "error": str(exc)[:200]}


def benchmark(tasks: int = 8, rounds: int = 120000) -> dict:
    w = choose_workers()
    workers = int(w.get("workers") or 2)
    t0 = time.time()
    serial = [_sha_work(rounds) for _ in range(tasks)]
    serial_s = time.time() - t0
    t1 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        parallel = list(ex.map(_sha_work, [rounds] * tasks))
    parallel_s = time.time() - t1
    speedup = serial_s / parallel_s if parallel_s > 0 else 0
    out = {"ok": all(x == rounds for x in serial) and len(parallel) == tasks,
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "workers": workers, "tasks": tasks, "rounds": rounds,
           "serial_s": round(serial_s, 3), "parallel_s": round(parallel_s, 3),
           "speedup": round(speedup, 2), "choose": w}
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        from dgtf_engine.sa import learning_agenda as la
        n = la.record_facts("compute", {
            "workers": workers, "speedup": round(speedup, 2),
            "serial_s": round(serial_s, 3), "parallel_s": round(parallel_s, 3)},
            evidence=["hardware_scheduler.benchmark"])
        out["facts_recorded"] = n
    except Exception:
        pass
    try:
        from dgtf_super_agent.src import self_kernel
        self_kernel.append_journal({"type": "compute_benchmark",
                                    "workers": workers, "speedup": round(speedup, 2),
                                    "serial_s": round(serial_s, 3),
                                    "parallel_s": round(parallel_s, 3)})
    except Exception:
        pass
    return out


def tick(force: bool = False) -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    if not force and d.get("_at_epoch") and time.time() - float(d["_at_epoch"]) < INTERVAL:
        return {"ok": True, "skipped": "not_due", "last": d}
    b = benchmark()
    b["_at_epoch"] = time.time()
    STATE_PATH.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    return b


def status() -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    return {"ok": True, "last": d, "choose": choose_workers()}


__all__ = ["choose_workers", "benchmark", "tick", "status"]
