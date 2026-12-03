# -*- coding: utf-8 -*-
"""Failure-driven dependency repair.

SA sees a real failure (missing Python module / missing executable / network
failure), chooses pip or winget, installs, then verifies. Every successful
repair is recorded as a skill/fact so the next attempt can reuse it.
"""
from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG_DIR = Path(r"D:\DGTF_runtime_deps\sa_packages")
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
MODULE_PACKAGE = {"yaml": "pyyaml", "PIL": "pillow", "cv2": "opencv-python-headless",
                  "docx": "python-docx", "pptx": "python-pptx", "bs4": "beautifulsoup4",
                  "dotenv": "python-dotenv", "Crypto": "pycryptodome"}
CMD_WINGET = {"jq": "jqlang.jq", "7z": "7zip.7zip", "rg": "BurntSushi.ripgrep.MSVC",
              "fd": "sharkdp.fd", "ffmpeg": "Gyan.FFmpeg", "pandoc": "JohnMacFarlane.Pandoc",
              "curl": "cURL.cURL", "wget": "GnuWin32.Wget"}


def _ensure_paths():
    for p in (Path(r"D:\DGTF_runtime_deps"), PKG_DIR,
              Path(r"D:\DGTF_runtime_deps\ocr")):
        if p.is_dir() and str(p) not in sys.path:
            sys.path.insert(0, str(p))


def _run(cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout,
                           creationflags=NO_WINDOW)
        return {"ok": r.returncode == 0, "code": r.returncode,
                "out": (r.stdout or "")[-2000:], "err": (r.stderr or "")[-1000:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:240])}


def diagnose(error: str, command: str = "") -> dict:
    e = str(error or "")
    m = re.search(r"No module named ['\"]([^'\"]+)['\"]", e)
    if m:
        mod = m.group(1).split(".")[0]
        return {"kind": "python_module", "name": mod,
                "package": MODULE_PACKAGE.get(mod, mod),
                "command": command}
    m = re.search(r"['\"]([^'\"]+)['\"] (?:不是内部或外部命令|is not recognized)", e, re.I)
    if m:
        return {"kind": "executable", "name": m.group(1).split()[0].lower(),
                "winget": CMD_WINGET.get(m.group(1).split()[0].lower(), ""),
                "command": command}
    if re.search(r"(Name or service not known|getaddrinfo failed|Temporary failure|"
                 r"timed out|Connection refused|certificate verify failed)", e, re.I):
        return {"kind": "network", "command": command}
    return {"kind": "unknown", "command": command, "error": e[:500]}


def repair(error: str, command: str = "", auto_install: bool = True) -> dict:
    _ensure_paths()
    d = diagnose(error, command)
    kind = d.get("kind")
    started = time.time()
    result = {"ok": False, "diagnosis": d, "installed": [], "verified": False}
    if kind == "python_module":
        mod = d.get("name")
        pkg = d.get("package") or mod
        if not auto_install:
            return {**result, "error": "auto_install_disabled"}
        from dgtf_engine.sa import software_manager
        r = software_manager.pip_install([pkg], timeout=300)
        result["installed"].append({"kind": "pip", "package": pkg,
                                    "ok": r.get("ok"), "target": r.get("target")})
        try:
            importlib.invalidate_caches()
            m = importlib.import_module(mod)
            result["verified"] = True
            result["module_version"] = str(getattr(m, "__version__", ""))[:80]
        except Exception as exc:  # noqa: BLE001
            result["verify_error"] = str(exc)[:300]
        result["ok"] = bool(r.get("ok") and result["verified"])
    elif kind == "executable":
        name = d.get("name") or ""
        wid = d.get("winget") or ""
        if not wid:
            return {**result, "error": "no_known_winget_mapping",
                    "hint": "可以用 winget search 找软件包后人工确认"}
        if not auto_install:
            return {**result, "error": "auto_install_disabled"}
        from dgtf_engine.sa import software_manager
        r = software_manager.winget_install(wid, scope="user")
        result["installed"].append({"kind": "winget", "id": wid,
                                    "ok": r.get("ok")})
        exe = shutil.which(name)
        if not exe:
            base = Path(os.getenv("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
            try:
                for x in base.rglob(name + ".exe"):
                    exe = str(x)
                    break
            except Exception:
                pass
        result["verified"] = bool(exe)
        result["executable"] = exe or ""
        result["ok"] = bool(r.get("ok") and result["verified"])
    elif kind == "network":
        from dgtf_engine.sa import software_manager
        r = software_manager.network()
        result["network"] = r
        result["ok"] = bool(r.get("ok"))
    else:
        result["error"] = "unknown_failure"
    result["elapsed_s"] = round(time.time() - started, 2)
    # record skill/fact
    try:
        from dgtf_engine.sa import skill_lifecycle as _sk, learning_agenda as _la
        if result.get("ok"):
            skill = _sk.propose(
                "失败驱动依赖修复：%s" % (d.get("name") or d.get("kind")),
                goal_pattern="任务失败后自动诊断并安装依赖",
                steps=["diagnose(error)", "pip/winget install", "verify"],
                tools=[d.get("kind")],
                verifier="repair.verified",
                provenance=["dgtf_memory/self/failure_repair.json"])
            sid = ((skill.get("skill") or {}).get("id")) if skill.get("ok") else ""
            if sid:
                _sk.validate(sid, True, evidence="failure_repair", note="real repair")
                result["skill_id"] = sid
            _la.record_facts("failure_repair", {str(d.get("name") or d.get("kind")): "repaired"},
                             evidence=["failure_repair", str(started)])
    except Exception:
        pass
    try:
        from dgtf_super_agent.src import self_kernel
        self_kernel.append_journal({"type": "failure_repair",
                                    "diagnosis": d, "ok": result.get("ok"),
                                    "installed": result.get("installed")})
    except Exception:
        pass
    return result


def status() -> dict:
    return {"ok": True, "python": sys.version.split()[0],
            "package_dir": str(PKG_DIR),
            "known_winget": CMD_WINGET,
            "known_python_packages": MODULE_PACKAGE}


__all__ = ["diagnose", "repair", "status"]
