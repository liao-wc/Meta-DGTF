# -*- coding: utf-8 -*-
"""Meta-DGTF-Agent CLI：dry-run / 真实 V2 / HTTP serve。"""
from __future__ import annotations

import argparse
import json

from .adapters import V2PlaneBridge
from .contracts import AgentGoal
from .kernel import AgentKernel
from .memory import JsonlMemory


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Meta-DGTF-Agent kernel")
    ap.add_argument("--goal", default="")
    ap.add_argument("--checkpoint", default=".agent_state/checkpoint.json")
    ap.add_argument("--events", default=".agent_state/events.jsonl")
    ap.add_argument("--memory", default=".agent_state/memory.jsonl")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--max-steps", type=int, default=8)
    ap.add_argument("--backend", choices=("dry", "v2"), default="dry")
    ap.add_argument("--team", action="store_true")
    ap.add_argument("--team-rounds", type=int, default=2)
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8790)
    args = ap.parse_args(argv)

    executor = None
    if args.backend == "v2":
        from .runtime_factory import build_v2_step_executor
        executor, _llm = build_v2_step_executor()
    else:
        from .runtime import DryRunExecutor
        executor = DryRunExecutor()

    team_runner = None
    if args.team:
        from .team import StatefulChainTeam
        if args.backend == "v2":
            phase_execs = {p: executor for p in ("0", "1", "both", "all")}
        else:
            from .runtime import DryRunExecutor
            phase_execs = {p: DryRunExecutor() for p in ("0", "1", "both", "all")}
        team_runner = StatefulChainTeam(
            phase_execs, rounds=args.team_rounds,
            checkpoint_path=".agent_state/team_chain.json")

    if args.goal and team_runner is not None:
        print(json.dumps(team_runner.run(args.goal), ensure_ascii=False, indent=2))
        return 0

    if args.serve:
        from .server import AgentHTTPServer
        srv = AgentHTTPServer((args.host, args.port), executor,
                              state_dir=".agent_state",
                              team_runner=team_runner)
        print("Meta-DGTF-Agent HTTP:", "http://%s:%s" % (args.host, args.port),
              "backend=" + args.backend, flush=True)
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
        executor, plan,
        memory=JsonlMemory(args.memory),
        checkpoint_path=args.checkpoint,
        event_path=args.events,
        on_step=lambda *a, **k: None,
    )
    state = kernel.resume() if args.resume else kernel.run()
    print(json.dumps(state.to_dict(), ensure_ascii=False, indent=2))
    return 0 if state.status.value == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
