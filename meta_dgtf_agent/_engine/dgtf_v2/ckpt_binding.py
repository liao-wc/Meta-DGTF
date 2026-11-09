# -*- coding: utf-8 -*-
"""pack ↔ resume_ckpt 显式绑定；不按最新 mtime 猜。"""
import json
from pathlib import Path


def bind_resume_ckpt(pack: dict, ckpt_dir: str | Path) -> str:
    pid = str((pack or {}).get("id") or "")
    q = str((pack or {}).get("question") or "")
    if not pid:
        return ""
    p = Path(ckpt_dir) / (pid + ".json")
    if not p.is_file():
        return ""
    try:
        c = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return ""
    if str(c.get("id") or "") != pid:
        return ""
    if q and str(c.get("question") or "") != q:
        return ""
    return str(p)
