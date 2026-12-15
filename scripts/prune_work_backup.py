# -*- coding: utf-8 -*-
"""清理 evals/work_backup 下的历史工程任务备份，只保留最新 N 份。

背景（2026-12-16 实测）：chat_orchestrator._engineering_task 每次 copytree
整份 evals/work 到 work_backup/<YYYYMMDD_HHMMSS> 且从不清理，累计 185 份、
>60 万文件，把任何递归扫描拖到数分钟（app_system_check 曾因此卡死）。
新代码已在任务结束（成功/回滚成功）后删本次备份；本脚本处理历史存量。

用法：
  python scripts/prune_work_backup.py --keep 3          # 仅预览（默认）
  python scripts/prune_work_backup.py --keep 3 --apply  # 真删，保留最新 3 份
安全：
  - 只认 work_backup 直接子目录且名字严格匹配 YYYYMMDD_HHMMSS；
  - 只保留按名字排序最新的 keep 份，其余删除；
  - 结果写 docs/reports/work_backup_prune_latest.json 留痕。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKUP_DIR = ROOT / "dgtf_memory" / "evals" / "work_backup"
OUT = ROOT / "docs" / "reports" / "work_backup_prune_latest.json"
NAME_RE = re.compile(r"^\d{8}_\d{6}$")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=int, default=3)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json-out", default=str(OUT))
    a = ap.parse_args(argv)
    if a.keep < 0:
        ap.error("--keep 必须 >= 0")
    base = BACKUP_DIR.resolve()
    if not base.is_dir():
        print("SKIP: work_backup 不存在：%s" % base)
        return 0
    dirs = []
    for p in base.iterdir():
        if p.is_dir() and not p.is_symlink() and NAME_RE.match(p.name):
            dirs.append(p)
    dirs.sort(key=lambda p: p.name)
    keep = dirs[-a.keep:] if a.keep > 0 else []
    drop = dirs[:len(dirs) - len(keep)]
    print(json.dumps({"dir": str(base), "total": len(dirs),
                      "keep": [p.name for p in keep],
                      "to_delete": len(drop),
                      "apply": bool(a.apply)}, ensure_ascii=False))
    deleted, failed = [], []
    if a.apply:
        for p in drop:
            try:
                # 二次校验：仍在 base 内且命名合法
                rp = p.resolve()
                if rp.parent != base or not NAME_RE.match(rp.name):
                    raise RuntimeError("unexpected path: %s" % rp)
                shutil.rmtree(rp)
                deleted.append(p.name)
            except Exception as exc:  # noqa: BLE001
                failed.append({"name": p.name,
                               "error": "%s: %s" % (type(exc).__name__, exc)})
            if len(deleted) % 20 == 0 and deleted:
                print("  deleted %d/%d ..." % (len(deleted), len(drop)))
    out = {"schema": "dgtf.work_backup_prune.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "apply": bool(a.apply), "keep": a.keep,
           "total": len(dirs), "kept": [p.name for p in keep],
           "deleted": len(deleted), "deleted_names": deleted,
           "failed": failed}
    if a.json_out:
        op = Path(a.json_out)
        if not op.is_absolute():
            op = ROOT / op
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                      encoding="utf-8")
        print("manifest ->", op)
    print("DONE kept=%d deleted=%d failed=%d" %
          (len(keep), len(deleted), len(failed)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
