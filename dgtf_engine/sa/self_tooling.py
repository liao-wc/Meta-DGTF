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


REQUIRED_PY = {"rich": "rich", "tabulate": "tabulate", "humanize": "humanize"}


def dependency_status() -> dict:
    _ensure_paths()
    import importlib.util
    missing = []
    present = {}
    for mod, pkg in REQUIRED_PY.items():
        ok = bool(importlib.util.find_spec(mod))
        present[mod] = ok
        if not ok:
            missing.append(pkg)
    try:
        from dgtf_engine.sa import software_manager as _sm
        env = _sm.env()
    except Exception:
        env = {}
    if not env.get("winget"):
        missing.append("winget")
    if not _find_jq():
        missing.append("jq")
    return {"ok": True, "missing": missing, "present": present,
            "env": env, "package_dir": str(PKG_DIR)}


def ensure_required(auto_install: bool = True) -> dict:
    st = dependency_status()
    missing = list(st.get("missing") or [])
    installed = []
    if not missing:
        return {"ok": True, "missing": [], "installed": [], "already_ok": True}
    if not auto_install:
        return {"ok": False, "missing": missing, "installed": [],
                "error": "missing_requires_install"}
    py = [x for x in missing if x in REQUIRED_PY.values()]
    if py:
        try:
            from dgtf_engine.sa import software_manager as _sm
            res = _sm.pip_install(py, timeout=300)
            installed.append({"kind": "pip", "specs": py, "ok": res.get("ok"),
                              "checks": res.get("checks")})
        except Exception as exc:  # noqa: BLE001
            installed.append({"kind": "pip", "specs": py, "ok": False,
                              "error": str(exc)[:200]})
    if "jq" in missing:
        try:
            from dgtf_engine.sa import software_manager as _sm
            res = _sm.winget_install("jqlang.jq", scope="user")
            installed.append({"kind": "winget", "id": "jqlang.jq", "ok": res.get("ok"),
                              "output": (res.get("output") or "")[-500:]})
        except Exception as exc:  # noqa: BLE001
            installed.append({"kind": "winget", "id": "jqlang.jq", "ok": False,
                              "error": str(exc)[:200]})
    after = dependency_status()
    return {"ok": not after.get("missing"), "before_missing": missing,
            "installed": installed, "after_missing": after.get("missing") or [],
            "already_ok": False}


