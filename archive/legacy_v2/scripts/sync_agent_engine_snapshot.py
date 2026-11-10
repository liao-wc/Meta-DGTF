# -*- coding: utf-8 -*-
r"""同步 Agent 独立 V2 运行时快照（仅供 App 控制台 v2 后端使用）。

默认：
    源：D:\Meta-DGTF-道生三阶模型-Agent\dgtf_engine\dgtf_v2
    目标：<root>\meta_dgtf_agent\_engine\dgtf_v2

只复制非 tests_*.py 的源码；--check 不写，只报告差异。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = Path(os.getenv("DGTF_AGENT_SOURCE")
                   or r"D:\Meta-DGTF-道生三阶模型-Agent") / "dgtf_engine" / "dgtf_v2"
DST = ROOT / "meta_dgtf_agent" / "_engine" / "dgtf_v2"


def _hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(DEFAULT_SRC))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--prune", action="store_true")
    args = ap.parse_args()
    src = Path(args.src)
    if not src.is_dir():
        print("source missing:", src)
        return 2
    files = {p.name: p for p in src.glob("*.py")
             if p.is_file() and not p.name.startswith("tests_")}
    added, updated, same = [], [], []
    for name, sp in sorted(files.items()):
        dp = DST / name
        if not dp.is_file():
            added.append(name)
        elif _hash(sp) != _hash(dp):
            updated.append(name)
        else:
            same.append(name)
    extras = []
    if DST.is_dir():
        extras = sorted(p.name for p in DST.glob("*.py")
                        if p.is_file() and p.name not in files)
    changed = added or updated
    print("src=", src)
    print("dst=", DST)
    print("added=%d updated=%d same=%d extras=%d changed=%s"
          % (len(added), len(updated), len(same), len(extras),
             bool(changed)))
    for label, rows in (("ADD", added), ("UPDATE", updated), ("EXTRA", extras)):
        for name in rows[:20]:
            print(" ", label, name)
    if args.check or not changed:
        return 0 if not changed else 1
    DST.mkdir(parents=True, exist_ok=True)
    for name in added + updated:
        shutil.copy2(files[name], DST / name)
    if args.prune and extras:
        for name in extras:
            (DST / name).unlink()
    print("synced", len(added) + len(updated), "files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
