# -*- coding: utf-8 -*-
"""SA next-action planner: turn audit/journal/current blockers into a plan."""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dgtf_memory" / "self" / "next_actions.json"


def _dsh_mcp_gate():
    """DSH MCP 重启门状态：批准记录 + 重启后验证回执。"""
    import json as _j
    base = ROOT / "dgtf_memory"
    approved = (base / "dsh_mcp_restart_approval.json").is_file()
    verified_p = base / "dsh_mcp_restart_verified.json"
    if verified_p.is_file():
        try:
            _v = _j.loads(verified_p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            _v = {}
        if _v.get("ok") is True and _v.get("status") == "verified":
            return {"id": "dsh_mcp_restart", "priority": 3, "status": "done",
                    "owner": "sa",
                    "title": "已重启并验证 sa_* MCP 工具进入工具列表",
                    "verified_at": _v.get("verified_at_iso") or ""}
        return {"id": "dsh_mcp_restart", "priority": 3,
                "status": "config_verified_tool_missing", "owner": "sa",
                "title": "DSH 主进程/配置已验证，但会话工具列表尚未加载 sa_*",
                "why": "需要新会话工具直证或修复 profile 加载"}
    if approved:
        return {"id": "dsh_mcp_restart", "priority": 3,
                "status": "approved_waiting_restart", "owner": "user",
                "title": "已批准：等待外部关闭/重开 DSH 后自动验证 sa_* MCP",
                "why": "重启运行中的 DSH 会中断当前会话，需外部窗口操作"}
    return {"id": "dsh_mcp_restart", "priority": 3, "status": "pending",
            "owner": "user",
            "title": "重启 DSH 后确认 sa_* MCP 工具进入工具列表"}


def build(write: bool = True) -> dict:
    from dgtf_engine.sa import capability_audit, learning_agenda
    from dgtf_super_agent.src import douyin_publisher, self_kernel
    audit = capability_audit.brief()
    facts = (learning_agenda.get_facts().get("facts") or {})
    try:
        dstate = douyin_publisher.state("next_actions_publisher")
    except Exception:
        dstate = {}
    try:
        journal = self_kernel.journal(8)
    except Exception:
        journal = []
    actions = []
    day3_ready = False
    try:
        _d3 = ROOT / "docs" / "reports" / "douyin_day3_real_video_20261124.json"
        if _d3.is_file():
            _d3d = json.loads(_d3.read_text(encoding="utf-8"))
            day3_ready = bool(_d3d.get("gate_pass"))
    except Exception:
        day3_ready = False
    day2_pub = {}
    try:
        _dp = ROOT / "docs" / "reports" / "douyin_day2_published_20261124.json"
        if _dp.is_file():
            day2_pub = json.loads(_dp.read_text(encoding="utf-8"))
    except Exception:
        day2_pub = {}
    if day2_pub.get("published"):
        d3v2 = {}
        try:
            _p3 = ROOT / "docs" / "reports" / "douyin_day3_v2_real_video_20261124.json"
            if _p3.is_file():
                d3v2 = json.loads(_p3.read_text(encoding="utf-8"))
        except Exception:
            d3v2 = {}
        d3_status = "scheduled" if d3v2.get("gate_pass") else "waiting_review"
        d3_title = ("Day 03 v2 已过门禁，计划 2026-11-25 20:30" if d3v2.get("gate_pass")
                    else "Day 03 已备，等今天这条审核结果后再发")
        actions += [
            {"id": "post_data", "priority": 2, "status": "done", "owner": "sa",
             "title": "已读取第一条作品数据：播放 0 / 点赞 0 / 评论 0"},
            _dsh_mcp_gate(),
            {"id": "day3_content", "priority": 4, "status": d3_status, "owner": "sa",
             "title": d3_title},
        ]
    else:
        if dstate.get("sms"):
            actions.append({"id": "day2_sms", "priority": 0, "status": "blocked",
                            "owner": "user", "title": "抖音本人短信验证 Day 02",
                            "why": "平台要求本人操作，SA 不代填验证码"})
        if dstate.get("post_page") and not dstate.get("sms"):
            actions.append({"id": "day2_status", "priority": 1, "status": "ready",
                            "owner": "sa", "title": "读取 Day 02 审核状态并记录"})
        day2_block = bool(dstate.get("sms"))
        actions += [
            {"id": "post_data", "priority": 2,
             "status": "blocked" if day2_block else "pending", "owner": "sa",
             "blocked_by": ("day2_sms" if day2_block else ""),
             "title": "读取第一条作品数据（播放/完播/互动）并写入记忆"},
            _dsh_mcp_gate(),
            {"id": "day3_content", "priority": 4,
             "status": ("waiting_day2" if day2_block else ("ready" if day3_ready else "pending")),
             "owner": "sa", "blocked_by": ("day2_sms" if day2_block else ""),
             "title": ("Day 03 真实屏幕版已过门禁，等 Day 02 收尾后发布" if day3_ready
                       else "按真实录屏 + AI 标识 + 3秒动作准备 Day 03")},
        ]
    for k in audit.get("missing") or []:
        actions.append({"id": "gap:" + k, "priority": 5, "status": "pending",
                        "owner": "sa", "title": "补齐能力缺口 " + k})
    out = {"ok": True, "schema": "dgtf.next_actions.v1",
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "audit": {"score": audit.get("score"), "missing": audit.get("missing")},
           "douyin": {"sms": dstate.get("sms"), "post_page": dstate.get("post_page")},
           "facts": len(facts), "journal": journal[-5:],
           "actions": actions}
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def summary(max_age_s: int = 300) -> dict:
    p = OUT
    if p.is_file():
        try:
            if (time.time() - p.stat().st_mtime) <= max(1, int(max_age_s)):
                d = json.loads(p.read_text(encoding="utf-8"))
                return {"ok": True, "actions": d.get("actions") or [],
                        "audit": d.get("audit"), "douyin": d.get("douyin")}
        except Exception:
            pass
    return build(write=True)


__all__ = ["build", "summary"]
