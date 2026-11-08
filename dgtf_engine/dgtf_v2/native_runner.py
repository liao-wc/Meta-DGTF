# -*- coding: utf-8 -*-
"""V2 standalone 运行器（B 收口）。

完全不实例化 MetaDGTF / V1 preflight / V1 layer runner：
V2LLM → V2ExecutionPlane → V2StandaloneLayerExecutor → V2AnswerComposer → pack/md。
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _safe_name(q: str, n: int = 20) -> str:
    s = "".join(c for c in str(q or "") if c not in r'\/:*?"<>|').strip()
    return s[:n] or "run"


def _markdown(doc: dict) -> str:
    q = doc.get("question") or ""
    a = ((doc.get("quality") or {}).get("answer_summary") or {}).get("answer") or ""
    lines = ["# Meta-DGTF V2 standalone", "", "**问题**：" + q, "",
             "**执行平面**：v2 standalone", "**层顺序**：" +
             " → ".join((doc.get("v2_execution") or {}).get("order") or []), "",
             "## 答案", "", a, "", "## 四层读数", ""]
    for e in ("0", "1", "both", "all"):
        v = (doc.get("views") or {}).get(e)
        if isinstance(v, dict):
            lines.append("- %s：%s" % (e, str(v.get("rendered") or v.get("collision") or "")[:300]))
    lines += ["", "## 质量", "",
              "- answer_quality：" + str((doc.get("quality") or {}).get("answer_quality")),
              "- answer_ready：" + str((doc.get("quality") or {}).get("answer_ready")),
              "- 说明：V2 composer 组装，未做外部事实核验。"]
    return "\n".join(lines) + "\n"


def run(question: str, cfg: dict, *, run_id: str = "") -> dict:
    from dgtf_v2.execution_plane import (V2AnswerComposer, V2ExecutionPlane,
                                         V2RunPlan, V2StandaloneLayerExecutor)
    from dgtf_v2.runtime import V2LLM
    q = str(question or "").strip()
    if not q:
        raise ValueError("空题不跑")
    rid = str(run_id or datetime.now().strftime("%Y%m%d_%H%M%S"))
    llm = V2LLM(cfg, ROOT)
    order = ["1", "0", "1", "both", "all"]
    plan = V2RunPlan(question=q, order=order,
                     rounds={e: 1 for e in set(order)},
                     stop="four_layers_done", policy="dialectic")
    plane = V2ExecutionPlane(V2StandaloneLayerExecutor(llm))
    out = plane.run(plan)
    views = dict(out.results)
    composed = V2AnswerComposer().compose(q, views, policy="dialectic")
    qobj = {
        "flags": [],
        "flags_normalized": True,
        "answer_ready": False,
        "answer_quality": "unverified",
        "answer_ready_reason": "V2 standalone：已组装，未做外部事实核验",
        "answer_source": "v2_composer",
        "answer_status": "v2_composed_unverified",
        "answer_summary": {
            "answer": composed["answer"],
            "answer_ready": False,
            "answer_quality": "unverified",
            "answer_source": "v2_composer",
            "answer_status": "v2_composed_unverified",
            "answer_contract": composed.get("answer_audit") or {},
        },
        "coverage": 0.0,
    }
    doc = {
        "id": rid,
        "run_id": rid,
        "question": q,
        "route": ["0", "1", "both", "all"],
        "rounds": dict(plan.rounds),
        "execution_plane": "v2",
        "v2_execution": {
            "schema": out.schema, "execution_plane": "v2",
            "order": list(out.order), "rounds": dict(out.rounds),
            "stop": out.stop, "policy": out.policy,
            "layer_executor": "v2_standalone",
            "note": "B closure: V2 standalone runner; no V1 engine/preflight/layer runner",
        },
        "views": views,
        "pools": {},
        "quality": qobj,
        "answer_summary": dict(qobj["answer_summary"]),
        "answer_source": "v2_composer",
        "answer_status": "v2_composed_unverified",
        "v2_answer": composed,
        "route_answer_audit": composed.get("answer_audit") or {},
        "route_answer_contract": {},
        "llm_calls": int(llm.total_calls),
        "llm_tokens": int(llm.total_tokens),
        "api_usage": dict(llm.api_usage, prompt_tokens=llm.prompt_tokens,
                          completion_tokens=llm.completion_tokens,
                          total_tokens=llm.total_tokens),
        "question_hash": __import__("hashlib").sha256(
            q.encode("utf-8")).hexdigest()[:16],
        "provenance": {"engine_version": "V2.4.1", "run_id": rid,
                       "python": os.sys.version.split()[0],
                       "execution_plane": "v2_standalone"},
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    out_dir = Path(str((cfg.get("output") or {}).get("save_dir") or "outputs"))
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = "%s_%s" % (stamp, _safe_name(q))
    (out_dir / (base + ".packed.json")).write_text(
        json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / (base + ".md")).write_text(_markdown(doc), encoding="utf-8")
    doc["_saved_base"] = base
    return doc


def run_cli(question: str, cfg: dict, args=None) -> int:
    rid = str(getattr(args, "run_id", "") or "") if args is not None else ""
    doc = run(question, cfg, run_id=rid)
    print("完成 | %d 次 LLM | %d tokens" % (doc["llm_calls"], doc["llm_tokens"]))
    print("📁 已保存: %s.packed.json" % doc["_saved_base"])
    return 0
