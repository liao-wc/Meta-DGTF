# -*- coding: utf-8 -*-
"""Standalone Super Agent V2 main-chain demo/CLI (no DGTF production chain)."""
import argparse
import json
import sys
from pathlib import Path

from .v2_mainchain import SuperAgentV2MainChain


def demo_executor(lane, context):
    task = str(context.get("task") or "")
    return {"output": "[lane %s] %s" % (lane, task),
            "status": "done",
            "closure": {"lane": lane},
            "tool_events": 0}


def demo_review(answer):
    if "lane 0" in answer and "lane all" in answer:
        return "复核通过：四层输出齐全，任务已完成。"
    return "复核未通过：四层输出不完整。"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Super Agent V2 standalone main chain")
    ap.add_argument("task", nargs="?", default="演示任务")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--self-review", action="store_true")
    args = ap.parse_args(argv)
    chain = SuperAgentV2MainChain(args.task)
    out = chain.run(demo_executor, demo_review if args.self_review else None)
    path = chain.persist(Path(args.out) / (out["run_id"] + ".json"))
    print(json.dumps({"ok": out["status"] == "done",
                      "run_id": out["run_id"], "status": out["status"],
                      "lanes": [x["lane"] for x in out["lanes"]],
                      "chars": len(out["answer"]),
                      "saved": path}, ensure_ascii=False))
    return 0 if out["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
