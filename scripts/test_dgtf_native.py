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
from dgtf_super_agent.src.dgtf_native.executor import (  # noqa: E402
    LLMLayerExecutor, ReferenceExecutor)



class FakeLLM:
    def __init__(self):
        self.total_tokens = 0
        self.calls = 0

    def complete(self, system, user, json_mode=False):
        import json
        self.calls += 1
        self.total_tokens += 5
        if "DGTF 0 层" in system:
            return json.dumps({"aspect_map": [
                {"id": "A1", "aspect": "方面", "polarity": "阳",
                 "novelty": 0.5, "evidence": "gate"}],
                "suspensions": [], "probe_queue": [], "novelty_curve": [0.5]})
        if "DGTF 1 层" in system:
            return json.dumps({"answer_set": [
                {"id": "Q1", "question": "q", "label": "decidable",
                 "answer": "gate answer", "citations": ["A1"],
                 "confidence": 0.7}], "abstentions": [], "coverage": 1.0,
                "citations": ["A1"], "debt_set": []})
        if "DGTF both 层" in system:
            return json.dumps({"synthesis": "gate synthesis",
                "argument_graph": {"claims": [], "attacks": [],
                                   "defeated": [], "undecided": []},
                "tension_set": [], "defeated_claims": []})
        return json.dumps({"decision": "gate closure",
            "actions": [{"owner": "o", "deadline": "d",
                         "acceptance": "a", "rollback": "r"}],
            "not_do": ["n"], "residual_risks": ["r"],
            "provenance": ["gate"], "confidence": 0.5})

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
        llm = FakeLLM()
        llm_out = run_native(q, ctx={"route": ["0", "1", "both", "all"],
                                     "run_id": "native-gate-llm"},
                             executor=LLMLayerExecutor(llm=llm), root=root)
        checks["llm_contract_run"] = (llm_out.get("status") == "done"
                                      and llm_out.get("closure", {}).get("decision")
                                      == "gate closure")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        print("DGTF NATIVE FAIL: " + ",".join(bad))
        return 1
    print("DGTF NATIVE PASS (9 checks: state/jump/frames/contracts/engine/LLM)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())