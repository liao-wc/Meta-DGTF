# -*- coding: utf-8 -*-
"""SA daily brief: account + memory + capability + blockers in one page."""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(p: str) -> dict:
    q = ROOT / p
    try:
        return json.loads(q.read_text(encoding="utf-8")) if q.is_file() else {}
    except Exception:
        return {}


def build(write: bool = True) -> dict:
    from dgtf_engine.sa import outcomes
    from dgtf_engine.sa import memory_maintenance
    from dgtf_engine.sa import capability_audit
    from dgtf_engine.sa import next_actions
    out = outcomes.summary()
    mem = memory_maintenance.report(write=False)
    audit = capability_audit.brief()
    actions = next_actions.summary().get("actions") or []
    day2 = _load("docs/reports/douyin_day2_published_20261124.json")
    brief = {
        "schema": "dgtf.daily_brief.v1",
        "date": time.strftime("%Y-%m-%d"),
        "at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "account": {
            "published": (out.get("kpi") or {}).get("published_works"),
            "today_work": day2.get("title"),
            "today_status": day2.get("status"),
            "today_published_at": day2.get("published_at"),
            "first_post": (out.get("first_post") or {}).get("metrics"),
        },
        "memory": {"facts": mem.get("facts"), "missing_evidence": mem.get("missing_evidence"),
                   "duplicates": mem.get("duplicate_value_groups")},
        "capability": {"score": audit.get("score"), "passed": audit.get("passed"),
                       "total": audit.get("total"), "missing": audit.get("missing")},
        "actions": [{"id": a.get("id"), "status": a.get("status"), "title": a.get("title")} for a in actions[:8]],
    }
    lines = [
        "# SA 日报 " + brief["date"],
        "",
        "## 账号",
        "- 已发布作品：%s" % brief["account"]["published"],
        "- 今天这条：%s（%s，%s）" % (brief["account"]["today_work"], brief["account"]["today_status"], brief["account"]["today_published_at"]),
        "- 第一条数据：%s" % json.dumps(brief["account"]["first_post"] or {}, ensure_ascii=False),
        "",
        "## 记忆",
        "- 长期事实：%s" % brief["memory"]["facts"],
        "- 缺证据：%s" % brief["memory"]["missing_evidence"],
        "- 重复值：%s 组" % brief["memory"]["duplicates"],
        "",
        "## 能力",
        "- 审计：%s/%s，%s 分" % (brief["capability"]["passed"], brief["capability"]["total"], brief["capability"]["score"]),
        "- 缺口：%s" % (", ".join(brief["capability"]["missing"] or []) or "无"),
        "",
        "## 下一步",
    ]
    for a in brief["actions"]:
        lines.append("- %s（%s）" % (a["title"], a["status"]))
    brief["text"] = "\n".join(lines)
    if write:
        p = ROOT / "docs" / "reports" / ("sa_daily_brief_" + time.strftime("%Y%m%d") + ".md")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(brief["text"], encoding="utf-8")
    return brief


__all__ = ["build"]
