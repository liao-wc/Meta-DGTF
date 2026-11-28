# -*- coding: utf-8 -*-
"""Meta-DGTF 本地混合链路 · 一键部署/状态/回退（Round 3）。

用法：
    python scripts/hybrid_deploy.py --status
    python scripts/hybrid_deploy.py --activate
    python scripts/hybrid_deploy.py --deactivate

--activate 只做两件事：
  1. 写 dgtf_memory/hybrid_chain_mode.json（App 进程下一条请求生效，免重启）；
  2. 跑一次 hybrid_chain_watchdog.py --once（缺 8080/8081/8774 才拉起）。
不写 dgtf_config.yaml，不改 .env，不碰 8772/8773（local_chain 守护）。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "dgtf_app") not in sys.path:
    sys.path.insert(0, str(ROOT / "dgtf_app"))
PY = ROOT / "local_model" / "envs" / "dgtf_llm_env" / "Scripts" / "python.exe"


def _status() -> dict:
    # 本脚本不是 App 进程；显式模拟 App 作用域，状态才反映部署文件的实际效果。
    import os
    os.environ["DGTF_HYBRID_DEPLOY"] = "1"
    from dgtf_app import hybrid_ecosystem as we
    s = we.status(refresh=True)
    return {"mode": s.get("mode"), "ok": s.get("ok"),
            "compat": {k: s["compatibility"][k] for k in
                       ("legacy_ready", "hybrid_ready", "sa_ready",
                        "blocking", "hybrid_blocking")},
            "checklist": [(i["id"], i["ok"]) for i in s["checklist"]],
            "selection": (s["readings"].get("selection") or {}).get("upstream"),
            "retrieval": {k: (s["readings"].get("retrieval") or {}).get(k)
                          for k in ("available", "gpu_ok", "via")}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Meta-DGTF local hybrid deploy")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--status", action="store_true")
    g.add_argument("--activate", action="store_true")
    g.add_argument("--deactivate", action="store_true")
    ap.add_argument("--policy", default="balanced",
                    choices=("quality", "latency", "balanced"))
    args = ap.parse_args(argv)
    from dgtf_app import hybrid_chain as hc
    if args.deactivate:
        hc.clear_deploy()
        print(json.dumps({"ok": True, "action": "deactivate",
                          "mode": hc.mode()}, ensure_ascii=False))
        return 0
    if args.activate:
        state = hc.set_deploy("hybrid", auto=True, policy=args.policy,
                              upstream="legacy", global_overlay=True,
                              note="hybrid_deploy.py activate")
        tick = subprocess.run(
            [str(PY), str(ROOT / "scripts" / "hybrid_chain_watchdog.py"),
             "--once"], cwd=str(ROOT), capture_output=True, text=True,
            timeout=300, encoding="utf-8", errors="replace")
        try:
            actions = json.loads(tick.stdout or "{}").get("actions", [])
        except Exception:
            actions = []
        print(json.dumps({"ok": True, "action": "activate", "state": state,
                          "watchdog_actions": actions,
                          "status": _status()}, ensure_ascii=False, indent=1))
        return 0
    print(json.dumps({"ok": True, "action": "status", "state": hc.deployment(),
                      "status": _status()}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
