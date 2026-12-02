# -*- coding: utf-8 -*-
"""General tool-loop agent for App dialogue (safe tools only)."""
from __future__ import annotations
import json
import re
import ssl
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".env"


def _key():
    try:
        for ln in ENV.read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.startswith("DGTF_API_KEY="):
                return ln.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    import os
    return os.environ.get("DGTF_API_KEY", "")


def _op():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


TOOLS = {
    "web_search": "搜索全网，参数 {query}",
    "web_fetch": "抓取网页正文，参数 {url}",
    "project_memory": "检索跨项目记忆，参数 {query}",
    "proactive_scan": "主动巡检当前项目/发布/生态，参数 {}",
    "portfolio": "项目组合健康分，参数 {}",
    "release_status": "自发布状态，参数 {}",
    "self_release_history": "发布历史，参数 {}",
    "daily_brief": "生成/读取 SA 日报，参数 {}",
    "template_index": "模板复用索引，参数 {}",
    "release_policy_history": "自发布策略审计历史，参数 {}",
    "release_snapshots": "发布快照列表，参数 {}",
    "cooling_finalize": "冷静期固化（仅到期/合法门），参数 {gate}",
    "local_safe_task": "执行 Meta-DGTF 安全本地任务，参数 {command}（项目记忆/巡检/日报/发布历史/快照/模板/项目体检等）",
}


def _exec_tool(name, args):
    args = args or {}
    try:
        if name == "web_search":
            from dgtf_super_agent.src import web_research as wr
            return wr.web_search(str(args.get("query") or ""), limit=4)
        if name == "web_fetch":
            from dgtf_super_agent.src import web_research as wr
            return wr.fetch_page(str(args.get("url") or ""), max_chars=4000)
        if name == "project_memory":
            from dgtf_super_agent.src import project_memory as pm
            return pm.query_projects(ROOT, str(args.get("query") or ""))
        if name == "proactive_scan":
            from dgtf_super_agent.src import project_memory as pm
            return pm.proactive_scan(ROOT)
        if name == "portfolio":
            from dgtf_super_agent.src import project_memory as pm
            return pm.portfolio(ROOT)
        if name == "release_status":
            d = ROOT / "dgtf_memory" / "autonomy"
            return {"state": json.loads((d / "self_release_state.json").read_text(
                encoding="utf-8")), "request": (
                    json.loads((d / "self_release_request.json").read_text(
                        encoding="utf-8"))
                    if (d / "self_release_request.json").is_file() else None)}
        if name == "self_release_history":
            from dgtf_super_agent.src import chat_orchestrator as co
            return co._self_release_history_task("发布历史")
        if name == "daily_brief":
            from dgtf_super_agent.src import chat_orchestrator as co
            return co._sa_daily_brief_task("SA 日报")
        if name == "template_index":
            from dgtf_super_agent.src import project_memory as pm
            return pm.template_index(ROOT)
        if name == "release_policy_history":
            from dgtf_super_agent.src import chat_orchestrator as co
            return co._self_release_policy_history_task("发布策略历史")
        if name == "release_snapshots":
            from dgtf_super_agent.src import chat_orchestrator as co
            return co._self_release_snapshots_task("发布快照")
        if name == "cooling_finalize":
            from dgtf_super_agent.src import chat_orchestrator as co
            return co._autonomy_finalize_cooling_task(
                "冷静期固化 " + str(args.get("gate") or ""))
        if name == "local_safe_task":
            import re as _re
            from dgtf_super_agent.src import chat_orchestrator as co
            cmd = str(args.get("command") or "")
            allow = ("项目记忆", "主动巡检", "组合健康", "组合趋势",
                     "SA 日报", "发布历史", "发布快照", "快照差异",
                     "回滚演练", "自发布状态", "发布策略", "发布策略历史",
                     "模板复用", "项目体检", "一键三件事", "日报推送",
                     "趋势修复", "高风险沙箱", "高风险复核", "冷静期扫描",
                     "冷静期固化")
            if not any(cmd.startswith(x) for x in allow):
                return {"ok": False, "error": "unsafe_local_task_denied"}
            return co.try_local_task(cmd)
        return {"ok": False, "error": "unknown_tool"}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:200])}


