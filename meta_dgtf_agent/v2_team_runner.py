# -*- coding: utf-8 -*-
"""App 侧 V2 团队运行器（独立子进程，隔离 V1 主链与主 dgtf_v2）。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ENGINE = HERE / "_engine"
if not (ENGINE / "dgtf_v2").is_dir():
    ENGINE = ROOT / "dgtf_engine"
for _p in (str(ROOT), str(ROOT / "dgtf_engine")):
    if _p not in sys.path:
        sys.path.append(_p)
sys.path.insert(0, str(ENGINE))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--question", required=True)
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--max-tokens", type=int, default=0)
    ap.add_argument("--max-wall", type=float, default=0.0)
    ap.add_argument("--checkpoint", default="")
    args = ap.parse_args()
    try:
        from dgtf_v2.runtime import V2LLM
        from dgtf_v2.execution_plane import V2StandaloneLayerExecutor
        from meta_dgtf_agent.executors import V2StandaloneExecutorAdapter
        from meta_dgtf_agent.team import StatefulChainTeam

        config = {
            "api": {"timeout": 120, "max_retries": 1},
            "web_search": {"enabled": False},
            "scheduler": {"v2": {"prompt_chain": False,
                                 "layer_internal": False}},
            "actions": {"all_v2": False},
            "runtime": {"web": "off", "thinking": "off"},
        }
        llm = V2LLM(config, root=ROOT, thinking="disabled")
        ex = V2StandaloneLayerExecutor(llm, use_v1_prompts=False,
                                       guard_retry=True, prompt_chain=True)
        adapter = V2StandaloneExecutorAdapter(
            ex, {"0": 1, "1": 1, "both": 1, "all": 1})
        ckpt = (Path(args.checkpoint) if args.checkpoint
                else ROOT / "dgtf_memory" / "agent_console" / "v2_runner_team.json")
        team = StatefulChainTeam(
            {p: adapter for p in ("0", "1", "both", "all")},
            rounds=max(1, min(6, int(args.rounds or 1))),
            max_tokens=max(0, int(args.max_tokens or 0)),
            max_wall_seconds=max(0.0, float(args.max_wall or 0)),
            checkpoint_path=ckpt,
        )
        out = team.run(args.question)
        print(json.dumps({
            "ok": bool((out.get("total") or {}).get("status") == "done"),
            "schema": "meta_dgtf_agent.v2_team_runner.v1",
            "team": out,
            "usage": {"calls": int(getattr(llm, "total_calls", 0) or 0),
                      "tokens": int(getattr(llm, "total_tokens", 0) or 0)},
        }, ensure_ascii=False))
        return 0
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc(file=sys.stderr)
        print(json.dumps({"ok": False,
                          "error": "%s: %s" % (type(exc).__name__, exc)},
                         ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
