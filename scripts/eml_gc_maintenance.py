# -*- coding: utf-8 -*-
"""EML 热记忆定期归档（周任务用）：跑 gc_memory + 只保留最新 N 份备份。

为什么需要它：
  · dgtf_memory/native/memory.jsonl 是追加型 EML 湖，实测 8 天涨到 88MB；
  · 项目自带的 gc_memory 只把「旧 episodic」追加进 memory.archive.jsonl，
    semantic 永不删除（语义历史不丢），适合定期跑；
  · 但 gc_memory 每次会留一份整文件 .bak —— 11-19/11-20 的 4 份旧备份
    共 85MB 一直没人清。本脚本跑完 GC 后只保留最新 --keep-baks 份。

用法：
    python scripts/eml_gc_maintenance.py --dry-run
    python scripts/eml_gc_maintenance.py
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.arch.eml_maintenance import gc_memory  # noqa: E402


def _log(path: Path, rec: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=str(ROOT / "dgtf_memory" / "native" / "memory.jsonl"))
    ap.add_argument("--keep-last", type=int, default=500)
    ap.add_argument("--keep-days", type=float, default=7.0)
    ap.add_argument("--keep-baks", type=int, default=1)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--log", default=str(ROOT / "tmp" / "eml_gc.log"))
    a = ap.parse_args()
    path = Path(a.path)
    started = time.time()
    out = gc_memory(path, keep_days=a.keep_days, keep_last=a.keep_last,
                    dry_run=bool(a.dry_run), backup=not a.dry_run)
    pruned = []
    if not a.dry_run:
        try:
            baks = sorted(path.parent.glob(path.name + ".*.bak"),
                          key=lambda p: p.stat().st_mtime, reverse=True)
            for b in baks[max(1, int(a.keep_baks)):]:
                try:
                    b.unlink()
                    pruned.append(b.name)
                except OSError:
                    pass
        except OSError:
            pass
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "elapsed_s": round(time.time() - started, 1),
           "path": str(path), "dry_run": bool(a.dry_run),
           "gc": out, "pruned_baks": pruned, "pruned_n": len(pruned)}
    _log(Path(a.log), rec)
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
