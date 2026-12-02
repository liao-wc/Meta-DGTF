# -*- coding: utf-8 -*-
"""Local model resource guard: CPU affinity / priority isolate + restore.

Modes:
  status
  isolate [--eval-pid PID]
  restore
State: dgtf_memory/resource_guard_state.json
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "dgtf_memory" / "resource_guard_state.json"


def _procs():
    out = {"llama35b": [], "model4b": [], "engine05b": [], "bge": [],
           "app": [], "ollama": []}
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        let = " ".join(p.info.get("cmdline") or []).lower()
        nm = (p.info.get("name") or "").lower()
        if "qwen3.6-35b-a3b" in let or "--port 8080" in let:
            out["llama35b"].append(p)
        if "forge.proxy" in let:
            out["model4b"].append(p)
        if "ollama" in nm or "ollama serve" in let:
            out["ollama"].append(p)
        if "dgtf_local_llm" in let and "service.py" in let:
            out["engine05b"].append(p)
        if "rag_embed_service" in let:
            out["bge"].append(p)
        if "dgtf_app" in let and "server.py" in let:
            out["app"].append(p)
    return out


def _snap(procs):
    rows = []
    for key, ps in procs.items():
        for p in ps:
            try:
                rows.append({"key": key, "pid": p.pid,
                             "affinity": p.cpu_affinity(),
                             "nice": p.nice()})
            except Exception:
                pass
    return rows


def _set(procs, key, cpus, nice=None):
    n = 0
    for p in procs.get(key, []):
        try:
            if cpus:
                p.cpu_affinity(cpus)
            if nice is not None:
                p.nice(nice)
            n += 1
        except Exception as exc:
            print("warn", key, p.pid, type(exc).__name__, str(exc)[:80])
    return n


def isolate(eval_pid: int = 0):
    procs = _procs()
    rows = _snap(procs)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"ts": time.time(), "rows": rows},
                                ensure_ascii=False, indent=1), encoding="utf-8")
    n = int(psutil.cpu_count(logical=True) or 8)
    if n >= 12:
        _set(procs, "llama35b", [0, 1, 2, 3],
             psutil.BELOW_NORMAL_PRIORITY_CLASS)
        _set(procs, "model4b", [4, 5], psutil.BELOW_NORMAL_PRIORITY_CLASS)
        _set(procs, "ollama", [4, 5], psutil.BELOW_NORMAL_PRIORITY_CLASS)
        _set(procs, "engine05b", [6, 7])
        _set(procs, "bge", [8])
        app_cores = list(range(9, n))
        _set(procs, "app", app_cores, psutil.NORMAL_PRIORITY_CLASS)
        if eval_pid:
            try:
                p = psutil.Process(eval_pid)
                p.cpu_affinity(app_cores)
                p.nice(psutil.ABOVE_NORMAL_PRIORITY_CLASS)
            except Exception as exc:
                print("warn eval", type(exc).__name__, str(exc)[:80])
    print(json.dumps({"ok": True, "mode": "isolate", "cpus": n,
                      "saved": len(rows), "state": str(STATE)},
                     ensure_ascii=False))


def restore():
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        print(json.dumps({"ok": True, "mode": "restore", "note": "no state"}))
        return
    n = 0
    for r in d.get("rows") or []:
        try:
            p = psutil.Process(int(r["pid"]))
            if r.get("affinity"):
                p.cpu_affinity(r["affinity"])
            if r.get("nice") is not None:
                p.nice(r["nice"])
            n += 1
        except Exception:
            pass
    try:
        STATE.unlink()
    except Exception:
        pass
    print(json.dumps({"ok": True, "mode": "restore", "restored": n},
                     ensure_ascii=False))


def status():
    procs = _procs()
    rows = []
    for key, ps in procs.items():
        for p in ps:
            try:
                rows.append({"key": key, "pid": p.pid,
                             "affinity": p.cpu_affinity(),
                             "nice": p.nice(),
                             "cpu": p.cpu_percent(interval=0)})
            except Exception:
                pass
    print(json.dumps({"ok": True, "cpus": psutil.cpu_count(logical=True),
                      "procs": rows}, ensure_ascii=False, indent=1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    si = sub.add_parser("isolate")
    si.add_argument("--eval-pid", type=int, default=0)
    sub.add_parser("restore")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.mode == "isolate":
        isolate(a.eval_pid)
    elif a.mode == "restore":
        restore()
    else:
        status()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
