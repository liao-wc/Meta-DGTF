# -*- coding: utf-8 -*-
"""DSH output-retention 的 SA 适配：清理 spill / 审批历史，避免长期运行膨胀。

只删 SA 自己生成的固定目录文件；不触碰用户产物、run 存档、会话历史。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPILL_REL = Path("dgtf_memory") / "spill"
APPROVAL_REL = Path("dgtf_memory") / "autonomy" / "approvals.json"


def _spill_dir(root=None) -> Path:
    return Path(root or ROOT) / SPILL_REL


def _approval_path(root=None) -> Path:
    return Path(root or ROOT) / APPROVAL_REL


def state(root=None) -> dict:
    sp = _spill_dir(root)
    files = []
    try:
        for p in sp.glob("spill-*.txt"):
            if p.is_file():
                files.append((p, p.stat().st_size, p.stat().st_mtime))
    except Exception:
        pass
    ap = _approval_path(root)
    approvals = 0
    try:
        if ap.is_file():
            obj = json.loads(ap.read_text(encoding="utf-8"))
            approvals = len((obj or {}).get("items") or [])
    except Exception:
        pass
    return {
        "ok": True,
        "spill": {"files": len(files), "bytes": sum(x[1] for x in files)},
        "approvals": approvals,
        "spill_dir": str(sp),
        "approval_path": str(ap),
    }


def sweep(root=None, spill_max_files: int = 200,
          spill_max_age_days: float = 7.0,
          approval_max_items: int = 300) -> dict:
    now = time.time()
    removed, kept = 0, 0
    freed = 0
    sp = _spill_dir(root)
    try:
        rows = [(p, p.stat().st_size, p.stat().st_mtime)
                for p in sp.glob("spill-*.txt") if p.is_file()]
        rows.sort(key=lambda x: x[2], reverse=True)
        max_age = max(0.0, float(spill_max_age_days or 0)) * 86400
        for i, (p, size, mtime) in enumerate(rows):
            old = max_age > 0 and (now - mtime) > max_age
            over = i >= max(1, int(spill_max_files or 200))
            if old or over:
                try:
                    p.unlink()
                    removed += 1
                    freed += size
                except Exception:
                    kept += 1
            else:
                kept += 1
    except Exception:
        pass
    ap = _approval_path(root)
    approvals_removed = 0
    try:
        if ap.is_file():
            obj = json.loads(ap.read_text(encoding="utf-8"))
            items = list((obj or {}).get("items") or [])
            pending = [x for x in items if x.get("status") == "pending"]
            decided = [x for x in items if x.get("status") != "pending"]
            decided.sort(key=lambda x: float(x.get("decided_at")
                                             or x.get("created") or 0),
                         reverse=True)
            keep = pending + decided[:max(1, int(approval_max_items or 300))]
            approvals_removed = max(0, len(items) - len(keep))
            if approvals_removed:
                obj["items"] = keep
                tmp = ap.with_name(ap.name + ".tmp")
                tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1),
                               encoding="utf-8")
                os.replace(str(tmp), str(ap))
    except Exception:
        pass
    out = state(root)
    out.update({"removed": removed, "kept": kept, "freed_bytes": freed,
                "approvals_removed": approvals_removed,
                "swept_at": now})
    return out
