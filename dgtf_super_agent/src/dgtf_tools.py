"""Cheap DGTF engine introspection tools for Super Agent."""
from __future__ import annotations

import json
import re
from pathlib import Path


def status(root="."):
    root = Path(root)
    engine = root / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V2.4.1.py"
    version = ""
    if engine.is_file():
        try:
            head = engine.read_text(encoding="utf-8", errors="replace")[:5000]
            m = re.search(r'__version__\s*=\s*["\']([^"\']+)', head)
            version = m.group(1) if m else ""
        except Exception:
            pass
    outs = []
    try:
        od = root / "outputs"
        if od.is_dir():
            outs = [p.name for p in sorted(od.glob("*.packed.json"),
                                           key=lambda x: x.stat().st_mtime,
                                           reverse=True)[:5]]
    except Exception:
        pass
    return {"ok": engine.is_file(), "engine": str(engine),
            "version": version, "engine_exists": engine.is_file(),
            "recent_artifacts": outs,
            "production_route": "按需显式生产引擎"}


def read_artifact(root, name):
    root = Path(root)
    safe = Path(str(name or "")).name
    p = root / "outputs" / safe
    if not p.is_file():
        return {"ok": False, "error": "not_found"}
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
        return {"ok": True, "name": safe, "chars": len(text),
                "preview": text[:2000]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
