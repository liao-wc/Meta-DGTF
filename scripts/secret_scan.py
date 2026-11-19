#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fail when tracked files contain likely plaintext API keys."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAT = re.compile(r"sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|"
                 r"webhook/[A-Za-z0-9]{20,}")
ALLOW = ("docs/",)


def main():
    # ★ 20261118：原实现 text=True 用本地编码（cp936）解码 git 输出，仓库里
    #   任何非 GBK 文件名都会让读线程抛 UnicodeDecodeError → stdout=None →
    #   整个扫描恒失败（本轮 App 系统检查的硬失败根因）。改用 -z + UTF-8 解码。
    try:
        proc = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT),
                              capture_output=True, timeout=120)
    except Exception as exc:  # noqa: BLE001
        print("tracked_secret_scan_error=%s: %s" % (type(exc).__name__, exc))
        return 2
    raw = proc.stdout or b""
    if not raw and proc.returncode != 0:
        print("tracked_secret_scan_error=git ls-files rc=%s" % proc.returncode)
        return 2
    files = [x for x in raw.decode("utf-8", "replace").split("\0") if x]
    hits = []
    for rel in files:
        if rel.startswith(ALLOW) or not rel.endswith((".py", ".js", ".json",
                                                       ".yaml", ".yml",
                                                       ".env", ".md", ".txt")):
            continue
        p = ROOT / rel
        try:
            if not p.is_file() or p.stat().st_size > 2_000_000:
                continue
            t = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if PAT.search(t):
            hits.append(rel)
    print("tracked_secret_hits=%d" % len(hits))
    for h in hits[:20]:
        print("HIT", h)
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
