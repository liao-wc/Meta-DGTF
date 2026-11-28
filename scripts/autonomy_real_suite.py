# -*- coding: utf-8 -*-
"""Run a small real autonomy suite through the App API and report statuses."""
from __future__ import annotations

import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()
GOALS_FILE = ROOT / "dgtf_memory" / "autonomy" / "goals.json"

GOALS = [
    ("[suite] TODO 扫描", "扫描仓库 TODO/FIXME 并输出清单", {"done"}),
    ("[suite] DSH 巡检", "检查 DSH RPC 与守护状态并给出结果", {"done"}),
    ("[suite] 写运行探针",
     "创建 tools/sa_suite_probe.py，内容：print('SUITE_OK')\n"
     "并运行命令：python tools/sa_suite_probe.py", {"done"}),
    ("[suite] 写报告文件",
     "创建 docs/reports/sa_suite_note.md，内容：SA 自主套件文件写入验证",
     {"done"}),
    ("[suite] 修补探针",
     "修复 tools/sa_suite_probe.py：把「print('SUITE_OK')」"
     "替换为「print('SUITE_OK_PATCHED')」", {"done"}),
    ("[suite] 运行修补后探针",
     "运行命令：python tools/sa_suite_probe.py", {"done"}),
    ("[suite] 失败回收用例",
     "修复 tools/does_not_exist_xyz.py：把「A」替换为「B」",
     {"failed", "blocked"}),
]


def _post(action: str, extra: dict | None = None) -> dict:
    body = {"action": action}
    body.update(extra or {})
    req = urllib.request.Request(
        BASE + "/api/autonomy?t=" + TOKEN,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=30) as r:
        return json.loads(r.read().decode())


def _goal(gid: str) -> dict:
    try:
        data = json.loads(GOALS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}
    for g in data.get("goals") or []:
        if str(g.get("id")) == gid:
            return g
    return {}


def main() -> int:
    # 幂等：重置探针与报告 fixture，避免上一轮/并行状态污染。
    for rel in ("tools/sa_suite_probe.py",
                "docs/reports/sa_suite_note.md"):
        try:
            (ROOT / rel).unlink()
        except FileNotFoundError:
            pass
    results = []
    for title, objective, expected in GOALS:
        r = _post("add_goal", {"title": title, "objective": objective,
                               "priority": 1})
        gid = str((r.get("goal") or {}).get("id") or "")
        if not gid:
            results.append({"title": title, "status": "add_failed",
                            "error": str(r)[:200]})
            continue
        _post("run_once")
        deadline = time.time() + 240
        g = {}
        _ticks = 0
        while time.time() < deadline:
            time.sleep(3)
            g = _goal(gid)
            if str(g.get("status")) in ("done", "failed", "blocked"):
                break
            if str(g.get("status")) in ("pending", "") and _ticks < 8:
                _post("run_once")
                _ticks += 1
        results.append({
            "title": title, "id": gid, "status": g.get("status") or "timeout",
            "attempts": g.get("attempts"),
            "last_error": str(g.get("last_error") or "")[:300],
            "expected": sorted(expected),
            "matched": str(g.get("status")) in expected,
        })
        print(json.dumps(results[-1], ensure_ascii=False), flush=True)
    ok = sum(1 for x in results if x.get("matched"))
    out = {"ok": ok == len(results), "passed": ok, "total": len(results),
           "results": results}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
