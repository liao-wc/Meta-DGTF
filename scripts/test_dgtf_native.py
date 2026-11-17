# -*- coding: utf-8 -*-
"""DGTF native architecture gate: original LayerScheduler/JumpStack/contracts."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.dgtf_arch import engine as arch_engine  # noqa: E402
from dgtf_super_agent.src.dgtf_native import run_native  # noqa: E402
from dgtf_super_agent.src.dgtf_native.executor import ReferenceExecutor  # noqa: E402


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="dgtf_native_gate_"))
    try:
        q = "请分析该方案的优势与风险，并给出最终决策"
        out = run_native(q, ctx={"route": ["0", "1", "both", "all"],
                                 "run_id": "native-gate"},
                         executor=ReferenceExecutor(suspensions_n=1, tension_n=1),
                         root=root)
        trace = list((out.get("layer_scheduler") or {}).get("trace") or [])
        actions = [str(x.get("action")) for x in trace]
        frames = dict(out.get("frames") or {})
        checks = {
            "status_done": out.get("status") == "done",
            "all_layers": set(out.get("results") or {}) == {"0", "1", "both", "all"},
            "state_jump": "jump_request" in actions,
            "frames_root_done": bool(frames.get("root_done")),
            "frame_jump_trace": any(x.get("action") == "jump_layer"
                                    for x in (frames.get("trace") or [])),
            "frame_return_trace": any(x.get("action") == "return_layer"
                                      for x in (frames.get("trace") or [])),
            "contract_ok": all(isinstance(v, dict)
                               for v in (out.get("results") or {}).values()),
        }
        plan = {"engine": "dgtf_native",
                "request": {"task": q},
                "route": ["0", "1", "both", "all"],
                "dispatch_plan": {}, "budget": {}}
        eng = arch_engine.run_engine(plan, None, {
            "route": ["0", "1", "both", "all"],
            "native_executor": ReferenceExecutor(),
            "run_id": "native-gate-engine"}, emit=None)
        checks["engine_adapter"] = (eng.get("name") == "dgtf_native"
                                    and bool(eng.get("ok"))
                                    and bool((eng.get("meta") or {}).get("native")))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        print("DGTF NATIVE FAIL: " + ",".join(bad))
        return 1
    print("DGTF NATIVE PASS (8 checks: state/jump/frames/contracts/engine)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
