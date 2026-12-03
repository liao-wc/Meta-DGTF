"""Worker lifecycle audit and status."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def _dir(root):
    p = Path(root) / "runs" / "v2main"
    p.mkdir(parents=True, exist_ok=True)
    return p


def log(root, action, **fields):
    try:
        rec = {"at": time.time(), "action": str(action), "pid": os.getpid()}
        rec.update(fields)
        p = _dir(root) / "worker_events.jsonl"
        try:
            if p.is_file() and p.stat().st_size > 2_000_000:
                p.replace(p.with_suffix(".1.jsonl"))
        except Exception:
            pass
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def tail(root, limit=80):
    p = _dir(root) / "worker_events.jsonl"
    if not p.is_file():
        return []
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []
    out = []
    for line in lines[-max(1, int(limit or 80)):]:
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def _alive(pid):
    try:
        pid = int(pid or 0)
        if pid <= 0:
            return False
        if os.name == "nt":
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(
                h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return code.value == 259
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def workers_status(root):
    root = Path(root)
    rows = []
    for slot in range(0, 3):
        name = "mission_worker.pid" if slot == 0 else ("mission_worker.%d.pid" % slot)
        p = root / "dgtf_memory" / name
        pid = 0
        try:
            pid = int(p.read_text(encoding="utf-8").strip() or 0)
        except Exception:
            pid = 0
        rows.append({"kind": "mission", "slot": slot, "pid": pid,
                     "alive": _alive(pid)})
    qp = root / "dgtf_memory" / "super_agent_worker.pid"
    qpid = 0
    try:
        qpid = int(qp.read_text(encoding="utf-8").strip() or 0)
    except Exception:
        qpid = 0
    rows.append({"kind": "queue", "slot": 0, "pid": qpid,
                 "alive": _alive(qpid)})
    return {"ok": True, "workers": rows,
            "events": tail(root, 30)}


def cleanup_stale(root):
    root = Path(root)
    cleaned = []
    for slot in range(0, 3):
        name = "mission_worker.pid" if slot == 0 else ("mission_worker.%d.pid" % slot)
        p = root / "dgtf_memory" / name
        try:
            if p.is_file():
                pid = int(p.read_text(encoding="utf-8").strip() or 0)
                if not _alive(pid):
                    p.unlink()
                    cleaned.append(name)
        except Exception:
            pass
    qp = root / "dgtf_memory" / "super_agent_worker.pid"
    try:
        if qp.is_file():
            pid = int(qp.read_text(encoding="utf-8").strip() or 0)
            if not _alive(pid):
                qp.unlink()
                cleaned.append("super_agent_worker.pid")
    except Exception:
        pass
    return {"ok": True, "cleaned": cleaned}
