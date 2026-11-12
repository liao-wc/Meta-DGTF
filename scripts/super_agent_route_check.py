# -*- coding: utf-8 -*-
"""校验统一 Super Agent 的路由分类（关键词 + 本地模型）。"""
import json
import ssl
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def post(path, data):
    req = urllib.request.Request(
        BASE + path + "?t=" + TOKEN, data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def route(text):
    return (post("/api/super_agent/route", {"text": text}) or {}).get("route") or {}


def main():
    cases = [
        ("你好", "local"),
        ("读取文件列表并统计数量", "v2"),
        ("检查项目代码并修复 bug", "v2"),
    ]
    out = {"ok": False, "cases": []}
    ok = True
    for text, want in cases:
        r = route(text)
        row = {"text": text, "want": want,
               "mode": r.get("mode"), "source": r.get("source"),
               "reason": r.get("reason"),
               "ok": r.get("mode") == want}
        out["cases"].append(row)
        ok = ok and row["ok"]
    # 复杂任务不应落到 local；允许 v2 或 team。
    complex_route = route("从多个角度全面调研这个架构并给出报告")
    out["complex"] = complex_route
    ok = ok and complex_route.get("mode") in ("v2", "team")
    out["ok"] = ok
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
