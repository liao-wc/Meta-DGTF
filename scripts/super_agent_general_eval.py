#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Super Agent 通用能力评测（多类别抽样）。

通过统一入口 /api/super_agent/unified/run 跑多类任务，校验结果是否包含期望标记，
输出 docs/super_agent_general_eval_latest.json，作为“通用 AGI 定位”的量化证据。

用法：
  python scripts/super_agent_general_eval.py
  python scripts/super_agent_general_eval.py --timeout 240
"""
import argparse
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()
OUT = ROOT / "docs" / "super_agent_general_eval_latest.json"


def _token():
    # 每次请求都重读：App 重启会轮换口令，缓存旧 token 会 401。
    try:
        return (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        return ""


def _health_ok(timeout_s=90):
    end = time.time() + max(5, int(timeout_s))
    while time.time() < end:
        try:
            with urllib.request.urlopen(BASE + "/api/health?t=" + _token(),
                                        context=CTX, timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(2.0)
    return False

CASES = [
    ("math", "请只回复：17 + 28 = ?", ["45"]),
    ("code", "请用 Python 计算 (3+4)*5，最后只回复结果数字", ["35"]),
    ("file_tool", "读取 dgtf_memory/config.json，只回复这个文件是否存在（存在/不存在）", ["存在", "config.json"]),
    ("planning", "分两步：第一步想 2，第二步想 3，最后只回复 23", ["23"]),
    ("writing", "请只回复：通用智能体", ["通用智能体"]),
]


def req(path, data=None, timeout=30, retries=3):
    last = None
    for i in range(max(1, int(retries))):
        try:
            url = BASE + path + ("&" if "?" in path else "?") + "t=" + _token()
            body = None
            headers = {}
            if data is not None:
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                headers["Content-Type"] = "application/json"
            r = urllib.request.Request(url, data=body, headers=headers,
                                       method=("POST" if data is not None else "GET"))
            with urllib.request.urlopen(r, context=CTX, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i + 1 < retries:
                _health_ok(45)
                time.sleep(1.5 * (i + 1))
    raise last


def run_case(category, task, expects, timeout_s):
    t0 = time.time()
    row = {"category": category, "task": task, "ok": False,
           "expects": expects, "kind": "", "mode": "",
           "status": "", "elapsed_s": 0.0, "final_head": ""}
    try:
        run = (req("/api/super_agent/unified/run",
                   {"task": task, "mode": "auto"}) or {}).get("run") or {}
        run_id = str(run.get("id") or "")
        row["run_id"] = run_id
        row["kind"] = str(run.get("kind") or "")
        deadline = time.time() + max(30, int(timeout_s))
        latest = {}
        while time.time() < deadline:
            time.sleep(2.0)
            latest = (req("/api/super_agent/unified/status") or {}).get("latest") or {}
            # 只认自己这次 run：并发会话会覆盖全局 latest，不能张冠李戴。
            if run_id and str(latest.get("id") or "") != run_id:
                continue
            if str(latest.get("status") or "") not in ("running", "queued"):
                break
        final = str(latest.get("final") or "")
        row["status"] = str(latest.get("status") or "")
        row["mode"] = str(latest.get("mode") or "")
        row["final_head"] = final[:200]
        row["ok"] = (row["status"] == "done"
                      and any(e in final for e in expects))
    except Exception as exc:  # noqa: BLE001
        row["error"] = type(exc).__name__ + ": " + str(exc)[:200]
    row["elapsed_s"] = round(time.time() - t0, 1)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=float, default=240)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    rows = [run_case(c, t, e, args.timeout) for c, t, e in CASES]
    passed = sum(1 for r in rows if r["ok"])
    doc = {"ok": passed == len(rows), "schema": "meta_dgtf.super_agent_general_eval.v1",
           "timestamp": time.time(), "passed": passed, "total": len(rows),
           "accuracy": round(passed / max(1, len(rows)), 3), "cases": rows}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: doc[k] for k in ("ok", "passed", "total", "accuracy")},
                     ensure_ascii=False))
    for r in rows:
        print(("[PASS] " if r["ok"] else "[FAIL] ") + r["category"],
              r["kind"], r["mode"], str(r["elapsed_s"]) + "s", r["final_head"][:60])
    print("report=" + str(out))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
