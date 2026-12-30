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
    r"(查一下|查一查|查下|查询一下|搜一下|搜一搜|搜索一下|"
    r"帮我查|帮我查询|帮我搜|帮我搜索|上网查|联网|网上搜|百度|google)",
    r"(天气怎么样|热搜|股价|汇率|比分|最新版本)",
)
_CODE_SIGNALS = ("代码", "文件", "仓库", "readme", ".py", "函数", "报错",
                 "bug", "测试", "脚本", "模块", "类", "接口")
# ★ [SA V0.16.12] 个人/上下文信号必须限定为“自指/回指”，不能再用裸单字
#   “我”：那会把“帮我查一下今天天气”这种最常见的联网问法误杀成个人上下文。
_CTX_PATTERNS = (
    r"我(?:叫|是|的名字|的(?:名字|身份|记忆|资料)|的(?:快递|订单|账单|账号)|"
    r"刚才|之前|刚刚|上面|说过|记得|是谁|们刚才)",
    r"还记得我", r"记得我",
    r"你(?:叫|的)(?:什么)?名字", r"你叫什么", r"你是谁",
    r"(?:刚才|之前|刚刚)(?:你|我们|咱们|我)(?:说|问|聊|提|回答)",
    r"之前(?:说过|提过|问过|聊过|的(?:对话|问题|回答))",
    r"上面(?:你|我们|咱们)?(?:说|提|写|问)",
    r"对话(?:历史|记录|上下文)", r"聊天(?:历史|记录|上下文)",
)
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
    ctx_q = is_context_question(text)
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


def is_context_question(task: str) -> bool:
    """是否回指本次会话/个人上下文（应禁止路由到网页检索后端）。

    与 detect_intents / plan 共用同一判定，避免一处放宽另一处仍误杀。
    只认自指或回指句式；不把“帮我查/给我查”中的“我”当作上下文。
    """
    low = str(task or "").lower()
    return any(re.search(pat, low) for pat in _CTX_PATTERNS)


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


_DEFAULT_TIMEOUT = {
    "local_llm": 60.0, "deepseek_web": 75.0, "workbuddy_web": 75.0,
    "workbuddy_chat": 90.0, "workbuddy_tools": 120.0, "dsh": 120.0,
    "engine": 180.0, "mission": 120.0, "remote": 60.0,
    "actions": 30.0, "planned_actions": 90.0, "dry": 5.0,
}
STATS_MIN_N = 3


def backend_stats(root: str = ".", task_cls: str = "") -> dict:
    """只读 action_stats.json → {name: {ok_rate, avg_ms, n}}。

    ★ [SA V0.16.18] task_cls 非空时优先读 backend_class|name|class 行（与
    failing_backends 的 class 口径一致）；该类没有样本时回退聚合 backend|name。
    task_cls="" 保持旧行为（只看聚合行），兼容既有调用/测试。
    """
    try:
        p = (Path(root or ".") / "dgtf_memory" / "sa_feedback"
             / "action_stats.json")
        if not p.is_file():
            return {}
        d = json.loads(p.read_text(encoding="utf-8"))
        rows = d.get("rows") if isinstance(d, dict) else {}
        cls = str(task_cls or "")
        agg = {}
        clsrows = {}
        for key, row in (rows or {}).items():
            if not isinstance(row, dict):
                continue
            key = str(key)
            if key.startswith("backend|"):
                name = key.split("|", 1)[1]
                if name:
                    agg[name] = row
            elif cls and key.startswith("backend_class|"):
                parts = key.split("|", 2)
                if len(parts) == 3 and parts[1] and parts[2] == cls:
                    clsrows[parts[1]] = row
        out = {}
        for name in set(agg) | set(clsrows):
            # class 行存在即用（哪怕 n<3，健康位会按小样本中性处理）；
            # 该类完全无样本时才回退聚合，避免别的任务类样本污染本类决策。
            row = clsrows.get(name) if name in clsrows else agg.get(name)
            if not isinstance(row, dict):
                continue
            n = int(row.get("n") or 0)
            ok = float(row.get("ok") or 0)
            out[name] = {"n": n,
                         "ok_rate": round(ok / max(1, n), 4),
                         "avg_ms": float(row.get("latency_ms") or 0),
                         "class_scoped": bool(cls and name in clsrows),
                         "scope": ("class" if (cls and name in clsrows)
                                   else "aggregate")}
        return out
    except Exception:  # noqa: BLE001
        return {}


def backend_timeout_s(name: str, ctx: dict = None, root: str = ".",
                      stats: dict = None) -> float:
    """单后端调度超时：显式 ctx > 历史延迟×3（10~180s）> 后端默认档。"""
    c = dict(ctx or {})
    raw = c.get("backend_timeout_s")
    if raw not in (None, ""):
        try:
            return max(1.0, min(600.0, float(raw)))
        except (TypeError, ValueError):
            pass
    default = float(_DEFAULT_TIMEOUT.get(str(name) or "", 90.0))
    st = stats if isinstance(stats, dict) else backend_stats(root)
    row = st.get(str(name) or "") or {}
    n = int(row.get("n") or 0)
    avg_ms = float(row.get("avg_ms") or 0)
    # 统计的 latency_ms 极低（<500ms，如 remote 0.34ms 的疑似缓存/单位噪声）
    # 不足以代表真实耗时，直接回落默认档，避免把远端超时误压到 10s。
    if n >= STATS_MIN_N and avg_ms >= 500.0:
        return round(max(10.0, min(180.0, avg_ms * 3.0 / 1000.0)), 1)
    return default
