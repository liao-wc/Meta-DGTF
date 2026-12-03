# -*- coding: utf-8 -*-
"""SA software / dependency / network operations.

All Python installs go to an isolated D: target so installing a tool never
replaces the base runtime by accident. Winget is discovery-first; installs are
allowed but reported honestly when elevation is required.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEPS = Path(os.getenv("DGTF_RUNTIME_DEPS", r"D:\DGTF_runtime_deps"))
PKG_DIR = DEPS / "sa_packages"
CACHE = Path(os.getenv("DGTF_CACHE", r"D:\DGTF_cache"))
MIRROR = os.getenv("PIP_INDEX_URL", "https://pypi.tuna.tsinghua.edu.cn/simple")
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _run(cmd, timeout=120) -> dict:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout,
                           creationflags=NO_WINDOW)
        return {"ok": r.returncode == 0, "code": r.returncode,
                "out": (r.stdout or "")[-4000:], "err": (r.stderr or "")[-2000:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


def _which(name: str) -> str:
    return shutil.which(name) or ""


def _version(cmd) -> str:
    r = _run([cmd, "--version"], 15)
    return (r.get("out") or r.get("err") or "").strip().splitlines()[0][:160] if r else ""


def env() -> dict:
    return {"ok": True, "deps": str(DEPS), "packages": str(PKG_DIR),
            "cache": str(CACHE), "mirror": MIRROR,
            "python": sys.version.split()[0],
            "pip": _which("pip"), "winget": _which("winget"),
            "npm": _which("npm"), "git": _which("git"),
            "versions": {"python": sys.version.split()[0],
                         "pip": _version("pip") if _which("pip") else "",
                         "winget": _version("winget") if _which("winget") else "",
                         "git": _version("git") if _which("git") else ""}}


def network(urls=None) -> dict:
    urls = urls or ["https://pypi.org/simple/", "https://api-docs.deepseek.com/"]
    rows = []
    import ssl
    for u in urls:
        t0 = time.time()
        try:
            req = urllib.request.Request(str(u), headers={"User-Agent": "Meta-DGTF-SA/1"})
            with urllib.request.urlopen(req, context=ssl.create_default_context(),
                                        timeout=20) as r:
                rows.append({"url": u, "ok": True, "status": r.status,
                             "ms": int((time.time() - t0) * 1000)})
        except Exception as exc:  # noqa: BLE001
            rows.append({"url": u, "ok": False, "error": str(exc)[:200],
                         "ms": int((time.time() - t0) * 1000)})
    return {"ok": all(x["ok"] for x in rows) if rows else False, "results": rows}


def _ensure_pkg_path():
    PKG_DIR.mkdir(parents=True, exist_ok=True)
    if str(PKG_DIR) not in sys.path:
        sys.path.insert(0, str(PKG_DIR))


def _import_name(spec: str) -> str:
    s = spec.split("==")[0].split(">=")[0].split("<")[0].split("~=")[0].strip()
    mapping = {"opencv-python-headless": "cv2", "opencv-python": "cv2",
               "pillow": "PIL", "python-docx": "docx", "python-pptx": "pptx",
               "beautifulsoup4": "bs4", "pyyaml": "yaml",
               "python-dotenv": "dotenv"}
    return mapping.get(s.lower(), s.replace("-", "_"))


def pip_install(specs, timeout=600) -> dict:
    specs = [str(x).strip() for x in (specs or []) if str(x).strip()]
    if not specs:
        return {"ok": False, "error": "specs_required"}
    _ensure_pkg_path()
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
           "--target", str(PKG_DIR), "--upgrade", "--index-url", MIRROR]
    cmd += specs
    r = _run(cmd, timeout=timeout)
    _ensure_pkg_path()
    import importlib
    checks = []
    for spec in specs:
        mod = _import_name(spec)
        try:
            m = importlib.import_module(mod)
            checks.append({"spec": spec, "module": mod, "ok": True,
                           "version": str(getattr(m, "__version__", ""))[:80]})
        except Exception as exc:  # noqa: BLE001
            checks.append({"spec": spec, "module": mod, "ok": False,
                           "error": str(exc)[:200]})
    return {"ok": bool(r.get("ok") and all(c["ok"] for c in checks)),
            "target": str(PKG_DIR), "specs": specs, "checks": checks,
            "output": (r.get("out") or "")[-2500:], "error": r.get("err")}


def pip_list() -> dict:
    _ensure_pkg_path()
    return {"ok": True, "target": str(PKG_DIR),
            "packages": sorted(p.name for p in PKG_DIR.iterdir()
                               if p.is_dir() and not p.name.startswith("_"))[:200]}


def winget_search(query: str) -> dict:
    exe = _which("winget")
    if not exe:
        return {"ok": False, "error": "winget_not_found"}
    r = _run([exe, "search", "--query", str(query)[:120], "--accept-source-agreements",
              "--disable-interactivity"], timeout=60)
    return {"ok": bool(r.get("ok")), "query": query,
            "output": (r.get("out") or r.get("err") or "")[-3000:]}


def winget_install(package_id: str, scope: str = "user") -> dict:
    exe = _which("winget")
    if not exe:
        return {"ok": False, "error": "winget_not_found"}
    cmd = [exe, "install", "--id", str(package_id)[:150], "--silent",
           "--accept-package-agreements", "--accept-source-agreements",
           "--disable-interactivity"]
    if scope:
        cmd += ["--scope", scope]
    r = _run(cmd, timeout=600)
    return {"ok": bool(r.get("ok")), "package_id": package_id, "scope": scope,
            "output": (r.get("out") or r.get("err") or "")[-3000:],
            "note": "如果失败需要人工 UAC/管理员权限" if not r.get("ok") else ""}


def download(url: str, name: str = "") -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    fn = Path(str(name or "")).name or Path(str(url).split("?")[0]).name or "download.bin"
    p = CACHE / fn
    try:
        req = urllib.request.Request(str(url), headers={"User-Agent": "Meta-DGTF-SA/1"})
        import ssl
        with urllib.request.urlopen(req, context=ssl.create_default_context(),
                                    timeout=60) as r, p.open("wb") as fh:
            data = r.read()
            fh.write(data)
        return {"ok": True, "path": str(p), "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


def status() -> dict:
    _ensure_pkg_path()
    return {"ok": True, "env": env(), "network": network(),
            "installed_isolated": pip_list().get("packages")}


__all__ = ["env", "network", "pip_install", "pip_list", "winget_search",
           "winget_install", "download", "status"]
