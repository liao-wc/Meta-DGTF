# -*- coding: utf-8 -*-
r"""Optional local capability dependencies installed outside the repo.

The user authorized local D-drive installation. Packages live in
D:\DGTF_runtime_deps (or DGTF_RUNTIME_DEPS) and are prepended to sys.path.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_DIR = Path(r"D:\DGTF_runtime_deps")
DEFAULT_CACHE = Path(r"D:\DGTF_cache")


def deps_dir() -> Path:
    return Path(os.getenv("DGTF_RUNTIME_DEPS") or str(DEFAULT_DIR))


def install_path() -> str:
    p = deps_dir()
    if p.is_dir():
        s = str(p)
        if s not in sys.path:
            sys.path.insert(0, s)
        return s
    return ""


def cache_dir() -> Path:
    return Path(os.getenv("DGTF_CACHE_DIR") or str(DEFAULT_CACHE))


def paths() -> dict:
    return {
        "deps": str(deps_dir()),
        "cache": str(cache_dir()),
        "pip_cache": str(cache_dir() / "pip"),
        "downloads": str(cache_dir() / "downloads"),
        "temp": str(cache_dir() / "temp"),
        "browser": str(cache_dir() / "browser"),
    }


def status() -> dict:
    p = deps_dir()
    mods = {}
    for name in ("bs4", "lxml", "pypdf", "openpyxl", "docx", "pptx",
                 "PIL", "httpx", "selenium", "uiautomation", "pynput",
                 "pyautogui"):
        try:
            mods[name] = bool(__import__("importlib").util.find_spec(name))
        except Exception:
            mods[name] = False
    return {"dir": str(p), "exists": p.is_dir(),
            "installed": mods,
            "all_ok": all(mods.values()) if mods else False,
            "paths": paths()}


def ensure_install(specs, timeout: int = 600) -> dict:
    """Install packages into the D-drive target with a manifest.

    This is callable by the user/self layer, not automatically by a background
    loop. The caller must audit/approve the dependency list.
    """
    specs = [str(x).strip() for x in (specs or []) if str(x).strip()][:8]
    if not specs:
        return {"ok": False, "error": "specs_required"}
    for spec in specs:
        if not __import__("re").match(r"^[A-Za-z0-9_.\-\[\]=<>,!~+]+$", spec):
            return {"ok": False, "error": "bad_spec", "spec": spec[:120]}
    target = deps_dir()
    cache = cache_dir()
    target.mkdir(parents=True, exist_ok=True)
    (cache / "pip").mkdir(parents=True, exist_ok=True)
    (cache / "temp").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PIP_CACHE_DIR"] = str(cache / "pip")
    env["PIP_TARGET"] = str(target)
    env["TEMP"] = str(cache / "temp")
    env["TMP"] = str(cache / "temp")
    cmd = [sys.executable, "-m", "pip", "install",
           "--disable-pip-version-check", "--target", str(target),
           "--cache-dir", str(cache / "pip"), "--upgrade"] + specs
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=str(Path(__file__).resolve().parents[2]),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=max(30, int(timeout or 600)),
                           env=env)
        ok = r.returncode == 0
        out = ((r.stdout or "") + chr(10) + (r.stderr or ""))[-6000:]
    except Exception as exc:  # noqa: BLE001
        ok, out = False, "%s: %s" % (type(exc).__name__, str(exc)[:500])
    manifest = target / "manifest.jsonl"
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "specs": specs,
           "ok": bool(ok), "elapsed_s": round(time.time() - t0, 1),
           "target": str(target), "python": sys.executable}
    try:
        with manifest.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    except Exception:
        pass
    install_path()
    return {"ok": bool(ok), "output": out, "manifest": str(manifest),
            "target": str(target), "elapsed_s": rec["elapsed_s"]}

