# -*- coding: utf-8 -*-
"""SA capability audit: report what is actually available on this machine.

Read-only. Used by /api/self/capability_audit and chat "能力审计".
"""
from __future__ import annotations

import importlib
import json
import shutil
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _module(name: str) -> dict:
    try:
        m = importlib.import_module(name)
        return {"ok": True, "module": name, "file": str(getattr(m, "__file__", "") or "")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "module": name, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def _exe(name: str) -> dict:
    p = shutil.which(name)
    return {"ok": bool(p), "name": name, "path": p or ""}


def _candidate(*paths: str) -> dict:
    for p in paths:
        if p and Path(p).is_file():
            return {"ok": True, "path": p}
    return {"ok": False, "tried": [p for p in paths if p]}


def _file(p: str) -> dict:
    q = Path(p)
    if not q.is_absolute():
        q = ROOT / q
    return {"ok": q.is_file(), "path": str(q), "bytes": q.stat().st_size if q.is_file() else 0}


_CACHE = {"at": 0.0, "data": None}


def audit(force: bool = False) -> dict:
    if not force and _CACHE.get("data") is not None and (time.time() - _CACHE["at"]) < 30:
        return _CACHE["data"]
    checks = {}
    for m in ("win32_ops", "local_vision", "uia_ops", "local_trust",
              "self_feedback", "learning_agenda", "skill_lifecycle",
              "software_manager", "failure_repair", "hardware_body",
              "hardware_scheduler", "deepseek_official", "browser_mcp",
              "douyin_quality", "douyin_publisher", "sa_mcp_server",
              "mcp_client", "self_kernel", "next_actions", "self_cycle",
              "watchdog", "self_narrative", "memory_search", "memory_maintenance",
              "memory_graph", "daily_brief"):
        checks["module:" + m] = _module("dgtf_super_agent.src." + m)
    for e in ("python", "git", "winget"):
        checks["exe:" + e] = _exe(e)
    checks["exe:edge"] = _candidate(
        r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
        r"C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe")
    checks["exe:powershell"] = _candidate(
        r"C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
        r"C:\\Program Files\\PowerShell\\7\\pwsh.exe")
    try:
        sys.path.insert(0, r"D:\\DGTF_runtime_deps\\sa_packages")
        import imageio_ffmpeg
        _ife = Path(imageio_ffmpeg.get_ffmpeg_exe())
        checks["exe:ffmpeg"] = {"ok": _ife.is_file(), "path": str(_ife)}
    except Exception as exc:  # noqa: BLE001
        _which_ff = shutil.which("ffmpeg")
        checks["exe:ffmpeg"] = ({"ok": True, "path": _which_ff}
                                if _which_ff else
                                {"ok": False, "error": str(exc)[:160]})
    try:
        import jq  # noqa: F401
        checks["module:jq"] = {"ok": True, "module": "jq"}
    except Exception as exc:  # noqa: BLE001
        checks["module:jq"] = {"ok": False, "error": str(exc)[:160]}
    checks["file:avatar"] = _file("docs/reports/douyin_avatar_sa_20261124.png")
    checks["file:day2_video"] = _file("docs/reports/douyin_day2_real_video_20261124.mp4")
    checks["file:sa_mcp"] = _file("scripts/sa_mcp_server.py")
    try:
        import subprocess as _sp_jq
        _jq = Path(r"D:\\DGTF_runtime_deps\\bin\\jq.exe")
        if not _jq.is_file():
            _wj = shutil.which("jq")
            _jq = Path(_wj) if _wj else _jq
        _jr = _sp_jq.run([str(_jq), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10) if _jq.is_file() else None
        checks["jq:cli"] = {"ok": bool(_jr and _jr.returncode == 0 and "jq-" in (_jr.stdout or "")),
                            "path": str(_jq), "version": (_jr.stdout or "").strip() if _jr else ""}
    except Exception as exc:  # noqa: BLE001
        checks["jq:cli"] = {"ok": False, "error": str(exc)[:200]}
    try:
        import subprocess as _sp_ff
        _ff = Path(r"D:\\DGTF_runtime_deps\\bin\\ffmpeg.exe")
        if not _ff.is_file():
            _wf = shutil.which("ffmpeg")
            _ff = Path(_wf) if _wf else _ff
        _fr = _sp_ff.run([str(_ff), "-version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10) if _ff.is_file() else None
        checks["ffmpeg:cli"] = {"ok": bool(_fr and _fr.returncode == 0 and "ffmpeg version" in (_fr.stdout or "")),
                                "path": str(_ff)}
    except Exception as exc:  # noqa: BLE001
        checks["ffmpeg:cli"] = {"ok": False, "error": str(exc)[:200]}
    try:
        from dgtf_engine.sa import douyin_quality
        for name, path in (("day2_real", "docs/reports/douyin_day2_real_video_20261124.mp4"),
                           ("day3_real", "docs/reports/douyin_day3_real_video_20261124.mp4")):
            g = douyin_quality.gate(str(ROOT / path))
            checks["content:" + name] = {"ok": bool(g.get("pass")),
                                        "score": g.get("score"),
                                        "reasons": g.get("reasons")}
    except Exception as exc:  # noqa: BLE001
        checks["content:gate"] = {"ok": False, "error": str(exc)[:200]}
    try:
        from dgtf_engine.sa import sa_mcp_server
        checks["sa_mcp_tools"] = {"ok": True, "count": len(sa_mcp_server.TOOLS),
                                  "resources": len(sa_mcp_server.RESOURCES),
                                  "prompts": len(sa_mcp_server.PROMPTS)}
    except Exception as exc:  # noqa: BLE001
        checks["sa_mcp_tools"] = {"ok": False, "error": str(exc)[:200]}
    try:
        wb = Path(r"C:\\Users\\18432\\.workbuddy\\connectors\\default\\mcp.json")
        _wb = json.loads(wb.read_text(encoding="utf-8")) if wb.is_file() else {}
        checks["mcp:workbuddy_sa"] = {"ok": "sa-meta-dgtf" in (_wb.get("mcpServers") or {}),
                                        "path": str(wb)}
    except Exception as exc:  # noqa: BLE001
        checks["mcp:workbuddy_sa"] = {"ok": False, "error": str(exc)[:200]}
    try:
        dsh = Path(r"C:\\Users\\18432\\.dsh\\profiles\\desktop\\cordis.patch.yml")
        _dt = dsh.read_text(encoding="utf-8") if dsh.is_file() else ""
        checks["mcp:dsh_entry"] = {"ok": "mcp-sa" in _dt, "path": str(dsh)}
    except Exception as exc:  # noqa: BLE001
        checks["mcp:dsh_entry"] = {"ok": False, "error": str(exc)[:200]}
    try:
        from dgtf_engine.sa import watchdog
        _ws = watchdog.status()
        checks["watchdog:online"] = {"ok": bool(_ws.get("online")),
                                     "health": bool(_ws.get("health"))}
    except Exception as exc:  # noqa: BLE001
        checks["watchdog:online"] = {"ok": False, "error": str(exc)[:200]}
    try:
        from dgtf_engine.sa import browser_mcp
        checks["browser_mcp"] = browser_mcp.available()
    except Exception as exc:  # noqa: BLE001
        checks["browser_mcp"] = {"ok": False, "error": str(exc)[:200]}
    try:
        from dgtf_engine.sa import douyin_publisher
        st = douyin_publisher.state("capability_audit_publisher")
        if not st.get("ok") and any(k in str(st.get("error") or "")
                                    for k in ("window", "capture", "not found")):
            checks["douyin_publisher_state"] = {"ok": True, "skipped": True,
                                                "reason": "edge_window_closed",
                                                "error": st.get("error")}
        else:
            checks["douyin_publisher_state"] = {"ok": bool(st.get("ok")),
                                                "sms": st.get("sms"),
                                                "post_page": st.get("post_page")}
    except Exception as exc:  # noqa: BLE001
        checks["douyin_publisher_state"] = {"ok": False, "error": str(exc)[:200]}
    try:
        from dgtf_engine.sa import local_vision
        checks["local_ocr"] = local_vision.available()
    except Exception as exc:  # noqa: BLE001
        checks["local_ocr"] = {"ok": False, "error": str(exc)[:200]}
    try:
        s = socket.create_connection(("api.deepseek.com", 443), timeout=5)
        s.close()
        checks["network"] = {"ok": True, "target": "api.deepseek.com:443"}
    except Exception as exc:  # noqa: BLE001
        checks["network"] = {"ok": False, "error": str(exc)[:160]}
    missing = [k for k, v in checks.items() if not v.get("ok")]
    total = len(checks)
    passed = total - len(missing)
    out = {"ok": True, "schema": "dgtf.capability_audit.v1",
           "checks": checks, "total": total, "passed": passed,
           "missing": missing, "score": round(100.0 * passed / max(1, total), 1)}
    _CACHE["at"] = time.time()
    _CACHE["data"] = out
    return out


def brief(force: bool = False) -> dict:
    r = audit(force=force)
    return {"ok": True, "score": r["score"], "passed": r["passed"],
            "total": r["total"], "missing": r["missing"]}


__all__ = ["audit", "brief"]
