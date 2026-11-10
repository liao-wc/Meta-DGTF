# -*- coding: utf-8 -*-
"""Run the standalone Super-Agent V2 main chain on a workspace (no DGTF engine)."""
import argparse
import json
from pathlib import Path

from .v2_chain_tools import make_workspace_executor, structural_review
from .v2_mainchain import SuperAgentV2MainChain


def run_workspace_chain(task, root=".", out_dir="runs", self_review=True):
    chain = SuperAgentV2MainChain(task)
    executor = make_workspace_executor(root)
    snapshot = chain.run(executor, structural_review if self_review else None)
    path = chain.persist(Path(out_dir) / (snapshot["run_id"] + ".json"))
    return snapshot, path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Super-Agent V2 standalone workspace chain")
    ap.add_argument("task", nargs="?", default="检查工作区")
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--no-review", action="store_true")
    args = ap.parse_args(argv)
    snap, path = run_workspace_chain(args.task, args.root, args.out,
                                     self_review=not args.no_review)
    print(json.dumps({"run_id": snap["run_id"], "status": snap["status"],
                      "lanes": [x["lane"] for x in snap["lanes"]],
                      "saved": path}, ensure_ascii=False))
    return 0 if snap["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
