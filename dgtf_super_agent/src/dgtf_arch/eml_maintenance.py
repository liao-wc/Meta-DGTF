# -*- coding: utf-8 -*-
"""EML 归档 / GC：只归档旧 episodic，不删 semantic/provenance。

设计：
  · semantic / consolidation 永不删除；
  · episodic 满足以下任一条件保留在热文件：
    - 最近 keep_days（按 EML 逻辑时钟，不是墙钟）
    - 全局最后 keep_last 条
    - 被任意 semantic 的 provenance/support/supersedes 引用
  · 其余追加到 memory.archive.jsonl；
  · 原子写 + memory_lock，写前备份。
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

from dgtf_super_agent.src.dgtf_v2_port.memory import memory_lock


def _read_rows(path: Path) -> list[dict]:
    rows = []
    if not path.is_file():
        return rows
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if isinstance(d, dict) and d.get("id"):
            rows.append(d)
    return rows


def _event_time(d: dict) -> float:
    for k in ("valid_from", "event_time", "tx_time"):
        try:
            return float(d.get(k))
        except (TypeError, ValueError):
            continue
    return 0.0


def gc_memory(path: str | Path, *, keep_days: float = 0.0,
              keep_last: int = 500, keep_latest_per_key: bool = True,
              compact_semantic: bool = False,
              dry_run: bool = False,
              backup: bool = True, archive_path: str | Path | None = None,
              now: float | None = None) -> dict:
    path = Path(path)
    if archive_path is None:
        archive_path = path.with_name("memory.archive.jsonl")
    else:
        archive_path = Path(archive_path)
    rows = _read_rows(path)
    if not rows:
        return {"ok": True, "before": 0, "after": 0, "archived": 0,
                "kept_episodic": 0, "semantic": 0, "dry_run": bool(dry_run),
                "archive": str(archive_path)}
    semantic = [d for d in rows if str(d.get("plane") or "") == "semantic"]
    episodic = [d for d in rows if str(d.get("plane") or "") != "semantic"]
    # 语义历史压缩：只保留每个 key 的最新 semantic；旧版本归档（不删除）。
    sem_keep_ids = None
    if compact_semantic:
        latest = {}
        for d in sorted(semantic, key=lambda x: (_event_time(x), str(x.get("id")))):
            latest[str(d.get("key") or "")] = str(d.get("id"))
        sem_keep_ids = set(latest.values())
        sem_old = [d for d in semantic if str(d.get("id")) not in sem_keep_ids]
        semantic_archived = sem_old
        semantic = [d for d in semantic if str(d.get("id")) in sem_keep_ids]
    else:
        semantic_archived = []
    refs: set[str] = set()
    for d in semantic:
        for k in ("provenance", "support"):
            for x in (d.get(k) or []):
                refs.add(str(x))
        if d.get("supersedes"):
            refs.add(str(d.get("supersedes")))
    max_time = max((_event_time(d) for d in rows), default=0.0)
    if now is None:
        now = max_time
    # EML 逻辑时钟不是墙钟：仅当事件时间像 Unix epoch 时才用 keep_days。
    if max_time > 1e9 and float(keep_days or 0) > 0:
        cutoff = float(now) - float(keep_days) * 86400.0
    else:
        cutoff = None
    last_ids = {str(d.get("id")) for d in episodic[-max(0, int(keep_last)):]}
    latest_key_ids: set[str] = set()
    if keep_latest_per_key:
        for d in episodic:
            latest_key_ids.add(str(d.get("key") or ""))
        first_seen: dict[str, str] = {}
        for d in reversed(episodic):
            k = str(d.get("key") or "")
            if k and k not in first_seen:
                first_seen[k] = str(d.get("id") or "")
        latest_key_ids = set(first_seen.values())
    keep, archive = [], []
    for d in rows:
        did = str(d.get("id") or "")
        if str(d.get("plane") or "") == "semantic":
            if sem_keep_ids is not None and did not in sem_keep_ids:
                archive.append(d)
            else:
                keep.append(d)
            continue
        if (did in refs or did in last_ids or did in latest_key_ids
                or (cutoff is not None and _event_time(d) >= cutoff)):
            keep.append(d)
        else:
            archive.append(d)
    if dry_run:
        return {"ok": True, "before": len(rows), "after": len(keep),
                "archived": len(archive), "kept_episodic": len(keep) - len(semantic),
                "semantic": len(semantic), "semantic_archived": len(semantic_archived),
                "dry_run": True,
                "archive": str(archive_path), "cutoff": cutoff,
                "max_event_time": max_time}
    if backup and path.is_file():
        bak = path.with_name(path.name + ".%s.bak" % time.strftime("%Y%m%d_%H%M%S"))
        shutil.copy2(path, bak)
    else:
        bak = None
    with memory_lock(path):
        if archive:
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            existing = {str(d.get("id")) for d in _read_rows(archive_path)}
            with archive_path.open("a", encoding="utf-8") as f:
                for d in archive:
                    if str(d.get("id")) in existing:
                        continue
                    f.write(json.dumps(d, ensure_ascii=False) + "\n")
        tmp = path.with_name(path.name + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            for d in keep:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    return {"ok": True, "before": len(rows), "after": len(keep),
            "archived": len(archive), "kept_episodic": len(keep) - len(semantic),
            "semantic": len(semantic), "semantic_archived": len(semantic_archived),
            "dry_run": False,
            "archive": str(archive_path), "backup": str(bak) if bak else "",
            "cutoff": cutoff, "max_event_time": max_time}
