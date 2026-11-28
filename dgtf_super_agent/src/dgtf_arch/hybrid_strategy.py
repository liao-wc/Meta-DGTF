# -*- coding: utf-8 -*-
"""混合系统打法：统一选路、回退顺序与停止规则。

四条臂：
- deterministic：fast_plan / 模板 / 脚本，先走确定性。
- engine：DGTF 11 层 / DNT 证据门 / verifier，负责可信执行与验收。
- local：llama 8080 / Forge 8081 本地规划与推理。
- cloud：外部 API / DSH，作为本地不可用或质量不足时的后手。

原则：确定性优先、证据先行、本地优先、云为后手、每轮可停。
"""
from __future__ import annotations

import hashlib
import re

ARMS = {
    "deterministic": "fast_plan / 模板 / 脚本",
    "engine": "DGTF 11层 / DNT / verifier",
    "local": "llama8080 / Forge8081 本地规划",
    "cloud": "外部 API / DSH 后手",
}

_DETERMINISTIC = re.compile(
    r"(运行命令|执行命令|创建文件|读取文件|删除文件|修复.+替换为|"
    r"打开\s*(?:https?|file)://|填写\s*[#.]|点击\s*[#.]|"
    r"(?:TOdo|TODO|FIXME).*扫描|巡检|检查\s*DSH|截屏|截图)")


def _env_bool(name: str, default: bool = True) -> bool:
    import os
    raw = str(os.getenv(name, "")).strip().lower()
    if not raw:
        return default
    return raw not in ("0", "false", "no", "off")


def _enabled(ctx: dict) -> dict:
    ctx = dict(ctx or {})
    return {
        "local": bool(ctx.get("local_ready",
                           _env_bool("DGTF_HYBRID_LOCAL_READY", True))),
        "cloud": bool(ctx.get("cloud_ready",
                           _env_bool("DGTF_HYBRID_CLOUD_READY", True))),
        "dsh": bool(ctx.get("dsh_ready",
                         _env_bool("DGTF_HYBRID_DSH_READY", True))),
    }


def plan(task: str, ctx: dict = None, state: dict = None) -> dict:
    t = str(task or "")
    ctx = dict(ctx or {})
    state = dict(state or {})
    dnt = dict(state.get("dnt") or {})
    evidence = list(state.get("evidence") or ctx.get("evidence") or [])
    en = _enabled(ctx)
    arms = []
    if (str(dnt.get("state") or "") in ("undecided", "pending")
            and not evidence):
        mode = "evidence_first"
        arms = ["engine", "deterministic", "local", "cloud"]
    elif _DETERMINISTIC.search(t):
        mode = "deterministic_first"
        arms = ["deterministic", "engine", "local", "cloud"]
    elif ctx.get("open_ended") or any(k in t for k in ("研究", "分析", "规划", "方案", "设计")):
        mode = "local_first"
        arms = ["engine", "local", "cloud", "deterministic"]
    else:
        mode = "engine_first"
        arms = ["engine", "local", "cloud", "deterministic"]
    ordered = []
    for arm in arms:
        if arm in ("local", "cloud") and not en.get(arm):
            continue
        ordered.append({"arm": arm, "role": ARMS.get(arm, ""),
                        "available": True})
    if not ordered:
        ordered = [{"arm": "engine", "role": ARMS["engine"], "available": True}]
    stop = {"rule": "evidence_sufficient", "novelty_patience": 2,
            "max_rounds": 3}
    if mode == "evidence_first":
        stop["rule"] = "evidence_before_write"
    out = {"schema": "meta_dgtf.hybrid_strategy.v1", "mode": mode,
           "arms": ordered, "stop": stop,
           "task_hash": hashlib.sha256(t.encode("utf-8", "replace")).hexdigest()[:16],
           "first_arm": ordered[0]["arm"],
           "fallback_policy": "local_first_cloud_last",
           "note": "确定性优先、证据先行、本地优先、云为后手"}
    return out


def summary(p: dict) -> str:
    p = dict(p or {})
    arms = ",".join(str(x.get("arm")) for x in (p.get("arms") or []))
    return "%s | %s | stop=%s" % (p.get("mode"), arms,
                                  (p.get("stop") or {}).get("rule"))
