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
    files = subprocess.run(["git", "ls-files"], cwd=str(ROOT),
                           capture_output=True, text=True).stdout.splitlines()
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
