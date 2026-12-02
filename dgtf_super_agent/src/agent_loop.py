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




SESSION_DIR = ROOT / "dgtf_memory" / "agent_loop_sessions"


def _hist_path(sid):
    safe = "".join(c for c in str(sid or "") if c.isalnum() or c in "-_")[:80]
    return SESSION_DIR / (safe + ".json") if safe else None


def _hist_load(sid):
    p = _hist_path(sid)
    if p is None:
        return []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return list(d.get("turns") or [])[-8:]
    except Exception:
        return []


def _hist_save(sid, question, answer, tools):
    p = _hist_path(sid)
    if p is None:
        return
    try:
        turns = _hist_load(sid)
        turns.append({"q": str(question)[:800], "a": str(answer)[:2000],
                      "tools": tools[-8:],
                      "at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S")})
        SESSION_DIR.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"session": str(sid), "turns": turns[-30:]},
                                ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
    except Exception:
        pass






AUDIT_DIR = ROOT / "dgtf_memory" / "agent_loop"
AUDIT = AUDIT_DIR / "audit.jsonl"


def _safe_args(args):
    out = {}
    for k, v in (args or {}).items():
        ks = str(k).lower()
        if any(x in ks for x in ("key", "token", "password", "secret")):
            out[k] = "***"
        else:
            out[k] = str(v)[:300]
    return out


def _audit(event, run_id, question, tool="", args=None, result=None,
           step=0, elapsed_ms=0):
    try:
        AUDIT_DIR.mkdir(parents=True, exist_ok=True)
        row = {"ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
               "event": event, "run_id": run_id,
               "question": str(question)[:500], "tool": tool,
               "args": _safe_args(args), "step": int(step),
               "ok": (result or {}).get("ok") if isinstance(result, dict) else None,
               "error": str((result or {}).get("error") or "")[:200]
               if isinstance(result, dict) else "",
               "elapsed_ms": int(elapsed_ms or 0)}
        with AUDIT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def list_audit(limit=50):
    rows = []
    try:
        for ln in AUDIT.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    except Exception:
        pass
    return rows[-limit:]


TASK_DIR = ROOT / "dgtf_memory" / "agent_tasks"


def _task_path(task_id):
    safe = "".join(c for c in str(task_id or "") if c.isalnum() or c in "-_")[:80]
    return TASK_DIR / (safe + ".json") if safe else None


