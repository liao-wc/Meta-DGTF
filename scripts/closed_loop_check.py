# -*- coding: utf-8 -*-
"""四者闭环验收：引擎生成 / 治理决策 / App 证据 / DSH 可用性 / 自学习。"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    from dgtf_super_agent.src.closed_loop import run
    out = run("四者闭环验收：请用一句话回答 1+1 等于几？", execute_dsh=False)
    checks = [
        ("engine_answer", bool((out.get("engine") or {}).get("answer"))),
        ("engine_done", str((out.get("engine") or {}).get("status")) == "done"),
        ("governance", bool((out.get("governance") or {}).get("executor"))),
        ("app_evidence", Path((out.get("app") or {}).get("latest_file") or "").is_file()),
        ("dsh_checked", "available" in (out.get("dsh") or {})),
        ("learning", bool((out.get("learning") or {}).get("recorded"))),
    ]
    failed = [n for n, ok in checks if not ok]
    doc = {"ok": not failed, "checks": {n: ok for n, ok in checks},
           "failed": failed, "result": out}
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
