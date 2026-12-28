"""Isolated Super Agent subprocess worker (no DSH model dependency)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path


def _root(root="."):
    return Path(root).resolve()


def runner_path(root="."):
    """隔离 worker 的引擎入口（SA V0.15.4：迁到 dgtf_engine/sa/）。"""
    return _root(root) / "dgtf_engine" / "sa" / "autonomous_runner.py"


def archive_root(root="."):
    p = _root(root) / "dgtf_memory" / "dsh_isolated_sessions"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _load_env():
    try:
        sys.path.insert(0, str(_root() / "dgtf_app"))
        from agent_console import _load_v2main_env
        _load_v2main_env()
    except Exception:
        pass


def run_isolated(task, root=".", timeout=180, permission="read-only",
                 session_id=""):
    root = _root(root)
    text = str(task or "").strip()
    if not text:
        raise ValueError("task_required")
    _load_env()
    sid = "iso-" + (session_id or uuid.uuid4().hex[:12])
    d = archive_root(root) / sid
    d.mkdir(parents=True, exist_ok=True)
    runner = runner_path(root)
    cmd = [sys.executable, str(runner), "--task", text[:4000],
           "--backend", "dgtf_super_agent", "--permission", str(permission),
           "--session-id", sid, "--outer-rounds", "0",
           "--layer-spiral-rounds", "0", "--layer-retrieval", "auto",
           "--advanced-auto", "--dgtf-engine-bridge", "--all-on-profile",
           "--long-term-memory", "--self-feedback", "--answer-llm",
           "--autonomy-enabled", "--auto-max-rounds", "4",
           "--retrieval-items", "3", "--max-wall", str(max(30, timeout - 15))]
    try:
        from dgtf_app import llm_credentials as _lc
        _lc.apply_env()
        _key = _lc.api_key()
        _base = _lc.base_url()
        _model = _lc.model()
    except Exception:
        _key, _base, _model = os.getenv("DEEPSEEK_API_KEY", ""), "", ""
        try:
            from dgtf_app import local_only as _lo
            if _lo.enabled():
                _base = _lo.local_base()
                _model = _lo.local_model()
        except Exception:  # noqa: BLE001
            pass
        _base = _base or "https://api.deepseek.com/v1"
        _model = _model or "deepseek-chat"
    if _key:
        cmd += ["--remote-enabled", "--remote-key-env", "Super_Agent_API_KEY",
                "--remote-base-url", _base,
                "--remote-model", _model]
    t0 = time.time()
    events = []
    answer = ""
    status = "error"
    err = ""
    try:
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=max(20, timeout))
        out = proc.stdout or ""
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            events.append(ev)
            if ev.get("type") == "final":
                answer = str(ev.get("text") or "")
                status = str(ev.get("status") or "done")
        if not answer:
            err = (proc.stderr or out)[-2000:]
            status = "error"
        elif status != "done":
            status = "error"
    except Exception as exc:
        err = "%s: %s" % (type(exc).__name__, exc)
        status = "error"
    meta = {"session_id": sid, "task": text[:4000], "status": status,
            "backend": "super-agent-isolated", "dsh_model": False,
            "workspace": str(d), "project_root": str(root),
            "started": t0, "finished": time.time(),
            "elapsed_s": round(time.time() - t0, 1),
            "error": err[:2000]}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    msgs = [{"role": "user", "text": text, "seq": 1}]
    if answer:
        msgs.append({"role": "assistant", "text": answer, "seq": 2})
    (d / "messages.json").write_text(
        json.dumps({"session_id": sid, "messages": msgs}, ensure_ascii=False,
                   indent=1), encoding="utf-8")
    (d / "trace.json").write_text(
        json.dumps({"session_id": sid, "backend": "super-agent-isolated",
                    "events": events[-500:]}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    if status != "done" or not answer:
        raise RuntimeError(err or "isolated_agent_failed")
    return {"ok": True, "answer": answer, "session_id": sid,
            "isolated": True, "backend": "super-agent-isolated",
            "dsh_model": False, "mode": "isolated-super-agent",
            "workspace": str(d)}