def _task_load(task_id):
    p = _task_path(task_id)
    if p is None:
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _task_save(task_id, question, messages, obs, step, status,
               session_id="", answer=""):
    p = _task_path(task_id)
    if p is None:
        return
    try:
        TASK_DIR.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({
            "task_id": str(task_id), "question": question,
            "messages": messages[-40:], "obs": obs[-12:],
            "step": int(step), "status": status,
            "session_id": session_id, "answer": str(answer)[:4000],
            "updated": __import__("time").strftime("%Y-%m-%dT%H:%M:%S")},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except Exception:
        pass


def task_status(task_id):
    d = _task_load(task_id)
    if not d:
        return {"ok": False, "error": "task_not_found"}
    return {"ok": True, "task": d}


def resume_task(task_id, max_steps=6):
    d = _task_load(task_id)
    if not d or d.get("status") != "running":
        return {"ok": False, "adapter": "tool_loop",
                "error": "task_not_resumable",
                "status": d.get("status") if d else "missing"}
    return run(str(d.get("question") or ""), max_steps=max_steps,
               session_id=str(d.get("session_id") or ""),
               task_id=str(task_id))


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
    "system_status": "App 健康/版本/余额/pending，参数 {}",
    "eval_status": "最近一次 agent 评测分数，参数 {}",
    "agent_sessions": "最近 Agent 会话记忆，参数 {}",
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
        if name == "system_status":
            import urllib.request as _ur, ssl as _ssl
            t = ""
            try:
                t = (ROOT / "dgtf_memory" / ".access_token").read_text(
                    encoding="utf-8").strip()
            except Exception:
                pass
            ctx = _ssl._create_unverified_context()
            h = json.loads(_ur.urlopen(
                "https://127.0.0.1:8765/api/health?full=1&t=" + t,
                context=ctx, timeout=15).read())
            a = json.loads(_ur.urlopen(
                "https://127.0.0.1:8765/api/sa/autonomy/status?t=" + t,
                context=ctx, timeout=20).read())
            return {"ok": True, "app": h.get("app"),
                    "warnings": h.get("warnings"),
                    "balance": h.get("balance_guard"),
                    "pending": a.get("pending_proposals")}
        if name == "eval_status":
            fs = sorted((ROOT / "docs" / "reports").glob(
                "agent_eval_loop_*.json"))
            if not fs:
                return {"ok": False, "error": "no_eval"}
            d = json.loads(fs[-1].read_text(encoding="utf-8"))
            return {"ok": True, "file": fs[-1].name,
                    "score": d.get("score"), "pass": d.get("pass"),
                    "total": d.get("total"), "categories": d.get("categories")}
        if name == "agent_sessions":
            rows = []
            for f in sorted(SESSION_DIR.glob("*.json"), reverse=True)[:10] if SESSION_DIR.is_dir() else []:
                try:
                    d = json.loads(f.read_text(encoding="utf-8"))
                    rows.append({"session": d.get("session"),
                                 "turns": len(d.get("turns") or []),
                                 "last": (d.get("turns") or [{}])[-1].get("q")})
                except Exception:
                    pass
            return {"ok": True, "sessions": rows}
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
    last = None
    for _attempt in range(2):
        try:
            with _op().open(req, timeout=60) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            return str(((d.get("choices") or [{}])[0].get("message") or {})
                       .get("content") or "")
        except Exception as exc:
            last = exc
            if _attempt == 0:
                __import__("time").sleep(1.0)
    return {"_error": "%s: %s" % (type(last).__name__, str(last)[:200])}






def _extract_short_llm(question, answer):
    key = _key()
    if not key:
        return ""
    prompt = ("Extract only the shortest factual answer (person/date/number/place) "
              "from the answer. Output only the answer, no explanation.\n"
              "Question: " + str(question)[:300] + "\nAnswer: " + str(answer)[:1000])
    body = json.dumps({"model": "deepseek-chat",
                       "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0, "max_tokens": 40}).encode()
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-short-extract"})
    try:
        with _op().open(req, timeout=30) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        return str(((d.get("choices") or [{}])[0].get("message") or {})
                   .get("content") or "").strip().strip('"')[:200]
    except Exception:
        return ""


def _short_answer(question, answer):
    text = str(answer or "").strip()
    if not text:
        return ""
    factual = bool(re.search(
        r"(?i)(who|when|what|which|where|how many|how much|capital|born|died|"
        r"date|year|name|谁|哪|何时|多少|几|什么|哪里|何时|哪年|哪国)", question))
    if not factual:
        return ""
    first = text.splitlines()[0].strip()
    first = re.sub(r"(?i)^(the answer is|answer[:：]|答案是)[:：\s]*", "", first)
    if len(first) > 80:
        _llm_short = _extract_short_llm(question, text)
        if _llm_short:
            return _llm_short
    if len(first) > 180:
        parts = re.split(r"(?<=[.!?。])\s+", text)
        first = (parts[0] if parts else text[:180]).strip()
    return first[:240]




def _verify_answer(question, answer, obs):
    prompt = ("Check whether the candidate answer is fully supported by the "
              "observations and answers the question. If wrong, correct it. "
              "Output only JSON: {\"ok\": true} or "
              "{\"ok\": false, \"answer\": \"corrected answer\"}.\n"
              "Question: " + str(question)[:500] + "\nCandidate: " +
              str(answer)[:1500] + "\nObservations: " +
              json.dumps(obs, ensure_ascii=False)[:3000])
    content = _llm([{"role": "user", "content": prompt}])
    if not isinstance(content, str):
        return None
    try:
        return json.loads(content)
    except Exception:
        return None


def list_sessions(limit=10):
    rows = []
    try:
        files = sorted(SESSION_DIR.glob("*.json"), reverse=True)[:limit] if SESSION_DIR.is_dir() else []
    except Exception:
        files = []
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            turns = d.get("turns") or []
            rows.append({"session": d.get("session"),
                         "turns": len(turns),
                         "last_q": (turns[-1] or {}).get("q") if turns else "",
                         "last_a": (turns[-1] or {}).get("a") if turns else ""})
        except Exception:
            pass
    return rows


def run(question, max_steps=5, session_id="", task_id="",
        deadline_s=150, verify=False):
    question = str(question or "").strip()
    if not question:
        return {"ok": False, "adapter": "tool_loop", "error": "empty_question"}
    _t_start = __import__("time").time()
    _rid = __import__("time").strftime("%Y%m%d_%H%M%S_") + str(
        abs(hash(question)) % 100000)
    _audit("start", _rid, question, step=0)
    _hist = _hist_load(session_id)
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
                _ans = str(r.get("answer") or "")
                _hist_save(session_id, question, _ans,
                           ["local_safe_task"])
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
    messages = [{"role": "system", "content": system}]
    for _t in _hist:
        messages.append({"role": "user", "content": str(_t.get("q") or "")})
        messages.append({"role": "assistant",
                         "content": str(_t.get("a") or "")})
    messages.append({"role": "user", "content": question})
    obs = []
    _start_step = 0
    if task_id:
        _tst = _task_load(task_id)
        if _tst.get("status") == "running" and _tst.get("messages"):
            messages = _tst["messages"]
            obs = _tst.get("obs") or []
            _start_step = int(_tst.get("step") or 0)
    if task_id:
        _task_save(task_id, question, messages, obs, _start_step,
                   "running", session_id)
    for step in range(_start_step, max(1, int(max_steps))):
        if deadline_s and (__import__("time").time() - _t_start) > deadline_s:
            _audit("deadline", _rid, question, step=step,
                   result={"ok": False, "error": "deadline_exceeded"},
                   elapsed_ms=(__import__("time").time() - _t_start) * 1000)
            return {"ok": False, "adapter": "tool_loop",
                    "error": "deadline_exceeded", "steps": obs}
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
            _ans = str(action.get("answer") or "")
            if verify:
                _vr = _verify_answer(question, _ans, obs)
                if _vr and _vr.get("ok") is False and _vr.get("answer"):
                    _audit("verify_corrected", _rid, question, step=step + 1,
                           result={"ok": True})
                    _ans = str(_vr.get("answer"))[:4000]
            _hist_save(session_id, question, _ans,
                       [x.get("tool") for x in obs])
            _audit("final", _rid, question, step=step + 1,
                   result={"ok": True},
                   elapsed_ms=(__import__("time").time() - _t_start) * 1000)
            if task_id:
                _task_save(task_id, question, messages, obs, step + 1,
                           "done", session_id, _ans)
            return {"ok": True, "adapter": "tool_loop",
                    "answer": _ans,
                    "answer_short": _short_answer(question, _ans),
                    "steps": obs, "step_count": step + 1}
        name = str(action.get("tool") or "")
        args = action.get("args") or {}
        if name not in TOOLS:
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user",
                             "content": "工具不存在，必须从列表选择或 final。"})
            continue
        _t_tool = __import__("time").time()
        result = _exec_tool(name, args)
        _audit("tool", _rid, question, name, args, result, step + 1,
               elapsed_ms=(__import__("time").time() - _t_tool) * 1000)
        obs.append({"tool": name, "args": args, "result": result})
        messages.append({"role": "assistant", "content": content})
        messages.append({"role": "user", "content":
                         "观察结果（截断）：" +
                         json.dumps(result, ensure_ascii=False)[:2500] +
                         "\n继续：需要更多信息就调用一个工具，否则 final。"})
        if task_id:
            _task_save(task_id, question, messages, obs, step + 1,
                       "running", session_id)
    _audit("max_steps", _rid, question, step=max_steps,
           result={"ok": False, "error": "max_steps"})
    if task_id:
        _task_save(task_id, question, messages, obs, max_steps,
                   "failed", session_id)
    _hist_save(session_id, question, "max_steps", [])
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
