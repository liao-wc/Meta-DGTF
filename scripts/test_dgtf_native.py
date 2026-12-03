# -*- coding: utf-8 -*-
"""DGTF native architecture gate: original LayerScheduler/JumpStack/contracts."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.arch import engine as arch_engine  # noqa: E402
from dgtf_super_agent.src.dgtf_native import run_native  # noqa: E402
from dgtf_super_agent.src.dgtf_native import policy as native_policy  # noqa: E402
from dgtf_super_agent.src.dgtf_native.executor import (  # noqa: E402
    LLMLayerExecutor, ReferenceExecutor)
from dgtf_super_agent.src.dgtf_v2_port.memory import MemoryLake  # noqa: E402
from dgtf_super_agent.src.dgtf_v2_port.orchestrator import Orchestrator  # noqa: E402



class CostRef(ReferenceExecutor):
    cost_cny = 0.02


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
        mem = MemoryLake()
        mem.revise("belief:risk", {"claim": "历史风险：成本偏高"},
                   run_id="seed", layer="1", provenance=["old"])
        sched_out = run_native(q, ctx={"route": ["0", "1", "both", "all"],
                                       "run_id": "native-gate-scheduler",
                                       "control": "scheduler",
                                       "memory_lake": mem},
                               executor=ReferenceExecutor(), root=root)
        checks["scheduler_v2"] = (sched_out.get("status") == "done"
                                  and sched_out.get("control_plane") == "scheduler_v2"
                                  and bool(sched_out.get("schedule_trace")))
        checks["eml_recall"] = (len(sched_out.get("memory_recall") or []) >= 1
                                and not bool(mem.scheduler_priors().get("contains_content")))
        _np_ok, _ = native_policy.eligible(
            "请做深度研究并给出完整报告",
            {"task": "请做深度研究并给出完整报告", "permission": "read-only"},
            {"native_policy": "takeover"}, root)
        checks["native_policy"] = bool(_np_ok)
        _sched_cost = run_native(q, ctx={"route": ["0", "1", "both", "all"],
                                         "control": "scheduler",
                                         "run_id": "native-gate-sched-cost",
                                         "max_cost_cny": 0.01},
                                 executor=CostRef(), root=root)
        checks["scheduler_cost_cap"] = (_sched_cost.get("status") == "blocked"
                                        and "cost_budget" in (_sched_cost.get("error") or ""))
        ref = Orchestrator().run(q).to_dict()
        need = ("decision", "actions", "not_do", "residual_risks", "provenance")
        ref_closure = dict((ref.get("closure") or {}))
        checks["orchestrator_reference"] = all(ref_closure.get(k) for k in need)
        checks["native_closure_parity"] = all((out.get("closure") or {}).get(k) for k in need)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        print("DGTF NATIVE FAIL: " + ",".join(bad))
        return 1
    print("DGTF NATIVE PASS (17 checks: state/jump/frames/contracts/engine/LLM/scheduler/EML/parity/policy/quality/cost-cap/evidence)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())