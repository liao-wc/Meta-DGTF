#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清理 C 盘 Temp 中本项目测试/自动化产生的旧临时目录（默认 2 天前）。

只处理固定前缀，避免误删正在用的文件；目录用 rmtree，遇到占用/权限问题跳过。
计划任务：DGTF_CleanC_Temp（2026-11-25 03:00 一次性，StartWhenAvailable）。
"""
from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
import time
from pathlib import Path

TEMP = Path(r"C:\Users\18432\AppData\Local\Temp")
LOG = Path(r"D:\Meta-DGTF-道生三阶模型\tmp\cleanup_c_temp.log")
PREFIXES = (
    "sa_deliver_", "sa_", "scoped_dir", "tmp", "rp_test_", "rp2_",
    "agent_daemon_", "dgtf", "edge_sa_ui", "msedge_url_fetcher",
    "msedge_chrome_Unpacker", "ab_guard_", "native_policy_", "sd_",
    "app_", "meta_", "mut_", "outside_", "cadf_",
)
SKIP = ("dsh-", "dsh-spill", "agent-harness-product-", "workbuddy", "msedgeedge_", "rp_test_", "rp2_")


def _log(msg: str) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def _lp(p: str) -> str:
    return p if p.startswith("\\\\?\\") else "\\\\?\\" + p


def _onerr(func, path, exc) -> None:
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        pass


def _is_reparse(p: Path) -> bool:
    try:
        st = os.lstat(p)
        return bool(getattr(st, "st_file_attributes", 0) & 0x400)
    except OSError:
        return True


def _remove(path: str) -> bool:
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(_lp(path), onexc=_onerr)
        else:
            os.unlink(_lp(path))
        return True
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=2.0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    cutoff = time.time() - args.days * 86400
    targets = []
    try:
        entries = list(os.scandir(TEMP))
    except OSError as exc:
        _log(f"ERROR cannot scan {TEMP}: {exc}")
        return 1
    for e in entries:
        name = e.name
        low = name.lower()
        if any(low.startswith(s) for s in SKIP):
            continue
        if not any(name.startswith(p) for p in PREFIXES):
            continue
        # ★ 2026-12-13：`tmp` 前缀太通用（Python tempfile.mkdtemp 产物统一叫
        #   tmpXXXXXXXX），换台机器就可能清掉别的程序的临时目录。
        #   本机实测 13862 个 tmp* 里全是本项目判据的沙盒（内含 dgtf_memory +
        #   sample.py），但那是"本机成立、换机不成立"的假设。这里加内容校验：
        #   只有确实含 dgtf_memory 子目录的才清 —— 只会少删，不会多删。
        if name.startswith("tmp"):
            try:
                if not os.path.isdir(os.path.join(e.path, "dgtf_memory")):
                    continue
            except OSError:
                continue
        try:
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        if st.st_mtime >= cutoff:
            continue
        targets.append((e.path, st.st_size if not e.is_dir(follow_symlinks=False) else 0))
    _log(f"start days={args.days} targets={len(targets)} dry_run={args.dry_run}")
    if args.dry_run:
        for p, _ in targets[:50]:
            print("WOULD", p)
        _log(f"dry_run done targets={len(targets)}")
        return 0
    deleted = 0
    errors = 0
    for p, _ in targets:
        if _remove(p):
            deleted += 1
        else:
            errors += 1
    _log(f"done deleted={deleted} errors={errors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