def _llm(messages):
    key = _key()
    if not key:
        return None
    body = json.dumps({"model": "deepseek-chat", "messages": messages,
                       "temperature": 0.2,
                       "response_format": {"type": "json_object"},
                       "max_tokens": 1200}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-agent-loop"})
    ctx = ssl._create_unverified_context()
    try:
        with _op().open(req, timeout=60) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        return str(((d.get("choices") or [{}])[0].get("message") or {})
                   .get("content") or "")
    except Exception as exc:
        return {"_error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def run(question, max_steps=5):
    question = str(question or "").strip()
    if not question:
        return {"ok": False, "adapter": "tool_loop", "error": "empty_question"}
    _fp = ("项目记忆", "主动巡检", "组合健康", "组合趋势", "SA 日报",
           "发布历史", "发布快照", "快照差异", "回滚演练", "自发布状态",
           "发布策略", "发布策略历史", "模板复用", "项目体检", "一键三件事",
           "日报推送", "趋势修复", "高风险沙箱", "高风险复核", "冷静期扫描",
           "冷静期固化")
    if question.startswith(_fp):
        try:
            from dgtf_super_agent.src import chat_orchestrator as co
            r = co.try_local_task(question)
            if r is not None:
                return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fastpath",
                        "answer": str(r.get("answer") or ""),
                        "router_detail": r.get("detail"),
                        "steps": [{"tool": "local_safe_task",
                                   "args": {"command": question},
                                   "result": r}],
                        "step_count": 1}
        except Exception:
            pass
    system = (
        "你是 Meta-DGTF 的通用工具代理。一次只选一个工具，先观察再决定。"
        "只能输出 JSON：\n"
        '{"action":"tool","tool":"名称","args":{},"thought":"..."}\n'
        "或\n"
        '{"action":"final","answer":"最终回答","thought":"..."}\n'
        "可用工具：\n" + json.dumps(TOOLS, ensure_ascii=False) +
        "\n禁止编造观察结果；工具失败就如实说明。")
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": question}]
    obs = []
    for step in range(max(1, int(max_steps))):
        content = _llm(messages)
        if isinstance(content, dict) and content.get("_error"):
            return _fallback(question, content["_error"], obs)
        if not content:
            return _fallback(question, "llm_unavailable", obs)
        try:
            action = json.loads(content)
        except Exception:
            m = re.search(r"\{.*\}", content, re.S)
            try:
                action = json.loads(m.group(0)) if m else {}
            except Exception:
                action = {}
        if action.get("action") == "final":
            return {"ok": True, "adapter": "tool_loop",
                    "answer": str(action.get("answer") or ""),
                    "steps": obs, "step_count": step + 1}
        name = str(action.get("tool") or "")
        args = action.get("args") or {}
        if name not in TOOLS:
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user",
                             "content": "工具不存在，必须从列表选择或 final。"})
            continue
        result = _exec_tool(name, args)
        obs.append({"tool": name, "args": args, "result": result})
        messages.append({"role": "assistant", "content": content})
        messages.append({"role": "user", "content":
                         "观察结果（截断）：" +
                         json.dumps(result, ensure_ascii=False)[:2500] +
                         "\n继续：需要更多信息就调用一个工具，否则 final。"})
    return {"ok": False, "adapter": "tool_loop",
            "error": "max_steps", "steps": obs}


def _fallback(question, why, obs):
    try:
        from dgtf_super_agent.src import chat_orchestrator as co
        r = co.try_local_task(question)
        if r is not None:
            return {"ok": bool(r.get("ok")), "adapter": "tool_loop_fallback",
                    "fallback": "router", "router": r,
                    "answer": str(r.get("answer") or ""),
                    "steps": obs, "error": why}
    except Exception:
        pass
    return {"ok": False, "adapter": "tool_loop",
            "error": why, "steps": obs}
