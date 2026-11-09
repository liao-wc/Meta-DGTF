# -*- coding: utf-8 -*-
"""DSH/App 侧调用 Agent HTTP 服务的示例 CLI。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from meta_dgtf_agent.client import AgentClient


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8790")
    ap.add_argument("--token", default="")
    ap.add_argument("--question", required=True)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    c = AgentClient(args.url, token=args.token)
    print(json.dumps(c.health(), ensure_ascii=False))
    job = c.run(args.question, resume=args.resume)
    print(json.dumps(job, ensure_ascii=False, indent=2))
    return 0 if job.get("status") == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
