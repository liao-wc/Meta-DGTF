# -*- coding: utf-8 -*-
"""Meta-DGTF-Agent CLI：dry-run 内核 / HTTP serve。"""
from __future__ import annotations

import argparse
import json

from .adapters import V2PlaneBridge
from .contracts import AgentGoal
from .kernel import AgentKernel
from .memory import JsonlMemory
from .runtime import DryRunExecutor
from .scheduler import Budget


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Meta-DGTF-Agent kernel")
    ap.add_argument("--goal", default="")
    ap.add_argument("--checkpoint", default=".agent_state/checkpoint.json")
    ap.add_argument("--events", default=".agent_state/events.jsonl")
    ap.add_argument("--memory", default=".agent_state/memory.jsonl")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--max-steps", type=int, default=8)
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8790)
    args = ap.parse_args(argv)
    if args.serve:
        from .server import AgentHTTPServer
        srv = AgentHTTPServer((args.host, args.port), DryRunExecutor(),
                              state_dir=".agent_state")
        print("Meta-DGTF-Agent HTTP:", "http://%s:%s" % (args.host, args.port),
              flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    if not args.goal:
        ap.error("--goal is required unless --serve")
    plan = V2PlaneBridge.build_plan(AgentGoal(question=args.goal,
                                              max_steps=args.max_steps))
    kernel = AgentKernel(
        DryRunExecutor(), plan,
        memory=JsonlMemory(args.memory),
        budget=Budget(max_steps=args.max_steps),
        checkpoint_path=args.checkpoint,
        event_path=args.events,
    )
    state = kernel.resume() if args.resume else kernel.run()
    print(json.dumps(state.to_dict(), ensure_ascii=False, indent=2))
    return 0 if state.status.value == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
