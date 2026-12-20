#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CADF blind review contract (API-only).

背景：2.11.263 起盲评 UI 卡片已按设计删除（旧数据集 30 题里 28 题两侧答案一字不差，
零信息量），接口保留给外部脚本（见 server.py `_cadf_blind_next` 注释）。
旧版脚本还在找已删除的 DOM（#sa-cadf-blind-box / _cadfBlindCase），永远超时失败。

本检查改为验证当前契约（不依赖浏览器）：
  - GET  /api/super_agent/cadf/blind/next 出题成功，且只出「两侧答案不同」的有效题；
  - POST /api/super_agent/cadf/blind/vote 记票后 stats.votes +1；
  - 回滚本次自动化测试票（截断 votes.jsonl 回 before 行数），人工统计不被污染。
"""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(
    encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()


def api(path, method="GET", data=None, timeout=30):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    votes_path = ROOT / "dgtf_memory" / "cadf_blind_votes.jsonl"
    try:
        before_lines = (votes_path.read_text(encoding="utf-8").splitlines()
                        if votes_path.is_file() else [])
    except Exception:
        before_lines = []
    try:
        nxt = api("/api/super_agent/cadf/blind/next")
        before = nxt.get("stats") or {}
        check("cadf_blind.api_next",
              nxt.get("ok") and bool(nxt.get("case_id") is not None)
              and bool(nxt.get("question"))
              and bool(nxt.get("option_a")) and bool(nxt.get("option_b")),
              {"case_id": nxt.get("case_id"), "pool": nxt.get("pool"),
               "rows": nxt.get("rows"), "error": nxt.get("error")})
        check("cadf_blind.discriminative",
              str(nxt.get("option_a") or "") != str(nxt.get("option_b") or "")
              and int(nxt.get("pool") or 0) >= 1, nxt.get("case_id"))
        vote = api("/api/super_agent/cadf/blind/vote", method="POST",
                   data={"case_id": str(nxt.get("case_id") or ""),
                         "choice": "A"})
        after = {}
        for _ in range(20):
            if int((vote.get("stats") or {}).get("votes") or 0) >= int(
                    before.get("votes") or 0) + 1:
                break
            time.sleep(0.2)
            after = api("/api/super_agent/cadf/blind/next").get("stats") or {}
        else:
            after = api("/api/super_agent/cadf/blind/next").get("stats") or {}
        if not after:
            after = vote.get("stats") or {}
        check("cadf_blind.vote_recorded",
              vote.get("ok")
              and int(after.get("votes") or 0) == int(before.get("votes") or 0) + 1,
              {"before": before, "after": after, "case": nxt.get("case_id")})
        # 自动化验收票不进入人工盲评统计：截断回 before 行数。
        try:
            lines = (votes_path.read_text(encoding="utf-8").splitlines()
                     if votes_path.is_file() else [])
            if len(lines) > len(before_lines):
                votes_path.write_text(
                    "\n".join(lines[:len(before_lines)])
                    + ("\n" if before_lines else ""), encoding="utf-8")
        except Exception:
            pass
        restored = api("/api/super_agent/cadf/blind/next").get("stats") or {}
        check("cadf_blind.rollback",
              int(restored.get("votes") or 0) == int(before.get("votes") or 0),
              {"before": before.get("votes"), "restored": restored.get("votes")})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
