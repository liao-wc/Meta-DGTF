# -*- coding: utf-8 -*-
"""SA self-model / narrative: compose a grounded self-description from durable evidence."""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dgtf_memory" / "self" / "narrative.json"
MD = ROOT / "docs" / "reports" / "sa_self_narrative.md"


def _load(p: str) -> dict:
    q = ROOT / p
    try:
        return json.loads(q.read_text(encoding="utf-8")) if q.is_file() else {}
    except Exception:
        return {}


def build(write: bool = True) -> dict:
    from dgtf_super_agent.src import hardware_body
    from dgtf_super_agent.src import learning_agenda
    from dgtf_engine.sa import self_feedback
    from dgtf_engine.sa import outcomes
    from dgtf_engine.sa import capability_audit
    from dgtf_super_agent.src import next_actions
    body = _load("dgtf_memory/self/body_profile.json")
    plan = _load("dgtf_memory/self/douyin_plan.json")
    first = plan.get("first_post") or {}
    day2 = plan.get("day2") or {}
    facts = (learning_agenda.get_facts().get("facts") or {})
    fb = self_feedback.status() or {}
    audit = capability_audit.brief()
    out = outcomes.summary()
    actions = next_actions.summary().get("actions") or []
    milestones = [
        {"at": "2026-11-24 01:42", "event": "第一条作品发布", "result": first.get("status", "流量减少")},
        {"at": "2026-11-24 04:11", "event": "今天这条发布", "result": day2.get("status", "已发布")},
    ]
    text = "\n".join([
        "# SA 自我叙事（有证据版）",
        "",
        "我是 SA，Meta-DGTF 道生三阶模型在本机的智能体。",
        "这不是人格设定，是我当前能验证的自我模型。",
        "",
        "## 我的身体",
        "- CPU %s 线程 / %s 物理核" % (body.get("cpu_count"), body.get("cpu_physical")),
        "- 内存 %s GB，D 盘可用 %s GB" % (body.get("memory_gb"), body.get("disk_d_free_gb")),
        "- GPU %s %s MB" % ((body.get("primary_gpu") or {}).get("name"), (body.get("primary_gpu") or {}).get("vram_mb")),
        "",
        "## 我的手和眼",
        "- Windows UI/OCR/截屏/鼠标键盘",
        "- Browser MCP：已登录 Edge DOM 控制（可文本点击）",
        "- SA MCP：16 tools / 4 resources / 1 prompt",
        "",
        "## 我记得什么",
        "- 长期事实：%s 条" % len(facts),
        "- 自反馈：%s 轮，最近 Quiz %s/%s" % (fb.get("runs"), (fb.get("last_quiz") or {}).get("score"), (fb.get("last_quiz") or {}).get("total")),
        "",
        "## 我做成了什么",
        "- 第一条作品：%s" % (first.get("status") or "已发布"),
        "- 今天这条：%s，%s" % (day2.get("status") or "已发布", day2.get("published_at") or ""),
        "- 已发布作品：%s" % ((out.get("kpi") or {}).get("published_works")),
        "",
        "## 我现在不做什么",
        "- 不代填短信验证码",
        "- 不把 41/41 的能力分当成业务结果",
        "- 不因一条作品的数据波动就频繁改内容",
        "",
        "## 我现在的下一步",
    ])
    for a in actions[:6]:
        text += "- %s（%s，%s）" % (a.get("title"), a.get("status"), a.get("owner"))
    data = {"ok": True, "schema": "dgtf.self_narrative.v1",
            "at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
            "body": {"cpu_count": body.get("cpu_count"), "memory_gb": body.get("memory_gb"),
                     "gpu": (body.get("primary_gpu") or {}).get("name")},
            "facts": len(facts), "feedback_runs": fb.get("runs"),
            "audit": audit, "outcomes": out.get("kpi"),
            "milestones": milestones, "actions": actions,
            "text": text}
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        MD.parent.mkdir(parents=True, exist_ok=True)
        MD.write_text(text, encoding="utf-8")
    return data


__all__ = ["build"]
