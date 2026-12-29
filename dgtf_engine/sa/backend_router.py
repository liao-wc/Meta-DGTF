# -*- coding: utf-8 -*-
"""SA 多后端意图路由（V0.16.0 起）。

目标：不再只按固定 quality/cost 排链，而是按任务意图把 12 个后端放到
最合适的位置，并用熔断状态做只读过滤，避免反复撞已知不可用后端。

本模块只做纯函数/只读文件：
- detect_intents(task, ctx) -> {"intents":[...], "primary":str}
- circuit_blocked_names(root, task_cls) -> set[str]（只读 backend_circuit.json）
- INTENT_MATRIX：后端 × 意图亲和度表（供后续评分迭代使用）
"""
from __future__ import annotations

import json
import re
from pathlib import Path

WEB_NAMES = ("deepseek_web", "workbuddy_web")

# 实时/联网意图：需要外部新鲜信息，本地模型无法凭参数回答。
_FRESH_PATTERNS = (
    r"(今天|今日|现在|当前|实时|最新|最近|本周|今年).{0,8}"
    r"(天气|气温|新闻|热搜|股价|汇率|价格|金价|油价|比分|赛况|"
    r"版本|政策|消息|发生|发布|行情|大赛|票房)",
    r"(查一下|查一查|搜一下|搜索一下|帮我查|联网|网上搜|百度|google)",
    r"(天气怎么样|热搜|股价|汇率|比分|最新版本)",
)
_CODE_SIGNALS = ("代码", "文件", "仓库", "readme", ".py", "函数", "报错",
                 "bug", "测试", "脚本", "模块", "类", "接口")
_CTX_SIGNALS = ("我", "刚才", "之前", "上面", "名字", "记得", "对话", "聊天")
_MISSION_WORDS = ("巡检", "状态", "体检", "自主", "待办", "检查",
                  "mission", "运行情况", "运行状态")
_RESEARCH_WORDS = ("用引擎", "引擎跑", "跑引擎", "引擎研究",
                   "深度研究", "全面研究")
_DESKTOP_WORDS = ("dsh", "harness", "隔离会话", "外部会话", "浏览器",
                  "browser", "gui", "桌面", "截图", "点击", "子代理",
                  "subagent", "多步", "项目分析", "分析当前项目",
                  "代码修复", "修复代码", "重构", "复杂任务")

# 后端 → 意图亲和度（0~1；只用于路由与后续评分，不替代 available）
INTENT_MATRIX = {
    "local_llm": {"chat": 1.0, "code_read": 0.6, "status": 0.2},
    "remote": {"chat": 1.0, "web_fresh": 0.4, "code_read": 0.5, "research": 0.4},
    "dsh": {"desktop_agent": 1.0, "write_action": 0.7, "code_read": 0.6,
            "research": 0.6, "chat": 0.3},
    "engine": {"research": 1.0, "code_read": 0.6, "write_action": 0.5,
               "status": 0.4, "chat": 0.1},
    "workbuddy_chat": {"chat": 0.8, "code_read": 0.2},
    "workbuddy_tools": {"write_action": 0.8, "code_read": 0.5,
                        "desktop_agent": 0.5},
    "deepseek_web": {"web_fresh": 1.0, "chat": 0.3},
    "workbuddy_web": {"web_fresh": 0.9, "chat": 0.3},
    "actions": {"write_action": 1.0},
    "planned_actions": {"write_action": 0.6, "web_fresh": 0.3},
    "mission": {"status": 1.0, "write_action": 0.3},
    "dry": {"chat": 0.1},
}


def detect_intents(task: str, ctx: dict = None) -> dict:
    """按任务文本 + ctx 声明识别意图；显式 ctx["intents"] 优先。"""
    c = dict(ctx or {})
    text = str(task or "").strip()
    low = text.lower()
    explicit = c.get("intents")
    if isinstance(explicit, (list, tuple)) and explicit:
        intents = [str(x) for x in explicit if str(x)]
        return {"intents": intents, "primary": intents[0],
                "explicit": True}
    intents = []
    signals = {}

    def _add(name, why):
        if name not in intents:
            intents.append(name)
        signals[name] = why

    has_code = any(w in low for w in _CODE_SIGNALS)
    ctx_q = any(w in low for w in _CTX_SIGNALS)
    fresh = False
    for pat in _FRESH_PATTERNS:
        if re.search(pat, low):
            fresh = True
            break
    # 代码类任务里的“最新版本/搜索”不算联网意图
    if fresh and not has_code and not ctx_q:
        _add("web_fresh", "实时/联网词命中")
    if any(w in low for w in _RESEARCH_WORDS) or str(c.get("need") or "") == "research":
        _add("research", "研究/引擎词命中")
    try:
        from dgtf_engine.sa.backend_dispatch import needs_tools, write_intent
        _wt = bool(needs_tools(text, c))
        _wi = bool(write_intent(text, c))
    except Exception:  # noqa: BLE001
        _wt, _wi = False, False
    if _wi:
        _add("write_action", "写/执行意图")
    elif _wt:
        _add("code_read", "读取/工具意图")
    if any(w in low for w in _MISSION_WORDS):
        _add("status", "状态/巡检词命中")
    if any(w in low for w in _DESKTOP_WORDS):
        _add("desktop_agent", "DSH/桌面/代理词命中")
    if not intents:
        _add("chat", "默认对话")
    primary = intents[0]
    # 路由优先级：web_fresh > research > write_action > code_read > status
    # > desktop_agent > chat
    order = ("web_fresh", "research", "write_action", "code_read",
             "status", "desktop_agent", "chat")
    primary = next((x for x in order if x in intents), intents[0])
    return {"intents": intents, "primary": primary, "signals": signals,
            "explicit": False}


def circuit_blocked_names(root: str = ".", task_cls: str = "",
                          now: float = None) -> set:
    """只读 backend_circuit.json：返回仍在冷却期的后端名集合。"""
    try:
        p = Path(root or ".") / "dgtf_memory" / "sa_feedback" / "backend_circuit.json"
        if not p.is_file():
            return set()
        d = json.loads(p.read_text(encoding="utf-8"))
        books = d.get("backends") if isinstance(d, dict) else {}
        if not isinstance(books, dict):
            return set()
        import time as _t
        ts = float(now if now is not None else _t.time())
        out = set()
        for key, rec in books.items():
            if not isinstance(rec, dict):
                continue
            cls, name = "", str(key)
            if "|" in str(key):
                cls, name = str(key).split("|", 1)
            if task_cls and cls and cls != str(task_cls):
                continue
            if str(rec.get("state") or "") != "open":
                continue
            next_at = float(rec.get("next_probe_at") or 0)
            if next_at and ts < next_at:
                out.add(name)
        return out
    except Exception:  # noqa: BLE001
        return set()


def affinity(name: str, intents) -> float:
    row = INTENT_MATRIX.get(str(name) or "")
    if not isinstance(row, dict):
        return 0.0
    vals = [float(row.get(str(x)) or 0.0) for x in (intents or [])]
    return max(vals) if vals else 0.0
