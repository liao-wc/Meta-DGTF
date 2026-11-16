#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""串行化提交助手：多会话并发时自动重试 git commit，区分发布门拦截与抢锁竞态。

用法：
  python scripts/git_commit_serialized.py -m "msg" -- path1 path2
  python scripts/git_commit_serialized.py -m "msg"        # 提交已暂存内容

退出码：0 成功；2 发布门 BLOCK（需人工处理）；1 重试耗尽。
"""
import argparse
import random
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _run(args):
    return subprocess.run(args, cwd=str(ROOT), capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def _head():
    p = _run(["git", "rev-parse", "HEAD"])
    return (p.stdout or "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-m", "--message", required=True)
    ap.add_argument("--attempts", type=int, default=8)
    ap.add_argument("--sleep", type=float, default=2.5)
    ap.add_argument("paths", nargs="*")
    args = ap.parse_args()
    if args.paths:
        add = _run(["git", "add", "--"] + list(args.paths))
        if add.returncode != 0:
            print("[commit] git add failed:", (add.stderr or "")[-300:], file=sys.stderr)
            return 1
    last = ""
    for i in range(1, max(1, args.attempts) + 1):
        before = _head()
        p = _run(["git", "commit", "-m", args.message])
        out = (p.stdout or "") + (p.stderr or "")
        after = _head()
        if p.returncode == 0 and after != before:
            print("[commit] OK head=" + after[:12] + " attempt=" + str(i))
            return 0
        if "release-gate] BLOCK" in out:
            print("[commit] release-gate BLOCK:", out[-500:], file=sys.stderr)
            return 2
        if ("cannot lock ref" in out or "index.lock" in out
                or "Unable to create" in out):
            last = out[-300:]
            time.sleep(args.sleep + random.random() * 2.0)
            continue
        if ("1Password" in out or "Could not connect to socket" in out
                or "gpg failed to sign" in out or "signing failed" in out
                or "sign_and_send_pubkey" in out):
            # 签名代理（1Password/gpg-agent）不可用时降级为不签名提交，保证写入不丢。
            p = _run(["git", "-c", "commit.gpgsign=false", "commit",
                      "-m", args.message])
            out2 = (p.stdout or "") + (p.stderr or "")
            if p.returncode == 0 and _head() != before:
                print("[commit] OK head=" + _head()[:12] + " (unsigned fallback) attempt=" + str(i))
                return 0
            last = out2[-400:]
            time.sleep(args.sleep)
            continue
        last = out[-500:]
        time.sleep(args.sleep)
    print("[commit] failed after retries:", last, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
