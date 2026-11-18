# -*- coding: utf-8 -*-
"""DGTF 完整架构契约：层、阶段、schema、数据形状。

本模块只有常量和纯构造函数，不做 IO、不导入 App/引擎。
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from pathlib import Path

SCHEMA = "meta_dgtf.super_agent.architecture.v1"
AUDIT_SCHEMA = "meta_dgtf.super_agent.audit.v1"
STAGE_SCHEMA = "meta_dgtf.super_agent.audit_stage.v1"
DECISION_SCHEMA = "meta_dgtf.super_agent.oracle.v1"
OUTPUT_SCHEMA = "meta_dgtf.super_agent.output.v1"
ENGINE_SCHEMA = "meta_dgtf.super_agent.engine.v1"
PUBLICATION_SCHEMA = "meta_dgtf.super_agent.publication.v1"
ACCEPTANCE_SCHEMA = "meta_dgtf.super_agent.acceptance.v1"
EXTERNAL_SCHEMA = "meta_dgtf.super_agent.external.v1"

# DGTF 完整架构的 11 层（与 docs/完整架构图_DGTF_当前版本.md 对齐）
LAYERS = (
    {"id": "0", "title": "哲学", "module": "dgtf_arch.philosophy",
     "contract": "道不可完全符号化；模型只是可道之道；不教条"},
    {"id": "1", "title": "符号与方法", "module": "dgtf_arch.symbolic",
     "contract": "0 / 1 / ing / & / all；四路线；小螺旋+大螺旋；checkpoint/paused/resume/stop"},
    {"id": "2", "title": "交互", "module": "dgtf_arch.interface",
     "contract": "Web / API / CLI 的统一请求与响应投影"},
    {"id": "3", "title": "编排", "module": "dgtf_arch.orchestrator",
     "contract": "大螺旋选路 / 换路 / resume；只计划不执行"},
    {"id": "4", "title": "oracle 决策", "module": "dgtf_arch.oracle",
     "contract": "need → family；任务需求 + 当前状态 → layer/path/policy"},
    {"id": "5", "title": "引擎", "module": "dgtf_arch.engine",
     "contract": "四层执行 / 父子帧 / 停止契约 / ckpt / engine_bridge"},
    {"id": "6", "title": "输出调度", "module": "dgtf_arch.output",
     "contract": "collect/select/synthesize/constrain/verify/render/staging"},
    {"id": "7", "title": "发布前审计", "module": "dgtf_arch.audit",
     "contract": "输入前/后、运行中、输出前、输出后五段审计"},
    {"id": "8", "title": "产物发布", "module": "dgtf_arch.publication",
     "contract": "md/packed/ckpt/audit 侧车；staging → 审计 → 发布/阻止"},
    {"id": "9", "title": "发布后验收", "module": "dgtf_arch.acceptance",
     "contract": "acceptance / fidelity / claims；不改写答案"},
    {"id": "10", "title": "外部验证", "module": "dgtf_arch.external",
     "contract": "人类签署 / 外部标签 / AI 审核；人类签署最高权"},
)
LAYER_IDS = tuple(x["id"] for x in LAYERS)
LAYER_BY_ID = {x["id"]: x for x in LAYERS}

STAGE_IDS = ("pre_input", "post_input", "runtime", "pre_output", "post_output")
STAGE_TITLES = {
    "pre_input": "输入前",
    "post_input": "输入后",
    "runtime": "运行中",
    "pre_output": "输出前",
    "post_output": "输出后",
}
AUDIT_STATUS = ("pass", "warn", "fail")
LAYER_STATUS = ("executed", "skipped", "error", "legacy")
EXTERNAL_STATUS = ("pass", "partial", "fail", "unverified")
AUTHORITY_ORDER = ("deterministic_rubric", "ai_dual_review",
                   "external_benchmark", "human_signoff")
# 真正的 L5 适配器只剩三个。
ADAPTER_NAMES = ("dgtf_native", "kernel_engine", "dry")
# 旧名字保留为 route intent，由 dgtf_native 的 chat/tools intent 或
# kernel_engine 兼容承接；它们不再对应独立适配器。
LEGACY_ENGINE_INTENTS = ("backend_chain", "agent_loop", "dgtf_engine")
ENGINE_NAMES = ADAPTER_NAMES + LEGACY_ENGINE_INTENTS

_RUN_ID_RE = re.compile(r"[^A-Za-z0-9_-]+")


def default_root() -> Path:
    """仓库根目录（dgtf_super_agent/src/dgtf_arch/contracts.py → parents[3]）。"""
    return Path(__file__).resolve().parents[3]


def sanitize_run_id(raw: str) -> str:
    """只允许 [A-Za-z0-9_-]，防止产物目录被路径注入。"""
    text = _RUN_ID_RE.sub("_", str(raw or "").strip())[:80].strip("_")
    if not text:
        text = "sa-" + uuid.uuid4().hex[:12]
    return text


def new_run_id() -> str:
    return "sa-" + uuid.uuid4().hex[:12]


def layer_result(layer: str, status: str = "skipped", reason: str = "",
                 summary: str = "", ms: int = 0, **extra) -> dict:
    lid = str(layer)
    meta = LAYER_BY_ID.get(lid) or {"id": lid, "title": lid, "module": ""}
    if status not in LAYER_STATUS:
        status = "skipped"
    out = {"layer": lid, "title": meta["title"], "module": meta["module"],
           "status": status, "reason": str(reason or ""),
           "summary": str(summary or "")[:1200], "ms": int(ms or 0)}
    out.update(extra or {})
    return out


def new_arch(run_id: str, task: str) -> dict:
    return {
        "schema": SCHEMA,
        "run_id": str(run_id),
        "task": str(task or "")[:4000],
        "status": "running",
        "legacy": False,
        "degraded": False,
        "disabled": False,
        "layers": [],
        "decision": {},
        "stages": {},
        "engine": {},
        "output": {},
        "audit": {"status": "warn", "checks": 0, "blocking": False},
        "publication": {"published": False, "dir": "", "files": [],
                        "blocked": False},
        "acceptance": {"status": "blocked", "replay_key": ""},
        "external": {"status": "unverified",
                     "authority": "deterministic_rubric",
                     "human_signoff_required": True},
        "artifacts": [],
        "events": [],
        "created_at": 0.0,
        "finished_at": 0.0,
    }


def decision_record(need: str, family: str, engine: str, chain,
                    route, budget: dict, why, confidence: float,
                    action: str = "decide", plan=None) -> dict:
    return {
        "schema": DECISION_SCHEMA,
        "need": str(need or ""),
        "family": str(family or ""),
        "engine": str(engine or ""),
        "chain": [str(x) for x in (chain or [])],
        "route": [str(x) for x in (route or [])],
        "budget": dict(budget or {}),
        "why": [str(x) for x in (why or [])],
        "confidence": round(float(confidence or 0.0), 3),
        "action": str(action or "decide"),
        "plan": dict(plan or {}),
    }


def audit_report(stage: str, checks) -> dict:
    rows = [dict(x) for x in (checks or []) if isinstance(x, dict)]
    statuses = [str(x.get("status") or "warn") for x in rows]
    status = "fail" if "fail" in statuses else (
        "warn" if "warn" in statuses else "pass")
    return {"schema": STAGE_SCHEMA, "stage": str(stage),
            "title": STAGE_TITLES.get(str(stage), str(stage)),
            "status": status, "checks": rows}


def json_dumps(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1)


def digest(data) -> str:
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()