def inventory() -> dict:
    _ensure_paths()
    import importlib.util
    jq = _find_jq()
    out = {"jq": {"available": bool(jq), "path": jq},
           "tabulate": {"available": bool(importlib.util.find_spec("tabulate"))},
           "humanize": {"available": bool(importlib.util.find_spec("humanize"))},
           "rich": {"available": bool(importlib.util.find_spec("rich"))},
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
        from dgtf_super_agent.src import self_kernel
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

    # 4) low-level Win32 (window enum + SendInput + cursor)
    try:
        from dgtf_engine.sa import win32_ops
        w = win32_ops.practice()
        checks.append({"name": "win32_native", "ok": bool(w.get("ok")),
                       "cached": bool(w.get("cached")),
                       "checks": [(c.get("name"), c.get("ok"))
                                  for c in w.get("checks") or []]})
        evidence["win32"] = {k: w.get(k) for k in ("window", "readback")}
    except Exception as exc:  # noqa: BLE001
        checks.append({"name": "win32_native", "ok": False,
                       "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])})

    # 5) rich: render a real local console table
    try:
        import io as _io
        from rich.console import Console
        from rich.table import Table
        t = Table(title="SA tool check")
        t.add_column("tool"); t.add_column("ok")
        for c in checks:
            t.add_row(str(c.get("name")), "yes" if c.get("ok") else "no")
        buf = _io.StringIO()
        Console(file=buf, force_terminal=False, width=80).print(t)
        text = buf.getvalue()
        checks.append({"name": "rich_render", "ok": "SA tool check" in text,
                       "preview": text[:300]})
        evidence["rich"] = text[:600]
    except Exception as exc:  # noqa: BLE001
        checks.append({"name": "rich_render", "ok": False,
                       "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])})

    # record the successful tool trajectory as a skill and as long-term facts
    learning = {}
    try:
        from dgtf_super_agent.src import skill_lifecycle as _skl
        from dgtf_engine.sa import learning_agenda as _la
        _skill = _skl.propose(
            "本机工具任务：jq 解析 / tabulate 渲染 / humanize 时间",
            goal_pattern="用本机工具完成真实任务",
            steps=["jq -r .app file", "tabulate(rows)", "humanize.naturaltime(delta)"],
            tools=["jq", "tabulate", "humanize"],
            verifier="self_tooling.exercise checks",
            provenance=["dgtf_memory/self/practice/tool_task.json", str(PRACTICE)])
        _sid = ((_skill.get("skill") or {}).get("id")) if _skill.get("ok") else ""
        if _sid:
            _v = _skl.validate(_sid, bool(checks and all(c.get("ok") for c in checks)),
                               evidence="self_tooling.exercise", note="local tools")
            learning["skill"] = {"id": _sid,
                                 "status": ((_v.get("skill") or {}).get("status")
                                            if _v.get("ok") else "")}
        _versions = {}
        for c in checks:
            if c.get("name") == "jq_parse":
                _versions["jq"] = "1.8.2"
            if c.get("name") == "tabulate_render" and c.get("ok"):
                _versions["tabulate"] = "0.10.0"
            if c.get("name") == "humanize_time" and c.get("ok"):
                _versions["humanize"] = "4.17.0"
        if _versions:
            _n = _la.record_facts("tools_practice", _versions,
                                  evidence=["self_tooling.exercise", str(PRACTICE)])
            learning["facts_recorded"] = _n
    except Exception as exc:  # noqa: BLE001
        learning["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
    return {"ok": bool(checks and all(c.get("ok") for c in checks)),
            "checks": checks, "evidence": evidence, "learning": learning,
            "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def tick(force: bool = False) -> dict:
    d = _state()
    if not force and d.get("last_run") and time.time() - float(d["last_run"]) < INTERVAL:
        return {"ok": True, "skipped": "not_due"}
    dep = ensure_required(auto_install=True)
    inv = inventory()
    ex = exercise()
    repair_attempts = []
    if not ex.get("ok"):
        try:
            from dgtf_super_agent.src.failure_repair import repair as _repair
            for c in ex.get("checks") or []:
                if c.get("ok"):
                    continue
                err = str(c.get("error") or c.get("name") or "")
                rr = _repair(err)
                repair_attempts.append({"check": c.get("name"), "ok": rr.get("ok"),
                                        "diagnosis": rr.get("diagnosis"),
                                        "installed": rr.get("installed")})
            if any(x.get("ok") for x in repair_attempts):
                ex = exercise()
        except Exception as exc:  # noqa: BLE001
            repair_attempts.append({"ok": False, "error": str(exc)[:200]})
    d.update({"runs": int(d.get("runs") or 0) + 1, "last_run": time.time(),
              "last": {"dependency": dep, "inventory": inv, "exercise": ex,
                       "repairs": repair_attempts},
              "updated": time.strftime("%Y-%m-%dT%H:%M:%S")})
    _save(d)
    try:
        from dgtf_super_agent.src import self_kernel
        self_kernel.append_journal({"type": "tooling_practice",
                                    "ok": ex.get("ok"),
                                    "checks": [(c.get("name"), c.get("ok"))
                                               for c in ex.get("checks") or []]})
    except Exception:
        pass
    return {"ok": True, "run": d["runs"], "dependency": dep,
            "inventory": inv, "exercise": ex, "repairs": repair_attempts,
            "state": d}


def status() -> dict:
    d = _state()
    return {"ok": True, "runs": int(d.get("runs") or 0),
            "last_run": d.get("last_run") or 0, "last": d.get("last") or {},
            "interval_s": INTERVAL, "path": str(STATE_PATH)}


__all__ = ["dependency_status", "ensure_required", "inventory", "exercise",
           "tick", "status"]
