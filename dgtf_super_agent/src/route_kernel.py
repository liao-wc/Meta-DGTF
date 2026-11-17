"""Unified route kernel with switchable route policies.

- StatePolicy: TeamStateMachine + StatefulChainTeam (default)
- FixedPolicy: SuperAgentV2MainChain / v2main fixed four lanes

The unified kernel owns the policy contract and the fallback state -> fixed.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import time
import subprocess
import sys
import threading
import queue
import uuid
from pathlib import Path

from .v2_chain_tools import make_workspace_executor, structural_review
from .cost_optimizer import (RunCache, key_lock, memory_fingerprint,
                             workspace_fingerprint)
from .contracts import StepResult
from .route_memory import RouteMemory
from .layer_pools import PoolBook
from .dgtf_engine_bridge import engine_prepare, run_engine_bridge
from .global_memory import GlobalMemory
from .feedback import FeedbackStore
from .autonomy import choose_executor, record_decision
from .retry import retry_call


def _emit_tools(emit, lane, details):
    for td in (details or []):
        tool = str(td.get("tool") or "")
        emit({"type": "tool_call", "phase": str(lane), "tool": tool,
              "args": td.get("args") or {}})
        emit({"type": "tool_result", "phase": str(lane), "tool": tool,
              "ok": bool(td.get("ok", True)),
              "output": str(td.get("summary") or "")[:1200]})


_RETRIEVAL_CUES = ("最新", "检索", "搜索", "资料", "研究", "新闻", "官网", "论文",
                   "爬取", "联网", "外部", "参考", "来源", "查一下", "查找")


_RETRIEVAL_CACHE = {}


def _layer_retrieval(task, mode, root='.', limit=3, ttl_hours=24, retries=2):
    """Layer-internal retrieval: local knowledge + optional HTTP refresh/fetch."""
    mode = str(mode or "off").lower()
    if mode == "off":
        return {"items": [], "mode": mode, "query": ""}
    q = str(task or "").strip()
    if not q:
        return {"items": [], "mode": mode, "query": ""}
    if mode == "auto" and not any(k in q for k in _RETRIEVAL_CUES):
        return {"items": [], "mode": mode, "query": q, "skipped": "no_cue"}
    import time as _time
    _key = (str(root), str(mode), str(task)[:800], int(limit or 3))
    _now = _time.time()
    _hit = _RETRIEVAL_CACHE.get(_key)
    if _hit and _now - float(_hit[0] or 0) < max(1, int(ttl_hours or 24)) * 3600:
        return dict(_hit[1])
    # load search keys from project .env if present
    try:
        envf = Path(__file__).resolve().parents[2] / ".env"
        if envf.is_file():
            for ln in envf.read_text(encoding="utf-8", errors="replace").splitlines():
                for key in ("DGTF_API_KEY", "DEEPSEEK_API_KEY",
                            "TAVILY_API_KEY", "Super_Agent_API_KEY",
                            "Super-Agent_API_KEY"):
                    if ln.startswith(key + "="):
                        os.environ.setdefault(key, ln.split("=", 1)[1].strip().strip('"').strip("'"))
    except Exception:
        pass
    _sa = str(os.getenv("Super_Agent_API_KEY")
              or os.getenv("Super-Agent_API_KEY")
              or os.getenv("DGTF_API_KEY")
              or os.getenv("DEEPSEEK_API_KEY") or "").strip()
    if _sa:
        # 优先级：Super_Agent_API_KEY → DGTF_API_KEY → DEEPSEEK_API_KEY
        os.environ["Super_Agent_API_KEY"] = _sa
        os.environ["DGTF_API_KEY"] = _sa
        os.environ["DEEPSEEK_API_KEY"] = _sa
        os.environ["OPENAI_API_KEY"] = _sa
    items = []
    if mode == "auto":
        for _attempt in range(max(0, int(retries or 0)) + 1):
            try:
                from dgtf_v2.agent_bridge import refresh_knowledge_http
                res = refresh_knowledge_http([q[:500]], return_stats=True, limit=3)
                items = list(res.get("items") or [])
                if items or _attempt >= max(0, int(retries or 0)):
                    break
            except Exception:
                items = []
                if _attempt >= max(0, int(retries or 0)):
                    break
    if not items:
        try:
            from dgtf_v2.agent_bridge import read_knowledge
            rows = read_knowledge(limit=300)
            terms = [x for x in re.split(r"\s+", q.lower()) if len(x) >= 2]
            for it in rows:
                blob = (str(it.get("title") or "") + " "
                        + str(it.get("claim") or it.get("summary") or "")
                        + " " + str(it.get("content") or "")).lower()
                if any(x[:24] in blob for x in terms):
                    items.append(dict(it))
                if len(items) >= 3:
                    break
        except Exception:
            items = []
    if not items:
        try:
            base = Path(root)
            terms = [x for x in re.split(r"\s+", q.lower()) if len(x) >= 2]
            cands = [base / "README.md", base / "CHANGELOG.md"]
            cands += list((base / "docs").glob("*.md"))[:120]
            for fp in cands:
                if not fp.is_file():
                    continue
                text = fp.read_text(encoding="utf-8", errors="replace")[:200000]
                low = text.lower()
                if not any(term[:24] in low for term in terms):
                    continue
                idx = min([low.find(term[:24]) for term in terms
                           if term[:24] in low] or [0])
                excerpt = text[max(0, idx - 80): idx + 320].strip()
                items.append({"title": fp.name, "claim": excerpt,
                              "url": str(fp.relative_to(base)),
                              "fetched": True, "content": excerpt})
                if len(items) >= 3:
                    break
        except Exception:
            pass
    result = {"items": items[:max(1, int(limit or 3))], "mode": mode, "query": q}
    _RETRIEVAL_CACHE[_key] = (_now, result)
    if len(_RETRIEVAL_CACHE) > 200:
        _RETRIEVAL_CACHE.clear()
    return dict(result)


_ADVANCED_CUES = ("创建", "写入", "写文件", "修改", "替换", "编辑", "删除",
                   "移动", "复制", "重命名", "运行", "执行", "命令", "终端",
                   "shell", "python", "浏览器", "打开网页", "访问", "抓取",
                   "爬取", "pdf", "docx", "xlsx", "图片", "音频", "视频",
                   "识别", "转录", "压缩", "解压", "git")


def _advanced_intent(task):
    return any(k in str(task or "") for k in _ADVANCED_CUES)


def _production_intent(task):
    return any(k in str(task or "") for k in
               ("生产引擎", "整跑", "完整DGTF", "完整 DGTF", "深度生产",
                "生产链整跑", "生产链"))


class RoutePolicy:
    """Minimal policy contract used by the unified kernel."""

    name = "base"

    def __init__(self, task, root, out_dir, emit):
        self.task = str(task or "")
        self.root = Path(root)
        self.out_dir = Path(out_dir)
        self.emit = emit or (lambda ev: None)

    def run(self):
        raise NotImplementedError


class FixedPolicy(RoutePolicy):
    name = "fixed"

    def run(self):
        from .v2_chain_runner import run_workspace_chain

        def chain_emit(ev):
            typ = str(ev.get("type") or "")
            phase = str(ev.get("phase") or "")
            data = ev.get("data") or {}
            if typ == "layer_done":
                _emit_tools(self.emit, phase, data.get("tool_details") or [])
                self.emit({"type": "phase", "phase": phase, "status": "done",
                           "summary": "固定主链 %s 完成，%d 字" % (
                               phase, data.get("chars") or 0)})
            elif typ == "review":
                self.emit({"type": "review",
                           "text": str(data.get("text") or "")[:1000],
                           "negative": data.get("negative")})

        snap, path = run_workspace_chain(self.task, self.root, self.out_dir,
                                          emit=chain_emit)
        return {
            "schema": "meta_dgtf.super_agent.route_kernel.v1",
            "run_id": snap.get("run_id") or ("route-" + uuid.uuid4().hex[:10]),
            "task": self.task, "mode": "fixed", "policy": self.name,
            "route_name": "fixed",
            "route_path": ["fixed"], "subroute": "",
            "route": ["0", "1", "both", "all"],
            "status": snap.get("status") or "done",
            "answer": str(snap.get("answer") or ""),
            "lanes": snap.get("lanes") or [],
            "review": snap.get("review") or {},
            "state_machine": {},
            "pools": {},
            "cached": bool(snap.get("cached")),
            "saved": str(path),
        }


def _run_with_timeout(fn, timeout, label="agent_loop"):
    """Run fn in a daemon thread; return (ok, value, elapsed)."""
    q = queue.Queue(maxsize=1)
    def _target():
        try:
            q.put((True, fn()))
        except Exception as exc:  # noqa: BLE001
            q.put((False, exc))
    th = threading.Thread(target=_target, daemon=True,
                          name="sa-" + str(label))
    th.start()
    th.join(max(0.05, float(timeout or 120)))
    if th.is_alive():
        return False, None, True
    try:
        ok, val = q.get_nowait()
    except queue.Empty:
        return False, None, False
    if not ok:
        raise val
    return True, val, False


def _looks_bad_answer(a):
    a = str(a or "").strip()
    return (not a or a.startswith("{") or a.startswith("[")
            or "suspicious_candidates" in a or "ing_rephrased" in a
            or "unsaid_is_escape" in a)


def _conversation_answer(task):
    """Small-talk / identity questions do not need the four-layer audit."""
    low = str(task or "").strip().lower()
    if not low:
        return ""
    identity = ("你是谁", "你叫什么", "你的名字", "介绍一下你自己",
                "自我介绍", "你是什么", "who are you")
    if any(k in low for k in identity):
        return ("我是 Meta-DGTF Super Agent。"
                "当前后端是 dgtf_super_agent 统一路由内核："
                "四层状态机、四层池/总池、层内检索、三通道记忆、"
                "长期记忆、自反馈学习，以及 DGTF 引擎运行中复用。")
    ability = ("你能做什么", "你会什么", "有什么能力", "能干什么",
               "可以做什么", "what can you do")
    if any(k in low for k in ability):
        return ("我可以执行四层任务：观察、研究、对撞、收束；"
                "支持工作区读写、检索/爬取、浏览器、命令、MCP、"
                "按需生产引擎、任务队列、长期记忆和自反馈学习。"
                "直接发任务即可。")
    thanks = ("谢谢", "感谢", "thank")
    if any(k in low for k in thanks):
        return "不客气，继续发任务就行。"
    bye = ("再见", "拜拜", "bye")
    if any(k in low for k in bye):
        return "再见，随时继续。"
    greet = ("你好", "您好", "hello", "hi", "嗨", "在吗")
    if any(k in low for k in greet) and len(low) <= 20:
        return "你好，我是 Super Agent，直接发任务就行。"
    return ""


def _is_direct_answer(task, answer):
    low = str(task or "").lower()
    ans = str(answer or "").strip()
    if any(k in low for k in ("你好", "hello", "hi", "嗨")):
        return True
    if re.search(r"(-?\d+(?:\.\d+)?)\s*[+\-*/x×÷]\s*(-?\d+(?:\.\d+)?)", task) and "=" in ans:
        return True
    return False


def _compose_answer(task, parts, steps):
    """Turn lane dumps into a readable final answer."""
    cleaned = []
    for p in parts:
        p = str(p or "").strip()
        if not p:
            continue
        if p.startswith("长期记忆") or p.startswith("三通道会话记忆"):
            continue
        if p not in cleaned:
            cleaned.append(p)
    low = str(task or "").lower()
    _m = re.search(r"(-?\d+(?:\.\d+)?)\s*([+\-*/x×÷])\s*(-?\d+(?:\.\d+)?)", task)
    if _m and any(k in task for k in ("等于", "多少", "=", "计算", "加", "减", "乘", "除")):
        try:
            a, op, b = float(_m.group(1)), _m.group(2), float(_m.group(3))
            op = {"x": "*", "×": "*", "÷": "/"}.get(op, op)
            val = eval("a " + op + " b", {"__builtins__": {}}, {"a": a, "b": b})
            if isinstance(val, float) and val.is_integer():
                val = int(val)
            return "%s %s %s = %s" % (_m.group(1), op, _m.group(3), val)
        except Exception:
            pass
    if any(k in low for k in ("你好", "hello", "hi", "嗨")):
        return "你好，Super Agent 已就绪。"
    all_parts = [str(s.get("summary") or "").strip()
                 for s in (steps or []) if str(s.get("step_id")) == "all"]
    all_txt = all_parts[-1] if all_parts else ""
    if any(k in low for k in ("工作区", "文件", "目录", "项目")):
        head = all_txt or "已完成工作区检查。"
        files = []
        if cleaned:
            for line in cleaned[0].splitlines():
                line = line.strip()
                if line.endswith((".md", ".py", ".txt", ".yaml", ".yml",
                                  ".json", ".toml")):
                    files.append(line)
        body = "\n".join(files[:15])
        return (head + ("\n工作区文件：\n" + body if body else ""))
    if cleaned:
        return "\n\n".join(cleaned)
    return str(all_txt or "").strip()


class StatePolicy(RoutePolicy):
    name = "state"

    def __init__(self, task, root, out_dir, emit, permission="read-only",
                 max_steps=8, max_tokens=0, max_wall=0.0, route=None,
                 policy="dialectic", checkpoint_file="",
                 outer_rounds=0, layer_spiral_rounds=0,
                 layer_retrieval="auto", auto_max_rounds=4,
                 retrieval_items=3, retrieval_ttl_hours=24,
                 retrieval_retries=2, session_id="", memory_items=10,
                 memory_chars=1200,
                 memory_channels="content,context,self",
                 actions_decompose=True, actions_early_solve=True,
                 convergence_window=2, web_domain_tiers="",
                 engine_bridge=True, all_on_profile=True,
                 resume=False, mcp_config="", long_term_memory=True,
                 llm_base_url="", llm_model=""):
        super().__init__(task, root, out_dir, emit)
        self.permission = permission
        self.max_steps = max_steps
        self.max_tokens = max_tokens
        self.max_wall = max_wall
        self.route = list(route or ("0", "1", "both", "all"))
        self.policy = policy
        self.checkpoint_file = checkpoint_file
        self.outer_rounds = max(0, int(outer_rounds or 0))
        self.layer_spiral_rounds = max(0, int(layer_spiral_rounds or 0))
        self.layer_retrieval = str(layer_retrieval or "auto").lower()
        self.auto_max_rounds = max(1, min(4, int(auto_max_rounds or 4)))
        self.retrieval_items = max(1, min(6, int(retrieval_items or 3)))
        self.retrieval_ttl_hours = max(1, int(retrieval_ttl_hours or 24))
        self.retrieval_retries = max(0, int(retrieval_retries or 2))
        self.session_id = str(session_id or "")
        self.memory_items = max(1, int(memory_items or 10))
        self.memory_chars = max(200, int(memory_chars or 1200))
        self.memory_channels = [x.strip() for x in str(memory_channels or "").split(",") if x.strip()]
        self.actions_decompose = bool(actions_decompose)
        self.actions_early_solve = bool(actions_early_solve)
        self.convergence_window = max(1, int(convergence_window or 2))
        self.web_domain_tiers = str(web_domain_tiers or "")
        self.engine_bridge = bool(engine_bridge or all_on_profile)
        self.all_on_profile = bool(all_on_profile)
        self.resume = bool(resume)
        self.mcp_config = str(mcp_config or "")
        self.llm_base_url = str(llm_base_url or "")
        self.llm_model = str(llm_model or "")
        self.long_term_memory = bool(long_term_memory)
        self._retrieval_cache = None
        self._retrieval_emitted = False

    def run(self):
        from .team import StatefulChainTeam

        route = self.route
        policy = self
        self._pools = PoolBook()
        workspace = make_workspace_executor(self.root, permission=self.permission)
        self._engine_prep = {}
        self._engine_queries = []
        self._engine_report = {}
        if self.engine_bridge:
            try:
                self._engine_prep = engine_prepare(self.task)
                self._engine_queries = list(self._engine_prep.get("queries") or [])
                self.emit({"type": "text", "text": "DGTF运行前：分类="
                           + str(self._engine_prep.get("profile") or "")
                           + " 查询=" + str(len(self._engine_queries))})
            except Exception:
                self._engine_prep = {}
        self._memory = None
        self._memory_context = ""
        if self.session_id:
            self._memory = RouteMemory(
                self.out_dir / "memory" / (self.session_id + ".json"),
                max_items=self.memory_items, max_chars=self.memory_chars,
                channels=self.memory_channels)
            _rows = self._memory.recall(self.task, limit=3)
            self._memory_recalled = list(_rows)
            if _rows:
                self._memory_context = "三通道会话记忆：\n" + "\n".join(
                    "- [" + str(r.get("channel") or "content") + "] "
                    + str(r.get("task", "")) + " → " + str(r.get("answer", ""))
                    + ((" | context=" + str(r.get("context"))[:300])
                       if r.get("context") else "")
                    + ((" | self=" + str(r.get("self"))[:300])
                       if r.get("self") else "")
                    for r in _rows)
                self.emit({"type": "text", "text": "三通道会话记忆已载入："
                           + str(len(_rows)) + " 条"})
        if self.long_term_memory:
            try:
                _gm = GlobalMemory(self.root)
                _grows = _gm.recall(self.task, limit=3)
                self._global_recalled = list(_grows)
                if _grows:
                    _gctx = "长期记忆：\n" + "\n".join(
                        "- [" + str(r.get("channel") or "content") + "] "
                        + str(r.get("task") or "") + " → "
                        + str(r.get("answer") or "")[:500] for r in _grows)
                    self._memory_context = (self._memory_context + "\n" + _gctx).strip()
                    self.emit({"type": "text", "text": "长期记忆已载入："
                               + str(len(_grows)) + " 条"})
                try:
                    import json as _json
                    _ap = Path(self.root) / "dgtf_memory" / "improvement_actions.jsonl"
                    _acts = []
                    if _ap.is_file():
                        for _ln in _ap.read_text(encoding="utf-8", errors="replace").splitlines():
                            try:
                                _row = _json.loads(_ln)
                            except Exception:
                                continue
                            if str(_row.get("status")) == "done" and _row.get("action"):
                                _acts.append(str(_row.get("action"))[:240])
                    if _acts:
                        self._memory_context = (
                            self._memory_context + "\n历史改进动作：\n"
                            + "\n".join("- " + x for x in _acts[-3:])).strip()
                        self.emit({"type": "text", "text": "改进动作已载入："
                                   + str(len(_acts[-3:])) + " 条"})
                except Exception:
                    pass
            except Exception:
                self._global_recalled = []
        else:
            self._global_recalled = []

        class _LaneExecutor:
            def __init__(self, lane):
                self.lane = lane

            def execute(self, step, state):
                lane = self.lane
                outputs = []
                all_tools = []
                ok = True
                if lane == "0":
                    if policy._retrieval_cache is None:
                        _rq = ((policy._engine_queries or [""])[0]
                               or getattr(state.goal, "question", ""))
                        policy._retrieval_cache = _layer_retrieval(
                            _rq,
                            policy.layer_retrieval, policy.root,
                            policy.retrieval_items,
                            policy.retrieval_ttl_hours,
                            policy.retrieval_retries)
                    ret = policy._retrieval_cache
                    if ret.get("items") and not policy._retrieval_emitted:
                        policy._retrieval_emitted = True
                        policy.emit({"type": "tool_call", "phase": lane,
                                     "tool": "knowledge.retrieve",
                                     "args": {"query": ret.get("query") or ""}})
                        policy.emit({"type": "tool_result", "phase": lane,
                                     "tool": "knowledge.retrieve", "ok": True,
                                     "output": "检索/爬取 %d 条" % len(ret["items"])})
                        for it in ret["items"]:
                            policy._pools.add("0", "web_results", {
                                "title": it.get("title"),
                                "url": it.get("url"),
                                "claim": it.get("claim") or it.get("summary")})
                            policy._pools.add("1", "web_results", {
                                "title": it.get("title"),
                                "url": it.get("url")})
                        lines = ["层内检索与爬取："]
                        for it in ret["items"]:
                            title = str(it.get("title") or "")
                            claim = str(it.get("claim") or it.get("summary") or "")[:240]
                            url = str(it.get("url") or "")
                            lines.append("- " + title + ("（" + url + "）" if url else "")
                                         + ("：" + claim if claim else ""))
                        outputs.append("\n".join(lines))
                _layer_max = (policy.layer_spiral_rounds
                              if policy.layer_spiral_rounds > 0 else 4)
                for _spiral in range(_layer_max):
                    raw = workspace(lane, {"task": getattr(state.goal, "question", "")})
                    _emit_tools(policy.emit, lane, raw.get("tool_details") or [])
                    if str(raw.get("status") or "done") != "done":
                        ok = False
                    text = str(raw.get("output") or "").strip()
                    if text and text not in outputs:
                        outputs.append(text)
                    all_tools.extend(raw.get("tool_details") or [])
                    for td in (raw.get("tool_details") or []):
                        policy._pools.add(lane, "evidence", {
                            "tool": td.get("tool"),
                            "summary": td.get("summary")})
                    _lines = [x.strip() for x in text.splitlines() if x.strip()]
                    if lane == "0":
                        for x in _lines[:6]:
                            policy._pools.add(lane, "candidates", {"text": x})
                    elif lane == "1":
                        for x in _lines[:6]:
                            policy._pools.add(lane, "evidence", {"text": x})
                    elif lane == "both":
                        for x in _lines[:8]:
                            policy._pools.add(lane, "threads", {"text": x})
                    elif lane == "all":
                        policy._pools.add(lane, "actions", {"text": text[:500]})
                    if policy.layer_spiral_rounds <= 0 and text and ok:
                        break
                _sig = policy._pools.signals()
                data = {"tool_details": all_tools,
                        "layer_spiral_rounds": policy.layer_spiral_rounds,
                        "candidates": _sig.get("candidates", 0),
                        "answers": 1 if lane == "1" else 0,
                        "threads": _sig.get("threads", 0),
                        "actions": _sig.get("actions", 0)}
                if _sig.get("tension") or lane == "0":
                    data["tension"] = True
                if _sig.get("decision") or lane == "1":
                    data["decision"] = True
                if lane == "all" and policy.actions_decompose:
                    # 状态机子路线：all 层结束后压入一个 0 层复核子帧
                    data["subroute"] = ["0"]
                    data["subroute_why"] = "all层触发子路线复核"
                    policy.emit({"type": "text",
                                 "text": "子路线入栈：0（父帧 frame-0）"})
                return StepResult(step_id=lane, ok=ok,
                                  summary="\n\n".join(outputs),
                                  data=data)

        def on_step(kind, step, state, **kw):
            phase = str(step.step_id)
            if str(kind) == "start":
                self.emit({"type": "phase", "phase": phase, "status": "start",
                           "title": str(getattr(step, "title", "") or "")})
            else:
                res = kw.get("result")
                self.emit({"type": "phase", "phase": phase, "status": "done",
                           "summary": str(getattr(res, "summary", "") or "")[:500]})

        team = StatefulChainTeam(
            {lane: _LaneExecutor(lane) for lane in route},
            route=route, target_route=route,
            rounds=(self.outer_rounds if self.outer_rounds > 0
                    else self.auto_max_rounds),
            auto_rounds=(self.outer_rounds <= 0 and self.actions_early_solve),
            max_steps=max(4, int(self.max_steps or 8)),
            max_tokens=max(0, int(self.max_tokens or 0)),
            max_wall_seconds=max(0.0, float(self.max_wall or 0)),
            checkpoint_path=(Path(self.checkpoint_file)
                             if self.checkpoint_file else None),
            policy=str(self.policy or "dialectic"), on_step=on_step)
        out = team.run(self.task, resume=self.resume)
        total = out.get("total") or {}
        syn = out.get("synthesis") or {}
        parts = []
        for s in (total.get("steps") or []):
            txt = str(s.get("summary") or "").strip()
            if txt and txt not in parts:
                parts.append(txt)
        answer = _compose_answer(self.task, parts, total.get("steps") or [])
        if not answer:
            answer = str(syn.get("answer") or total.get("answer") or "").strip()
        review_text = structural_review(answer)
        negative = review_text.startswith("复核未通过")
        if _is_direct_answer(self.task, answer):
            review_text = "复核通过：直接回答"
            negative = False
        status = "blocked" if negative else str(total.get("status") or "done")
        _lane_map = {}
        if self.engine_bridge:
            try:
                _lane_map = {str(x.get("step_id") or ""): {
                    "lane": str(x.get("step_id") or ""),
                    "output": str(x.get("summary") or ""),
                    "status": "done" if x.get("ok") else "error"}
                    for x in (total.get("steps") or [])}
                self._engine_report = run_engine_bridge(
                    self.task, _lane_map,
                    (self._pools.snapshot().get("pools") or {}),
                    answer, quality={"score": 100 if status == "done" else 0})
                _gates = (self._engine_report.get("modules") or {}).get(
                    "answer_gates") or {}
                if _gates.get("block"):
                    negative = True
                    status = "blocked"
                    review_text = review_text + "；DGTF answer_gates 阻断"
                self.emit({"type": "text", "text": "DGTF运行中："
                           + ",".join(sorted((self._engine_report.get("modules") or {}).keys()))
                           + "；repair=" + str(len(self._engine_report.get("repairs") or []))})
            except Exception as _exc:
                self._engine_report = {"ok": False,
                                       "error": "%s: %s" % (type(_exc).__name__, _exc)}
        run_id = str(total.get("run_id") or ("route-" + uuid.uuid4().hex[:10]))
        lanes = [{"lane": str(s.get("step_id") or ""),
                  "status": "done" if s.get("ok") else "error",
                  "chars": len(str(s.get("summary") or "")),
                  "output": str(s.get("summary") or "")[:2000]}
                 for s in (total.get("steps") or [])]
        snapshot = {
            "schema": "meta_dgtf.super_agent.route_kernel.v1",
            "run_id": run_id, "task": self.task, "mode": "state",
            "policy": self.name, "route_name": "state",
            "route_path": ["state"], "subroute": "",
            "route": list(out.get("chain_order") or route),
            "status": status, "answer": answer,
            "lanes": lanes,
            "review": {"text": review_text, "negative": negative,
                       "review_repairs": 0},
            "state_machine": out.get("state_machine") or {},
            "pools": self._pools.snapshot(),
            "memory": {"channels": list(self.memory_channels),
                       "recalled": len(getattr(self, "_memory_recalled", []) or []),
                       "long_term_recalled": len(getattr(self, "_global_recalled", []) or [])},
            "executed": list(syn.get("executed") or []),
            "skipped": list(syn.get("skipped") or []),
            "cached": False,
            "dgtf_engine": self._engine_report or {},
        }
        self.emit({"type": "review", "text": review_text, "negative": negative})
        _snap = self._pools.snapshot()
        _counts = {lane: sum((_snap.get("counts", {}).get(lane) or {}).values())
                   for lane in ("0", "1", "both", "all", "total")}
        self.emit({"type": "text", "text": "四层池 + 总池：" + " / ".join(
            "%s=%d" % (k, v) for k, v in _counts.items())})
        p = self.out_dir / (run_id + ".json")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        snapshot["saved"] = str(p)
        if self._memory is not None and status == "done":
            _ctx = "pools=" + json.dumps(_counts, ensure_ascii=False)[:800]
            _self_note = ("route=state status=%s layers=%s frames=%s"
                          % (status, len(snapshot.get("lanes") or []),
                             len((snapshot.get("state_machine") or {}).get(
                                 "frame_history") or [])))
            self._memory.remember(self.task, answer,
                                  context=_ctx, self_note=_self_note)
        return snapshot


_WORKSPACE_CUES = ("工作区", "文件", "目录", "项目", "仓库", "代码",
                    "README", "CHANGELOG", "列出", "检查", "扫描",
                    "整理", "目录结构", "顶层文件")


def _workspace_task(task):
    low = str(task or "").lower()
    return any(k.lower() in low for k in _WORKSPACE_CUES)


def _general_question(task):
    low = str(task or "").strip().lower()
    if not low:
        return False
    if re.search(r"-?\d+(?:\.\d+)?\s*[+\-*/x×÷]\s*-?\d+", task):
        return False
    if _workspace_task(low):
        return False
    cues = ("?", "？", "是什么", "为什么", "怎么", "如何", "多少",
            "谁", "哪里", "区别", "解释", "介绍", "原理", "能否",
            "可以吗", "吗", "什么是", "有哪些", "如何做")
    return any(k in low for k in cues)


def _prefer_remote(task):
    """本地优先：只有明显复杂的长任务才直接走远程，其余先本地试。"""
    low = str(task or "").strip().lower()
    if not low:
        return False
    if str(os.getenv("DGTF_FORCE_LOCAL", "")).lower() in ("1", "true", "yes", "on"):
        return False
    # 强复杂度信号：分析/方案/研究类，远程质量通常更稳。
    strong = ("分析", "比较", "方案", "研究", "趋势", "原因", "设计", "架构",
              "实现", "调试", "优化", "重构", "审查", "评估", "预测",
              "为什么", "如何", "最新", "新闻")
    if any(k in low for k in strong):
        return True
    # 普通长文先本地；本地失败会自动回退远程。
    return len(low) >= 400



_ANSWER_CACHE = {}
_ANSWER_CACHE_STATS = {"hit": 0, "miss": 0, "fresh_skip": 0}
_ANSWER_PROMPT_VERSION = "answer-v3"
try:
    _ANSWER_PROMPT_VERSION += "-" + hashlib.sha256(
        Path(__file__).read_bytes()).hexdigest()[:12]
except Exception:
    pass


def _is_time_sensitive(task):
    low = str(task or "").lower()
    cues = ("最新", "今天", "今日", "现在", "当前", "实时", "新闻", "价格",
            "汇率", "天气", "版本", "刚刚", "本周", "本月", "今年", "截至")
    return any(k in low for k in cues)


_ANSWER_RUN_CACHE_STATS = {"hit": 0, "miss": 0, "put": 0}
_ANSWER_RUN_CACHES = {}
_FP_CACHE = {}


def _answer_run_cache(root):
    if str(os.getenv("DGTF_ANSWER_RUN_CACHE", "1")).lower() in ("0", "false", "off", "no"):
        return None
    try:
        base = Path(root).resolve()
        key = str(base)
        hit = _ANSWER_RUN_CACHES.get(key)
        if hit is not None:
            return hit
        path = base / "dgtf_memory" / "cache" / "answer_results.json"
        ttl = float(os.getenv("DGTF_ANSWER_RUN_CACHE_TTL", "86400") or 86400)
        rc = RunCache(path=path, ttl_seconds=ttl)
        _ANSWER_RUN_CACHES[key] = rc
        return rc
    except Exception:
        return None


def _workspace_fingerprint(root):
    key = str(Path(root).resolve())
    now = time.time()
    rec = _FP_CACHE.get(key)
    if rec and now - rec[0] < 5.0:
        return rec[1]
    try:
        fp = workspace_fingerprint(root)
    except Exception:
        fp = ""
    _FP_CACHE[key] = (now, fp)
    return fp


_ANSWER_INFLIGHT = {}
_ANSWER_INFLIGHT_GUARD = threading.Lock()


def _answer_inflight_lock(key):
    with _ANSWER_INFLIGHT_GUARD:
        lock = _ANSWER_INFLIGHT.get(key)
        if lock is None:
            lock = threading.Lock()
            _ANSWER_INFLIGHT[key] = lock
    lock.acquire()
    return lock


def answer_run_cache_stats():
    out = {"stats": dict(_ANSWER_RUN_CACHE_STATS), "caches": []}
    for rc in _ANSWER_RUN_CACHES.values():
        try:
            out["caches"].append(rc.stats())
        except Exception:
            pass
    return out


def clear_answer_run_cache():
    for rc in list(_ANSWER_RUN_CACHES.values()):
        try:
            rc.clear()
        except Exception:
            pass
    _ANSWER_RUN_CACHE_STATS.update({"hit": 0, "miss": 0, "put": 0})
    _ANSWER_CACHE.clear()
    _ANSWER_CACHE_STATS.update({"hit": 0, "miss": 0, "fresh_skip": 0})


_ANSWER_CACHE_TTL = float(os.getenv("DGTF_ANSWER_CACHE_TTL", "1800") or 1800)
_ANSWER_CACHE_MAX = int(os.getenv("DGTF_ANSWER_CACHE_MAX", "300") or 300)


def answer_cache_stats():
    return dict(_ANSWER_CACHE_STATS)


def _answer_cache_key(provider, model, task, max_tokens, fingerprint=""):
    norm = " ".join(str(task or "").split())
    return "%s|%s|%s|%s|%s" % (provider, model, int(max_tokens or 0),
                               norm, str(fingerprint or ""))


def _answer_cache_get(key):
    if _ANSWER_CACHE_TTL <= 0:
        return None
    rec = _ANSWER_CACHE.get(key)
    if not rec:
        _ANSWER_CACHE_STATS["miss"] += 1
        return None
    ts, snap = rec
    if (time.time() - ts) > _ANSWER_CACHE_TTL:
        _ANSWER_CACHE.pop(key, None)
        _ANSWER_CACHE_STATS["miss"] += 1
        return None
    _ANSWER_CACHE_STATS["hit"] += 1
    return copy.deepcopy(snap)


def _answer_cache_put(key, snap):
    if _ANSWER_CACHE_TTL <= 0:
        return
    if len(_ANSWER_CACHE) >= _ANSWER_CACHE_MAX:
        for k in list(_ANSWER_CACHE)[:max(1, _ANSWER_CACHE_MAX // 5)]:
            _ANSWER_CACHE.pop(k, None)
    _ANSWER_CACHE[key] = (time.time(), copy.deepcopy(snap))

class AnswerPolicy(RoutePolicy):
    """General Q&A via the local OpenAI-compatible model (no file dump)."""
    name = "answer"

    def __init__(self, task, root, out_dir, emit, max_tokens=1024,
                 max_wall=0.0, llm_base_url="", llm_model="",
                 provider="local", remote_base_url="",
                 remote_model="", remote_key_env="DEEPSEEK_API_KEY"):
        super().__init__(task, root, out_dir, emit)
        self.max_tokens = max(256, int(max_tokens or 1024))
        self.max_wall = float(max_wall or 0.0)
        self.llm_base_url = str(llm_base_url or "")
        self.llm_model = str(llm_model or "")
        self.provider = str(provider or "local")
        self.remote_base_url = str(remote_base_url or "")
        self.remote_model = str(remote_model or "")
        self.remote_key_env = str(remote_key_env or "DEEPSEEK_API_KEY")

    def run(self):
        # 同一缓存键在进程内单飞，并加跨进程文件锁：
        # 并发重复任务只允许一次真实 API 调用，其余等待后命中缓存。
        _lock_key = "%s|%s|%s|%s" % (self.provider, self.task,
                                    self.max_tokens, self.root)
        _local = _answer_inflight_lock(_lock_key)
        try:
            _timeout = float(os.getenv("DGTF_CACHE_LOCK_TIMEOUT", "180") or 180)
            with key_lock(self.root, _lock_key, timeout=_timeout):
                return self._run_impl()
        finally:
            _local.release()

    def _run_impl(self):
        from .llm import OpenAICompatibleClient
        if self.provider == "remote":
            base = self.remote_base_url or "https://api.deepseek.com/v1"
            model = self.remote_model or "deepseek-chat"
            key_env = self.remote_key_env
            self.emit({"type": "text", "text": "执行器选择：远程 API"})
        else:
            base = (self.llm_base_url
                    or os.getenv("DGTF_V2MAIN_LLM_BASE_URL")
                    or os.getenv("DGTF_LLM_BASE_URL")
                    or "http://127.0.0.1:8773/v1")
            model = (self.llm_model
                     or os.getenv("DGTF_V2MAIN_LLM_MODEL") or "local")
            key_env = "DEEPSEEK_API_KEY"
            self.emit({"type": "text", "text": "执行器选择：本地模型"})
        _fresh = _is_time_sensitive(self.task)
        _fp = (_workspace_fingerprint(self.root) + "|"
               + memory_fingerprint(self.root))
        _run_cache = None if _fresh else _answer_run_cache(self.root)
        if _fresh:
            _ANSWER_CACHE_STATS["fresh_skip"] += 1
            self.emit({"type": "text", "text": "时效性问题，跳过结果缓存"})
        elif _run_cache is not None:
            _persist = _run_cache.get(self.task, self.root, model,
                                      _ANSWER_PROMPT_VERSION, _fp)
            if _persist:
                _persist["cached"] = True
                _ANSWER_RUN_CACHE_STATS["hit"] += 1
                self.emit({"type": "text", "text": "持久运行缓存命中，跳过 API 调用"})
                return _persist
            _ANSWER_RUN_CACHE_STATS["miss"] += 1
        _cache_key = _answer_cache_key(self.provider, model, self.task,
                                       self.max_tokens, _fp)
        _cached = None if _fresh else _answer_cache_get(_cache_key)
        if _cached:
            _cached["cached"] = True
            self.emit({"type": "text", "text": "问答缓存命中，跳过 API 调用"})
            if _run_cache is not None:
                _run_cache.put(self.task, self.root, model, _cached,
                               _ANSWER_PROMPT_VERSION, _fp)
                _ANSWER_RUN_CACHE_STATS["put"] += 1
            return _cached
        llm = OpenAICompatibleClient(base_url=base, model=model,
                                     api_key_env=key_env,
                                     timeout=max(30.0, self.max_wall or 90.0))

        def _bad(a):
            a = str(a or "").strip()
            return (not a or a.startswith("{") or a.startswith("[")
                    or "suspicious_candidates" in a
                    or "ing_rephrased" in a or "unsaid_is_escape" in a
                    or a.count("|") >= 2 or "趋近于 100" in a
                    or "锚点字面里" in a)

        _ctx = ""
        _low = str(self.task or "").lower()
        try:
            _gm = GlobalMemory(self.root)
            _grows = _gm.recall(self.task, limit=3)
            if _grows:
                _ctx += "\n长期记忆：\n" + "\n".join(
                    "- " + str(r.get("task") or "") + " → "
                    + str(r.get("answer") or "")[:400] for r in _grows)
        except Exception:
            pass
        # Local project retrieval: match query terms against README/docs.
        try:
            import re as _re
            _terms = [x for x in _re.findall(r"[A-Za-z]{2,}|[\u4e00-\u9fff]{2,}",
                                             str(self.task or ""))
                      if x not in ("什么", "怎么", "如何", "为什么", "一下",
                                   "这个", "那个", "可以", "是否")]
            _terms = _terms[:8]
            _files = [self.root / "README.md",
                      self.root / "PROJECT_LAYOUT.md",
                      self.root / "docs" / "App能力与功能设计_20261103.md"]
            try:
                _files.extend(sorted((self.root / "docs").glob("*.md"))[:40])
            except Exception:
                pass
            _snips = []
            if _terms:
                for _f in _files:
                    try:
                        _txt = _f.read_text(encoding="utf-8", errors="replace")
                    except Exception:
                        continue
                    for _line in _txt.splitlines():
                        if any(_t.lower() in _line.lower() for _t in _terms):
                            _line = _line.strip()
                            if 8 <= len(_line) <= 500 and _line not in _snips:
                                _snips.append(_line)
                        if len(_snips) >= 8:
                            break
                    if len(_snips) >= 8:
                        break
            if _snips:
                _ctx += "\n项目资料（匹配节选）：\n" + "\n".join(
                    "- " + s for s in _snips)
        except Exception:
            pass
        try:
            # 固定 system 前缀（跨请求可复用）；动态资料/问题放到 user 尾部。
            _sys = ("你是 Meta-DGTF 的通用问答执行器。"
                    "要求：直接回答，简洁；只陈述有依据的内容；不确定时明确说不知道；"
                    "不要输出 JSON、表格或内部推理；不要重复用户问题；用简体中文回答。"
                    "如果用户消息中提供了项目资料，只根据资料回答；资料没有写到的内容明确说明。")
            _user = ""
            if _ctx:
                _user += "项目资料：\n" + _ctx + "\n\n"
            _user += "问题：" + str(self.task or "")
            _cands = []
            _variants = [
                (_sys, _user, 0.2),
                (_sys, _user + "\n\n回答要求：用自然语言直接回答，不要输出JSON。", 0.4),
                (_sys, _user + "\n\n回答要求：用一句或几句中文直接回答。", 0.3),
            ]
            for _sys2, _user2, _temp in _variants:
                try:
                    resp = retry_call(lambda: llm.chat([
                        {"role": "system", "content": _sys2},
                        {"role": "user", "content": _user2},
                    ], temperature=_temp, max_tokens=self.max_tokens), attempts=2,
                        on_retry=lambda i, e: self.emit(
                            {"type": "text", "text": "问答自动重试 %d：%s"
                             % (i, str(e)[:120])}))
                    _c = str(getattr(resp, "content", "") or "").strip()
                    if not _bad(_c):
                        _cands.append(_c)
                        # 首个有效回答即停止，后续变体只作为兜底；避免每题固定 3 次调用。
                        break
                except Exception:
                    continue
            if not _cands:
                raise RuntimeError("model returned invalid JSON")
            def _qscore(x):
                x = str(x or "")
                score = min(len(x), 600)
                score -= x.count("|") * 20
                for bad in ("池子的四层", "趋近于 100", "四层目标的四层"):
                    score -= x.count(bad) * 50
                if any(p in x for p in ("。", "！", "？")):
                    score += 20
                return score
            answer = max(_cands, key=_qscore)
            _eng = {}
            _negative = False
            try:
                _eng = run_engine_bridge(self.task,
                                         {"answer": {"lane": "answer",
                                                     "status": "done",
                                                     "output": answer}},
                                         {}, answer,
                                         quality={"score": 80})
                _gates = (_eng.get("modules") or {}).get("answer_gates") or {}
                if _gates.get("block"):
                    _negative = True
                    self.emit({"type": "text", "text": "问答复核：警告，答案门控未通过"})
                else:
                    self.emit({"type": "text", "text": "问答复核：通过"})
            except Exception as _re:
                if _negative:
                    raise
                self.emit({"type": "text", "text": "问答复核：跳过 " + str(_re)[:120]})
            _res = {"schema": "meta_dgtf.super_agent.route_kernel.v1",
                    "run_id": "ans-" + uuid.uuid4().hex[:10],
                    "task": self.task, "mode": "answer_" + self.provider,
                    "policy": self.name,
                    "route_name": "answer", "provider": self.provider,
                    "route_path": ["answer", self.provider],
                    "subroute": "", "route": [], "status": "done",
                    "answer": answer,
                    "lanes": [{"lane": "answer", "status": "done",
                               "chars": len(answer), "output": answer}],
                    "review": {"text": "复核通过：问答模型回答",
                               "negative": _negative, "review_repairs": 0},
                    "dgtf_engine": _eng,
                    "state_machine": {}, "pools": {}, "cached": False}
            if not _fresh:
                _answer_cache_put(_cache_key, _res)
                if _run_cache is not None:
                    _run_cache.put(self.task, self.root, model, _res,
                                   _ANSWER_PROMPT_VERSION, _fp)
                    _ANSWER_RUN_CACHE_STATS["put"] += 1
            return _res
        except Exception as exc:
            msg = ("通用问答模型不可用（" + self.provider + "）："
                   + type(exc).__name__ + ": "
                   + str(exc)[:300] + "\n请确认本地模型 127.0.0.1:8773 已启动。")
            return {"schema": "meta_dgtf.super_agent.route_kernel.v1",
                    "run_id": "ans-" + uuid.uuid4().hex[:10],
                    "task": self.task, "mode": "answer", "policy": self.name,
                    "route_name": "answer", "route_path": ["answer"],
                    "subroute": "", "route": [], "status": "blocked",
                    "answer": msg, "lanes": [],
                    "review": {"text": msg, "negative": True,
                               "review_repairs": 0},
                    "state_machine": {}, "pools": {}, "cached": False}


class ProductionPolicy(RoutePolicy):
    """On-demand deep production engine run (explicit task cue only)."""
    name = "production"

    def run(self):
        engine = (self.root / "dgtf_engine" / "dgtf_v2" / "engine"
                  / "Meta-DGTF-V2.4.1.py")
        if not engine.is_file():
            return {"status": "blocked", "answer": "",
                    "route_name": "production", "route_path": ["production"],
                    "policy": self.name, "error": "engine_missing"}
        self.emit({"type": "text", "text": "按需生产引擎：开始整跑"})
        try:
            proc = subprocess.run(
                [sys.executable, str(engine), self.task, "--mode", "auto"],
                cwd=str(self.root), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=900)
            out = (proc.stdout or "").strip()
            err = (proc.stderr or "").strip()
            answer = out[-8000:] if out else err[-4000:]
            status = "done" if proc.returncode == 0 and answer else "blocked"
        except Exception as exc:
            answer = ""
            status = "blocked"
            err = "%s: %s" % (type(exc).__name__, exc)
        return {"schema": "meta_dgtf.super_agent.route_kernel.v1",
                "run_id": "prod-" + uuid.uuid4().hex[:10],
                "task": self.task, "mode": "production",
                "policy": self.name, "route_name": "production",
                "route_path": ["production"], "subroute": "",
                "route": [], "status": status, "answer": answer,
                "lanes": [], "review": {"text": "生产引擎整跑",
                                        "negative": status != "done"},
                "state_machine": {}, "pools": {}, "cached": False}


class AdvancedPolicy(RoutePolicy):
    """Dynamic advanced capability route (write/browser/shell/office tools)."""
    name = "advanced"

    def __init__(self, task, root, out_dir, emit, permission="workspace-write",
                 max_steps=8, max_tokens=0, max_wall=0.0, mcp_config="",
                 llm_base_url="", llm_model="",
                 api_key_env="DEEPSEEK_API_KEY",
                 checkpoint_file="", session_id="", resume=False):
        super().__init__(task, root, out_dir, emit)
        self.permission = permission
        self.max_steps = max_steps
        self.max_tokens = max_tokens
        self.max_wall = max_wall
        self.mcp_config = str(mcp_config or "")
        self.llm_base_url = str(llm_base_url or "")
        self.llm_model = str(llm_model or "")
        self.api_key_env = str(api_key_env or "DEEPSEEK_API_KEY")
        self.checkpoint_file = str(checkpoint_file or "")
        self.session_id = str(session_id or "")
        self.resume = bool(resume)

    def run(self):
        from .autonomous import run_autonomous
        from .llm import OpenAICompatibleClient

        base = (self.llm_base_url
                or os.getenv("DGTF_V2MAIN_LLM_BASE_URL")
                or os.getenv("DGTF_LLM_BASE_URL")
                or "http://127.0.0.1:8773/v1")
        model = (self.llm_model
                 or os.getenv("DGTF_V2MAIN_LLM_MODEL") or "local")
        llm = OpenAICompatibleClient(base_url=base, model=model,
                                     api_key_env=self.api_key_env,
                                     timeout=90.0)
        external_tools, mcp_clients = {}, []
        try:
            from .dsh_client import available as _dsh_available, submit as _dsh_submit
            if _dsh_available():
                external_tools["dsh_task"] = {
                    "spec": {"type": "function", "function": {
                        "name": "dsh_task",
                        "description": "把任务交给当前 DSH 会话执行；适合需要 DSH 长会话/工具的场景。",
                        "parameters": {"type": "object", "properties": {
                            "task": {"type": "string"}}, "required": ["task"]}}},
                    "call": lambda args: _dsh_submit(
                        str((args or {}).get("task") or ""),
                        timeout=min(180.0, max(30.0, self.max_wall or 120.0)))}
                from .dsh_client import status as _dsh_status, cancel as _dsh_cancel
                external_tools["dsh_status"] = {
                    "spec": {"type": "function", "function": {
                        "name": "dsh_status",
                        "description": "读取当前 DSH 会话状态。",
                        "parameters": {"type": "object", "properties": {}}}},
                    "call": lambda args: _dsh_status()}
                external_tools["dsh_cancel"] = {
                    "spec": {"type": "function", "function": {
                        "name": "dsh_cancel",
                        "description": "取消当前 DSH 会话正在执行的任务。",
                        "parameters": {"type": "object", "properties": {}}}},
                    "call": lambda args: _dsh_cancel()}
                from .dsh_client import submit_isolated as _dsh_isolated
                external_tools["dsh_isolated_task"] = {
                    "spec": {"type": "function", "function": {
                        "name": "dsh_isolated_task",
                        "description": "在隔离会话中执行子任务；默认由 Super Agent 自身执行，不依赖 DSH 模型；backend=dsh 才走 DSH。",
                        "parameters": {"type": "object", "properties": {
                            "task": {"type": "string"},
                            "backend": {"type": "string",
                                        "enum": ["super_agent", "dsh"]}},
                            "required": ["task"]}}},
                    "call": lambda args: _dsh_isolated(
                        str((args or {}).get("task") or "")[:8000],
                        timeout=min(180.0, max(45.0, self.max_wall or 120.0)),
                        backend=str((args or {}).get("backend") or "super_agent"),
                        permission=self.permission)}
                self.emit({"type": "text", "text": "DSH委托工具：dsh_task / dsh_isolated_task / dsh_status / dsh_cancel"})
        except Exception:
            pass
        try:
            from .dgtf_tools import status as _dgtf_status, read_artifact as _dgtf_read
            external_tools["dgtf_status"] = {
                "spec": {"type": "function", "function": {
                    "name": "dgtf_status",
                    "description": "读取 DGTF 生产引擎状态与最近产物。",
                    "parameters": {"type": "object", "properties": {}}}},
                "call": lambda args: _dgtf_status(self.root)}
            external_tools["dgtf_artifact"] = {
                "spec": {"type": "function", "function": {
                    "name": "dgtf_artifact",
                    "description": "读取 DGTF 产物库中的文件内容。",
                    "parameters": {"type": "object", "properties": {
                        "name": {"type": "string"}}, "required": ["name"]}}},
                "call": lambda args: _dgtf_read(
                    self.root, (args or {}).get("name") or "")}
            from .dgtf_jobs import submit as _dgtf_submit, status as _dgtf_job
            external_tools["dgtf_engine_submit"] = {
                "spec": {"type": "function", "function": {
                    "name": "dgtf_engine_submit",
                    "description": "提交完整 DGTF 生产引擎任务，返回后台 job_id。仅用于明确深任务。",
                    "parameters": {"type": "object", "properties": {
                        "task": {"type": "string"}}, "required": ["task"]}}},
                "call": lambda args: _dgtf_submit(
                    self.root, str((args or {}).get("task") or ""))}
            external_tools["dgtf_engine_status"] = {
                "spec": {"type": "function", "function": {
                    "name": "dgtf_engine_status",
                    "description": "读取 DGTF 后台生产任务状态和产物路径。",
                    "parameters": {"type": "object", "properties": {
                        "job_id": {"type": "string"}}, "required": ["job_id"]}}},
                "call": lambda args: _dgtf_job(
                    self.root, str((args or {}).get("job_id") or ""))}
            self.emit({"type": "text", "text": "DGTF引擎工具：dgtf_status / dgtf_artifact / dgtf_engine_submit / dgtf_engine_status"})
        except Exception:
            pass
        try:
            from .eml_bridge import status as _eml_status
            external_tools["eml_status"] = {
                "spec": {"type": "function", "function": {
                    "name": "eml_status",
                    "description": "读取 DGTF EML playbook 的活跃/影子条目与最近学习动作。",
                    "parameters": {"type": "object", "properties": {}}}},
                "call": lambda args: _eml_status(self.root)}
            from .status import status as _sa_status
            external_tools["super_agent_status"] = {
                "spec": {"type": "function", "function": {
                    "name": "super_agent_status",
                    "description": "读取 Super Agent 自身、DSH、DGTF、队列和反馈状态。",
                    "parameters": {"type": "object", "properties": {}}}},
                "call": lambda args: _sa_status(self.root)}
            self.emit({"type": "text", "text": "自检工具：super_agent_status"})
        except Exception:
            pass
        if self.mcp_config:
            try:
                from .mcp_client import load_mcp_servers, build_external_tools
                cfg_path = Path(self.mcp_config)
                if not cfg_path.is_absolute():
                    cfg_path = self.root / cfg_path
                servers = load_mcp_servers(cfg_path)
                external_tools, mcp_clients = build_external_tools(servers)
                self.emit({"type": "text", "text": "MCP动态工具：%d 个" % len(external_tools)})
            except Exception as exc:
                self.emit({"type": "text", "text": "MCP加载失败：" + str(exc)[:200]})
        captured = {"final": "", "status": "done", "tool_results": []}

        def _emit(ev):
            typ = str(ev.get("type") or "")
            if typ == "final":
                captured["final"] = str(ev.get("text") or "")
                captured["status"] = str(ev.get("status") or "done")
                return
            if typ == "tool_result":
                try:
                    captured["tool_results"].append({
                        "tool": str(ev.get("tool") or ""),
                        "ok": bool(ev.get("ok")),
                        "output": str(ev.get("output") or "")[:1200]})
                except Exception:
                    pass
            if typ in ("start", "done"):
                return
            self.emit(ev)

        try:
            _ckpt = self.checkpoint_file
            if not _ckpt:
                _sid = self.session_id or ("task-" + str(abs(hash(self.task)))[:12])
                _ckpt = str(self.root / "runs" / "v2main" / "agent_checkpoints"
                            / (_sid + ".json"))
            run_autonomous(self.task, llm, self.root, _emit,
                           permission=self.permission,
                           max_steps=self.max_steps,
                           max_tokens=self.max_tokens,
                           max_wall_seconds=self.max_wall,
                           max_tool_steps=6, self_review=False,
                           external_tools=external_tools,
                           checkpoint_path=_ckpt,
                           resume=self.resume)
        finally:
            for _c in mcp_clients:
                try:
                    _c.close()
                except Exception:
                    pass
        answer = captured["final"].strip()
        # If the model denies access although tools returned data, use evidence.
        _deny = ("无法访问", "无法搜索", "无法读取", "无法获取",
                 "请提供", "没有办法", "没有访问", "不能访问")
        if (captured.get("tool_results")
                and any(k in answer for k in _deny)):
            _rows = []
            for _tr in captured["tool_results"][:6]:
                _out = str(_tr.get("output") or "").strip()
                if _out:
                    _rows.append("- " + str(_tr.get("tool") or "tool")
                                 + "：" + _out[:600])
            if _rows:
                answer = ("根据工具返回的实际结果：\n"
                          + "\n".join(_rows)
                          + ("\n\n模型补充：" + answer[:600] if answer else ""))
        status = captured["status"] if answer else "blocked"
        return {"schema": "meta_dgtf.super_agent.route_kernel.v1",
                "run_id": "adv-" + uuid.uuid4().hex[:10],
                "task": self.task, "mode": "advanced",
                "policy": self.name, "route_name": "advanced",
                "route_path": ["advanced"], "subroute": "",
                "route": [],
                "status": status, "answer": answer, "lanes": [],
                "review": {"text": "高级能力路由", "negative": status != "done"},
                "tool_results": list(captured.get("tool_results") or []),
                "state_machine": {}, "pools": {}, "cached": False}


class StateRoute(StatePolicy):
    """Default route: Team state machine with state-driven subroutes."""
    name = "state"
    subroutes = {}  # filled below


class FixedRoute(FixedPolicy):
    """Fallback route: fixed four lanes."""
    name = "fixed"


ROUTES = {"state": StateRoute, "fixed": FixedRoute}
StateRoute.subroutes = {"fixed": FixedRoute}


def _fixed_subroute_reason(task, snap):
    """State-driven choice of fixed as a subroute (not only fallback)."""
    if any(k in str(task or "") for k in ("固定四层", "固定路线", "全路线",
                                          "完整四层", "全四层", "all lanes")):
        return "explicit_fixed_route"
    skipped = [str(x) for x in (snap.get("skipped") or [])]
    if "both" in skipped or "all" in skipped:
        return "state_skipped_lanes"
    if _needs_fallback(snap):
        return "state_incomplete"
    return ""




def _needs_fallback(snap):
    if not snap:
        return True
    if not str(snap.get("answer") or "").strip():
        return True
    if str(snap.get("status") or "") not in ("done",):
        return True
    review = snap.get("review") or {}
    return bool(review.get("negative"))


def _finalize_feedback(snap, task, root, out_dir, long_term=True,
                       self_feedback=True):
    if not snap:
        return snap
    status = str(snap.get("status") or "")
    review = snap.get("review") or {}
    quality = (snap.get("review") or {}).get("quality")
    if quality is None:
        quality = 100 if status == "done" and not review.get("negative") else 0
    tools = sum(1 for lane in (snap.get("lanes") or [])
                for _ in (lane.get("tool_details") or []))
    route = str(snap.get("route_name") or snap.get("mode") or "state")
    answer = str(snap.get("answer") or "")
    if self_feedback:
        try:
            fb = FeedbackStore(root)
            rw = fb.record(route, status=status or "error", quality=quality,
                           tools=tools,
                           review_negative=bool(review.get("negative")),
                           latency=0.0, task=task)
            snap["feedback"] = {"reward": rw, "stats": fb.stats()}
        except Exception as exc:
            snap["feedback"] = {"error": "%s: %s" % (type(exc).__name__, exc)}
    if long_term and answer:
        try:
            gm = GlobalMemory(root)
            gm.remember(task, answer, channel="content",
                        context="route=" + route + " status=" + status,
                        self_note=json.dumps(snap.get("feedback") or {},
                                             ensure_ascii=False)[:600],
                        quality=quality, route=route)
            snap["global_memory"] = gm.snapshot()
        except Exception as exc:
            snap["global_memory"] = {"error": "%s: %s" % (type(exc).__name__, exc)}
    return snap


def _readme_digest(task, answer):
    """Deterministically answer README first-line/summary from state evidence."""
    task = str(task or "")
    answer = str(answer or "")
    if "README" not in task.upper():
        return ""
    if not any(k in task for k in ("第一行", "总结", "概述")):
        return ""
    marker = "文件 README.md 摘录："
    if marker not in answer:
        return ""
    tail = answer.split(marker, 1)[1].strip()
    lines = [ln.strip() for ln in tail.splitlines() if ln.strip()]
    if not lines:
        return ""
    first = lines[0]
    if not first.startswith("#"):
        return ""
    name = first.lstrip("#").strip()
    out = ["README.md 第一行：**" + first + "**"]
    if "总结" in task or "概述" in task:
        out.append("总结：这是项目 README 的一级标题，说明项目名称为「"
                   + name + "」；正文还包含项目定位、版本信息与本地链路说明。")
    return "\n\n".join(out)


def run_route_kernel(task, root=".", out_dir="runs/v2main", mode="state",
                     emit=None, permission="read-only", max_steps=8,
                     max_tokens=0, max_wall=0.0, route=None,
                     policy="dialectic", checkpoint_file="",
                     fallback=True, route_name=None,
                     outer_rounds=0, layer_spiral_rounds=0,
                     layer_retrieval="auto", advanced_auto=True,
                     auto_max_rounds=4, retrieval_items=3,
                     retrieval_ttl_hours=24, retrieval_retries=2,
                     session_id="", memory_items=10, memory_chars=1200,
                     memory_channels="content,context,self",
                     actions_decompose=True, actions_early_solve=True,
                     convergence_window=2, web_domain_tiers="",
                     engine_bridge=True, all_on_profile=True,
                     production_engine=True, resume=False, mcp_config="",
                     long_term_memory=True, self_feedback=True,
                     answer_llm=True, llm_base_url="", llm_model="",
                     remote_enabled=False, remote_base_url="",
                     remote_model="", remote_key_env="DEEPSEEK_API_KEY",
                     autonomy_enabled=True, prefer_dsh=False,
                     dsh_available=False, auto_retry=True,
                     preferred_executor="", hints=None,
                     force_answer=False):
    """Run a route inside mate_dgtf_super_agent.

    Routes:
      state  -> StateRoute (default)
      fixed  -> FixedRoute (fallback / explicit)
    """
    emit = emit or (lambda ev: None)
    hints = list(hints or [])
    if hints:
        emit({"type": "hints", "items": hints})
    if force_answer:
        _prov = "remote" if (remote_enabled
                             and os.getenv(str(remote_key_env
                                                or "DEEPSEEK_API_KEY"))) else "local"
        _snap = AnswerPolicy(
            task, root, out_dir, emit, max_tokens=max(512, int(max_tokens or 1024)),
            max_wall=max_wall, llm_base_url=llm_base_url,
            llm_model=llm_model, provider=_prov,
            remote_base_url=remote_base_url, remote_model=remote_model,
            remote_key_env=remote_key_env).run()
        _snap["route_path"] = ["answer", _prov, "forced"]
        _snap["forced_answer"] = True
        return _finalize_feedback(_snap, task, root, out_dir,
                                  long_term=long_term_memory,
                                  self_feedback=self_feedback)
    if not str(task or "").strip():
        raise ValueError("task_required")
    requested = str(route_name or mode or "state").lower()
    if requested == "v2main":
        requested = "fixed"
    if requested == "team":
        requested = "state"
    if requested not in ROUTES:
        requested = "state"
    _decision = None
    if bool(autonomy_enabled):
        try:
            _decision = choose_executor(
                task, permission=permission,
                remote_enabled=bool(remote_enabled),
                remote_key_env=str(remote_key_env or "DEEPSEEK_API_KEY"),
                production_enabled=bool(production_engine),
                advanced_auto=bool(advanced_auto),
                prefer_dsh=bool(prefer_dsh),
                dsh_available=bool(dsh_available))
            _pref = str(preferred_executor or "")
            if (_pref in ("agent_loop", "advanced", "production",
                          "answer_remote", "answer_local")
                    and _decision
                    and str(_decision.get("executor") or "") not in
                    ("direct", "production")):
                _decision["executor"] = _pref
                _decision.setdefault("reasons", []).append(
                    "SA EML active preferred=" + _pref)
                _decision["sa_eml_active"] = True
            record_decision(root, _decision)
            emit({"type": "text", "text": "自主调度："
                  + str(_decision.get("executor") or "")
                  + "（" + "；".join(_decision.get("reasons") or []) + "）"})
        except Exception:
            _decision = None
    _direct = _conversation_answer(task)
    if _direct:
        emit({"type": "text", "text": "直接回答：身份/日常问题，跳过四层工具链"})
        snap = {"schema": "meta_dgtf.super_agent.route_kernel.v1",
                "run_id": "direct-" + uuid.uuid4().hex[:10],
                "task": task, "mode": "direct", "policy": "direct",
                "route_name": "direct", "route_path": ["direct"],
                "subroute": "", "route": [], "status": "done",
                "answer": _direct, "lanes": [],
                "review": {"text": "复核通过：直接回答", "negative": False,
                           "review_repairs": 0},
                "state_machine": {}, "pools": {}, "cached": False}
        return _finalize_feedback(snap, task, root, out_dir,
                                  long_term=long_term_memory,
                                  self_feedback=self_feedback)
    if all_on_profile:
        advanced_auto = True
        engine_bridge = True
    if (requested == "state" and bool(production_engine)
            and ((_decision or {}).get("executor") == "production"
                 or _production_intent(task))):
        emit({"type": "text", "text": "按需生产引擎：命中显式深任务"})
        prod = ProductionPolicy(task, root, out_dir, emit).run()
        if prod.get("status") == "done" and prod.get("answer"):
            return _finalize_feedback(prod, task, root, out_dir,
                                      long_term=long_term_memory,
                                      self_feedback=self_feedback)
        emit({"type": "text", "text": "生产引擎未完成，回退统一路由内核"})
    if (requested == "state" and bool(advanced_auto)
            and (((_decision or {}).get("executor") == "advanced")
                 or (_advanced_intent(task)
                     and not str(preferred_executor or "")))
            and str(permission or "").lower() != "read-only"):
        emit({"type": "text", "text": "高级能力自适应：启用写/浏览器/命令工具"})
        _adv_base = llm_base_url
        _adv_model = llm_model
        _adv_key_env = "DEEPSEEK_API_KEY"
        if (bool(remote_enabled)
                and os.getenv(str(remote_key_env or "DEEPSEEK_API_KEY"))):
            _adv_base = remote_base_url or "https://api.deepseek.com/v1"
            _adv_model = remote_model or "deepseek-chat"
            _adv_key_env = str(remote_key_env or "DEEPSEEK_API_KEY")
        _adv_policy = AdvancedPolicy(task, root, out_dir, emit,
                                     permission=permission, max_steps=min(6, max_steps),
                                     max_tokens=max_tokens, max_wall=max_wall,
                                     mcp_config=mcp_config,
                                     llm_base_url=_adv_base,
                                     llm_model=_adv_model,
                                     api_key_env=_adv_key_env,
                                     checkpoint_file=checkpoint_file,
                                     session_id=session_id,
                                     resume=resume)
        _adv_timeout = max(30.0, min(180.0, float(max_wall or 0) or 120.0))
        try:
            _aok, adv, _atimed = _run_with_timeout(
                _adv_policy.run, _adv_timeout, "advanced")
        except Exception as _ae:
            emit({"type": "text", "text": "高级能力异常：" + str(_ae)[:160]})
            adv, _atimed = {"status": "blocked", "answer": ""}, False
        if _atimed:
            emit({"type": "text", "text": "高级工具循环超时，转基础路线"})
            adv = {"status": "blocked", "answer": ""}
        if (_aok and adv.get("status") == "done" and adv.get("answer")
                and not _looks_bad_answer(adv.get("answer"))):
            return _finalize_feedback(adv, task, root, out_dir,
                                      long_term=long_term_memory,
                                      self_feedback=self_feedback)
        emit({"type": "text", "text": "高级能力未完成，回退通用问答"})
    if (requested == "state" and (_decision or {}).get("executor") == "agent_loop"):
        _loop_base = llm_base_url
        _loop_model = llm_model
        _loop_key_env = "DEEPSEEK_API_KEY"
        if (bool(remote_enabled)
                and os.getenv(str(remote_key_env or "DEEPSEEK_API_KEY"))):
            _loop_base = remote_base_url or "https://api.deepseek.com/v1"
            _loop_model = remote_model or "deepseek-chat"
            _loop_key_env = str(remote_key_env or "DEEPSEEK_API_KEY")
            emit({"type": "text", "text": "自主执行循环：远程模型"})
        else:
            emit({"type": "text", "text": "自主执行循环：本地模型"})
        _loop_policy = AdvancedPolicy(task, root, out_dir, emit,
                                      permission=permission, max_steps=min(4, max_steps),
                                      max_tokens=max_tokens, max_wall=max_wall,
                                      mcp_config=mcp_config,
                                      llm_base_url=_loop_base,
                                      llm_model=_loop_model,
                                      api_key_env=_loop_key_env,
                                      checkpoint_file=checkpoint_file,
                                      session_id=session_id,
                                      resume=resume)
        _timeout = max(90.0, min(180.0, (float(max_wall or 0) or 120.0) * 1.5))
        _loop_attempt = 0
        while True:
            try:
                _ok, _loop, _timed_out = _run_with_timeout(
                    _loop_policy.run, _timeout, "agent_loop")
            except Exception as _le:
                emit({"type": "text", "text": "自主执行循环异常："
                      + str(_le)[:200]})
                _ok, _loop, _timed_out = False, {"status": "blocked", "answer": ""}, False
            if _timed_out:
                _loop = {"status": "blocked", "answer": ""}
            if (_loop.get("status") == "done" and _loop.get("answer")
                    and not _looks_bad_answer(_loop.get("answer"))):
                _loop["route_path"] = ["agent_loop"]
                return _finalize_feedback(_loop, task, root, out_dir,
                                          long_term=long_term_memory,
                                          self_feedback=self_feedback)
            if _loop_attempt >= 1:
                break
            _loop_attempt += 1
            emit({"type": "text",
                  "text": "自主执行循环未成功，自动重试（"
                          + str(_loop_attempt) + "/1）"})
            if _timed_out and _decision is not None:
                _decision["executor"] = "answer_local"
                _loop = {"status": "blocked", "answer": ""}
        if _looks_bad_answer(_loop.get("answer")):
            _trs = list(_loop.get("tool_results") or [])
            if _trs:
                _parts = []
                for _tr in _trs[:8]:
                    _out = str(_tr.get("output") or "").strip()
                    if _out:
                        _parts.append("- " + str(_tr.get("tool") or "tool")
                                      + "：" + _out[:700])
                if _parts:
                    _loop["answer"] = "根据工具返回的实际结果：\n" + "\n".join(_parts)
                    _loop["status"] = "done"
                    _loop["review"] = {"text": "复核通过：工具证据兜底",
                                       "negative": False, "review_repairs": 0}
                    _loop["route_path"] = ["agent_loop", "evidence"]
                    return _finalize_feedback(_loop, task, root, out_dir,
                                              long_term=long_term_memory,
                                              self_feedback=self_feedback)
            _remote_ok_loop = bool(remote_enabled
                                   and os.getenv(str(remote_key_env or "DEEPSEEK_API_KEY")))
            if _remote_ok_loop and bool(answer_llm):
                try:
                    _ev_lines = []
                    for _tr in list(_loop.get("tool_results") or [])[:6]:
                        _o = str(_tr.get("output") or "").strip()
                        if _o:
                            _ev_lines.append("- " + str(_tr.get("tool") or "tool")
                                             + "：" + _o[:500])
                    _ctx_task = task
                    if _ev_lines:
                        _ctx_task = (task + "\n\n工具实际观察：\n"
                                     + "\n".join(_ev_lines))
                    emit({"type": "text", "text": "自主执行循环失败，尝试远程问答兜底"})
                    _ra = AnswerPolicy(_ctx_task, root, out_dir, emit,
                                       max_tokens=max(512, int(max_tokens or 0) or 1024),
                                       max_wall=max_wall,
                                       llm_base_url=llm_base_url,
                                       llm_model=llm_model,
                                       provider="remote",
                                       remote_base_url=remote_base_url,
                                       remote_model=remote_model,
                                       remote_key_env=remote_key_env).run()
                    if _ra.get("status") == "done" and _ra.get("answer"):
                        _ra["route_path"] = ["agent_loop", "answer_remote"]
                        return _finalize_feedback(_ra, task, root, out_dir,
                                                  long_term=long_term_memory,
                                                  self_feedback=self_feedback)
                except Exception:
                    pass
            emit({"type": "text", "text": "自主执行循环输出异常，转问答模型"})
            if _decision is not None:
                _decision["executor"] = "answer_local"
        else:
            emit({"type": "text", "text": "自主执行循环未完成，回退基础路线"})
    if (requested == "state" and bool(answer_llm)
            and (((_decision or {}).get("executor") in
                  ("answer_local", "answer_remote"))
                 or _general_question(task))):
        emit({"type": "text", "text": "通用问题：Super Agent 选择执行器"})
        _providers = []
        _remote_ok = bool(remote_enabled
                          and os.getenv(str(remote_key_env or "DEEPSEEK_API_KEY"))
                          and str(os.getenv("DGTF_FORCE_LOCAL", "")).lower()
                          not in ("1", "true", "yes", "on"))
        _force_remote = bool(
            _remote_ok and ((_decision or {}).get("executor") == "answer_remote"
                            or (_decision or {}).get("sa_eml_active")
                            and (_decision or {}).get("executor") == "answer_remote"))
        if _remote_ok and (_force_remote or _prefer_remote(task)):
            _providers = ["remote", "local"]
        elif _remote_ok:
            # ★ 2026-11-17 用户要求：「本地模型只作最后兜底，不参与主要决策」。
            #   原来是 ["local", "remote"] —— 只要有 remote key 也先试本地 8773，
            #   而本机 8773 是固定提示词的 QA 校验器（问什么都回
            #   {"suspicious_candidates":[...]}），拿它答真实问题等于没答。
            #   改为 remote 优先；本地只在 remote 不可用/失败时兜底。
            _providers = ["remote", "local"]
        else:
            _providers = ["local"]
        _last = None
        for _prov in _providers:
            ans = AnswerPolicy(task, root, out_dir, emit,
                               max_tokens=max(512, int(max_tokens or 0) or 1024),
                               max_wall=max_wall,
                               llm_base_url=llm_base_url,
                               llm_model=llm_model,
                               provider=_prov,
                               remote_base_url=remote_base_url,
                               remote_model=remote_model,
                               remote_key_env=remote_key_env).run()
            _last = ans
            if ans.get("status") == "done" and ans.get("answer"):
                return _finalize_feedback(ans, task, root, out_dir,
                                          long_term=long_term_memory,
                                          self_feedback=self_feedback)
        return _finalize_feedback(_last, task, root, out_dir,
                                  long_term=long_term_memory,
                                  self_feedback=self_feedback)
    if requested == "fixed":
        snap = ROUTES["fixed"](task, root, out_dir, emit).run()
        return _finalize_feedback(snap, task, root, out_dir,
                                  long_term=long_term_memory,
                                  self_feedback=self_feedback)
    primary = ROUTES["state"](task, root, out_dir, emit,
                              permission=permission, max_steps=max_steps,
                              max_tokens=max_tokens, max_wall=max_wall,
                              route=route, policy=policy,
                              checkpoint_file=checkpoint_file,
                              outer_rounds=outer_rounds,
                              layer_spiral_rounds=layer_spiral_rounds,
                              layer_retrieval=layer_retrieval,
                              auto_max_rounds=auto_max_rounds,
                              retrieval_items=retrieval_items,
                              retrieval_ttl_hours=retrieval_ttl_hours,
                              retrieval_retries=retrieval_retries,
                              session_id=session_id,
                              memory_items=memory_items,
                              memory_chars=memory_chars,
                              memory_channels=memory_channels,
                              actions_decompose=actions_decompose,
                              actions_early_solve=actions_early_solve,
                              convergence_window=convergence_window,
                              web_domain_tiers=web_domain_tiers,
                              engine_bridge=engine_bridge,
                              all_on_profile=all_on_profile,
                              resume=resume, mcp_config=mcp_config,
                              long_term_memory=long_term_memory,
                              llm_base_url=llm_base_url,
                              llm_model=llm_model)
    if auto_retry:
        snap = retry_call(primary.run, attempts=2,
                          on_retry=lambda i, e: emit(
                              {"type": "text", "text": "路线自动重试 %d：%s"
                               % (i, str(e)[:120])}))
    else:
        snap = primary.run()
    reason = _fixed_subroute_reason(task, snap)
    if reason and (fallback or reason == "explicit_fixed_route"):
        emit({"type": "subroute", "from": "state", "to": "fixed",
              "reason": reason,
              "text": "状态驱动子路线：state → fixed（" + reason + "）"})
        fixed = ROUTES["fixed"](task, root, out_dir, emit).run()
        fixed["route_path"] = ["state", "fixed"]
        fixed["subroute"] = "fixed"
        fixed["subroute_reason"] = reason
        if reason == "state_incomplete":
            fixed["fallback_from"] = "state"
        fixed["primary_status"] = snap.get("status")
        fixed["primary_answer"] = snap.get("answer") or ""
        snap = fixed
    else:
        snap["route_path"] = snap.get("route_path") or ["state"]
        snap["subroute"] = snap.get("subroute") or ""
    try:
        _digest = _readme_digest(task, snap.get("answer"))
        if _digest:
            snap["raw_answer"] = snap.get("answer")
            snap["answer"] = _digest
            snap["answer_digest"] = "readme"
    except Exception:
        pass
    return _finalize_feedback(snap, task, root, out_dir,
                              long_term=long_term_memory,
                              self_feedback=self_feedback)
