# -*- coding: utf-8 -*-
"""清理 dgtf_memory/edit_backups 的旧发布前快照（保留最新 N 个 + 最近 D 天）。

背景（2026-11-28 运维实测）：
  · 释出流程每次升版前都会 `safe_file_ops.py snapshot --tag before_app_release_<ver>_...`，
    每份 3.4MB / 14 个关键文件；
  · 版本每几分钟一个 → edit_backups 已到 **2.3GB / 9909 文件**，没有任何保留策略；
  · 每个版本都已提交进 git，旧快照对回滚是冗余的，保留最近若干份足够。

用法（默认 dry-run，必须显式 --apply 才删）：
    python scripts/cleanup_edit_backups.py
    python scripts/cleanup_edit_backups.py --apply --keep 20 --days 7
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BK = ROOT / "dgtf_memory" / "edit_backups"
DEFAULT_LOG = ROOT / "tmp" / "cleanup_edit_backups.log"


def _dir_mb(p: Path) -> float:
    total = 0
    try:
        for f in p.rglob("*"):
            if f.is_file():
                try:
                    total += f.stat().st_size
                except OSError:
                    pass
    except OSError:
        pass
    return round(total / 1048576.0, 1)


def _log(path: Path, rec: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=int, default=20, help="至少保留最新 N 个快照")
    ap.add_argument("--days", type=float, default=7.0, help="同时保留最近 D 天的快照")
    ap.add_argument("--apply", action="store_true", help="真正删除（默认只预演）")
    ap.add_argument("--log", default=str(DEFAULT_LOG))
    a = ap.parse_args()

    if not BK.is_dir():
        print(json.dumps({"ok": True, "reason": "no_edit_backups_dir"}, ensure_ascii=False))
        return 0
    try:
        dirs = [d for d in BK.iterdir() if d.is_dir()]
    except OSError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    dirs.sort(key=lambda d: d.stat().st_mtime, reverse=True)
    cutoff = time.time() - max(0.0, float(a.days)) * 86400.0
    keep = {d.name for d in dirs[:max(0, int(a.keep))]}
    keep |= {d.name for d in dirs if d.stat().st_mtime >= cutoff}
    targets = [d for d in dirs if d.name not in keep]

    mb = sum(_dir_mb(d) for d in targets)
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "apply": bool(a.apply),
           "dirs_total": len(dirs), "dirs_keep": len(keep),
           "dirs_target": len(targets), "target_mb": round(mb, 1),
           "keep": sorted(keep)[:40]}
    if not a.apply:
        rec["ok"] = True
        rec["preview"] = [d.name for d in targets[:40]]
        _log(Path(a.log), rec)
        print(json.dumps(rec, ensure_ascii=False, indent=1))
        return 0

    removed, failed = [], []
    for d in targets:
        try:
            shutil.rmtree(d)
            removed.append(d.name)
        except OSError as exc:
            failed.append({"name": d.name, "error": str(exc)[:200]})
    rec.update({"ok": not failed, "removed_n": len(removed),
                "failed_n": len(failed), "failed": failed[:10]})
    _log(Path(a.log), rec)
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
