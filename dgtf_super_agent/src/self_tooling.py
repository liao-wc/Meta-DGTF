# -*- coding: utf-8 -*-
"""SA tooling: use locally installed commands/packages for real tasks and
record the result as practice evidence. No cloud is required for these
exercises; jq/tabulate/humanize run on this machine.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRACTICE = ROOT / "dgtf_memory" / "self" / "practice"
STATE_PATH = ROOT / "dgtf_memory" / "self" / "tooling_state.json"
PKG_DIR = Path(os.getenv("DGTF_RUNTIME_DEPS", r"D:\DGTF_runtime_deps")) / "sa_packages"
INTERVAL = 1800.0
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _ensure_paths():
    _deps_root = Path(os.getenv("DGTF_RUNTIME_DEPS", r"D:\DGTF_runtime_deps"))
    for p in (_deps_root, PKG_DIR, Path(r"D:\DGTF_runtime_deps\ocr")):
        if p.is_dir() and str(p) not in sys.path:
            sys.path.insert(0, str(p))


def _run(cmd, timeout=30, stdin_data=None):
    try:
        r = subprocess.run(cmd, input=stdin_data, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=NO_WINDOW)
        return {"ok": r.returncode == 0, "code": r.returncode,
                "out": (r.stdout or "")[-2000:], "err": (r.stderr or "")[-1000:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:240])}


def _find_jq() -> str:
    p = shutil.which("jq")
    if p:
        return p
    base = Path(os.getenv("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    try:
        for x in base.rglob("jq.exe"):
            return str(x)
    except Exception:
        pass
    return ""


def _state() -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {"runs": 0, "last_run": 0, "last": {}}


def _save(d: dict):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_name(STATE_PATH.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_PATH)


def inventory() -> dict:
    _ensure_paths()
    import importlib.util
    jq = _find_jq()
    out = {"jq": {"available": bool(jq), "path": jq},
           "tabulate": {"available": bool(importlib.util.find_spec("tabulate"))},
           "humanize": {"available": bool(importlib.util.find_spec("humanize"))},
           "rapidocr": {"available": bool(importlib.util.find_spec("rapidocr_onnxruntime"))},
           "mss": {"available": bool(importlib.util.find_spec("mss"))},
           "pyautogui": {"available": bool(importlib.util.find_spec("pyautogui"))},
           "winget": {"available": bool(shutil.which("winget"))},
           "jq_version": ""}
    if jq:
        r = _run([jq, "--version"], 10)
        out["jq_version"] = (r.get("out") or "").strip()
    return {"ok": True, "tools": out, "package_dir": str(PKG_DIR)}


def exercise() -> dict:
    """Use installed tools for actual local tasks."""
    _ensure_paths()
    PRACTICE.mkdir(parents=True, exist_ok=True)
    checks = []
    evidence = {}

    # 1) jq: parse a real local JSON file
    jq = _find_jq()
    sample = PRACTICE / "tool_task.json"
    sample.write_text(json.dumps({"app": "Meta-DGTF", "round": 8,
                                  "ok": True}, ensure_ascii=False), encoding="utf-8")
    if jq:
        r = _run([jq, "-r", ".app", str(sample)], 15)
        checks.append({"name": "jq_parse", "ok": r.get("ok") and "Meta-DGTF" in (r.get("out") or ""),
                       "stdout": (r.get("out") or "").strip()[:80]})
        evidence["jq_path"] = jq
    else:
        checks.append({"name": "jq_parse", "ok": False, "error": "jq_not_found"})

    # 2) tabulate: render SA capability table locally
    try:
        from tabulate import tabulate
        from . import self_kernel
        caps = self_kernel.capabilities()
        rows = [(c.get("id"), "yes" if c.get("available") else "no")
                for c in caps[:8]]
        text = tabulate(rows, headers=["capability", "available"], tablefmt="github")
        checks.append({"name": "tabulate_render", "ok": len(text) > 20,
                       "preview": text[:300]})
        evidence["table"] = text[:800]
    except Exception as exc:  # noqa: BLE001
        checks.append({"name": "tabulate_render", "ok": False,
                       "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])})

    # 3) humanize: format a real elapsed duration
    try:
        import humanize
        import datetime
        text = humanize.naturaltime(datetime.datetime.now() - datetime.timedelta(hours=2))
        checks.append({"name": "humanize_time", "ok": bool(text), "text": str(text)})
        evidence["humanize"] = str(text)
    except Exception as exc:  # noqa: BLE001
        checks.append({"name": "humanize_time", "ok": False,
                       "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])})

    return {"ok": bool(checks and all(c.get("ok") for c in checks)),
            "checks": checks, "evidence": evidence,
            "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def tick(force: bool = False) -> dict:
    d = _state()
    if not force and d.get("last_run") and time.time() - float(d["last_run"]) < INTERVAL:
        return {"ok": True, "skipped": "not_due"}
    inv = inventory()
    ex = exercise()
    d.update({"runs": int(d.get("runs") or 0) + 1, "last_run": time.time(),
              "last": {"inventory": inv, "exercise": ex},
              "updated": time.strftime("%Y-%m-%dT%H:%M:%S")})
    _save(d)
    try:
        from . import self_kernel
        self_kernel.append_journal({"type": "tooling_practice",
                                    "ok": ex.get("ok"),
                                    "checks": [(c.get("name"), c.get("ok"))
                                               for c in ex.get("checks") or []]})
    except Exception:
        pass
    return {"ok": True, "run": d["runs"], "inventory": inv, "exercise": ex, "state": d}


def status() -> dict:
    d = _state()
    return {"ok": True, "runs": int(d.get("runs") or 0),
            "last_run": d.get("last_run") or 0, "last": d.get("last") or {},
            "interval_s": INTERVAL, "path": str(STATE_PATH)}


__all__ = ["inventory", "exercise", "tick", "status"]
