# -*- coding: utf-8 -*-
r"""Optional local capability dependencies installed outside the repo.

The user authorized local D-drive installation. Packages live in
D:\DGTF_runtime_deps (or DGTF_RUNTIME_DEPS) and are prepended to sys.path.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

DEFAULT_DIR = Path(r"D:\DGTF_runtime_deps")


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


def status() -> dict:
    p = deps_dir()
    mods = {}
    for name in ("bs4", "lxml", "pypdf", "openpyxl", "docx", "pptx",
                 "PIL", "httpx"):
        try:
            mods[name] = bool(__import__("importlib").util.find_spec(name))
        except Exception:
            mods[name] = False
    return {"dir": str(p), "exists": p.is_dir(),
            "installed": mods,
            "all_ok": all(mods.values()) if mods else False}
