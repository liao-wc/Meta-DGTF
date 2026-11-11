"""Async DGTF production-engine jobs."""
from __future__ import annotations

import json
import subprocess
import sys
import time
import uuid
from pathlib import Path


def _dir(root):
    p = Path(root) / "runs" / "v2main" / "dgtf_jobs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def submit(root, task, max_tokens=90000):
    text = str(task or "").strip()
    if not text:
        raise ValueError("task_required")
    root = Path(root)
    d = _dir(root)
    jid = "dgtf-" + uuid.uuid4().hex[:10]
    meta = {"id": jid, "task": text[:8000], "status": "running",
            "started": time.time(), "finished": 0, "rc": None,
            "artifact": "", "output_tail": "", "max_tokens": int(max_tokens or 90000)}
    (d / (jid + ".json")).write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
    runner = Path(__file__).resolve().parent / "dgtf_job_runner.py"
    log = open(d / (jid + ".log"), "ab")
    kw = {}
    if sys.platform.startswith("win"):
        kw["creationflags"] = 0x00000008  # DETACHED_PROCESS
    subprocess.Popen([sys.executable, str(runner), "--root", str(root),
                      "--job-dir", str(d), "--job-id", jid,
                      "--task", text, "--max-tokens", str(int(max_tokens or 90000))],
                     cwd=str(root), stdout=log, stderr=subprocess.STDOUT, **kw)
    return {"ok": True, "job_id": jid, "status": "running"}


def status(root, job_id):
    jid = str(job_id or "")
    p = _dir(root) / (jid + ".json")
    if not p.is_file():
        return {"ok": False, "error": "job_not_found"}
    try:
        meta = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "job": meta}


def list_jobs(root, limit=20):
    d = _dir(root)
    rows = []
    for p in sorted(d.glob("*.json"), key=lambda x: x.stat().st_mtime,
                    reverse=True)[:max(1, int(limit or 20))]:
        try:
            rows.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    return rows
