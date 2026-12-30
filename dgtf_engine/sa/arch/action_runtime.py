# -*- coding: utf-8 -*-
"""SA 统一行动运行时：LLM + 工具 + 行动 + 规则兜底。

目标：
  · 单一入口决定「规则 / LLM / 联动」哪条路径；
  · 规则兜底保证 LLM 失败时仍可行动；
  · 每个行动带 trace_id 和候选/选择/耗时，可追溯；
  · standalone / linked 两种执行形态；
  · 动作只能是白名单工具，模型不能直接操作 DOM/shell。
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path

from dgtf_engine.sa.arch import app_ops, app_tools, preflight
from dgtf_engine.sa.arch import state_io as _state

TRACE_DIR = Path("dgtf_memory") / "action_traces"
STATS_PATH = Path("dgtf_memory") / "sa_feedback" / "action_stats.json"
CIRCUIT_PATH = Path("dgtf_memory") / "sa_feedback" / "backend_circuit.json"
CONTROL_HINTS = ("面板", "界面", "视图", "打开", "切换", "切到", "刷新",
                 "控制", "执行命令", "运行命令", "暂停", "恢复")
COMPOUND_HINTS = ("并", "然后", "同时", "以及", "再")


_UI_INTENT = ("打开", "查看", "切到", "切换到", "进入", "显示",
              "看看", "看一下", "回到", "跳转", "返回", "刷新")


def looks_like_control(task: str) -> bool:
    t = str(task or "")
    # ★ 2026-11-23：URL 抓取/显式 shell 任务不是 App 控制，交给 SA 直连能力。
    if re.search(r"https?://", t) or any(k in t for k in (
            "网页", "网站", "抓取", "下载 http")):
        return False
    if any(k in t for k in ("自动项目", "全自动项目")):
        return False
    if re.search(r"(?:shell\s*命令|执行命令|运行命令)\s*[：:]", t) \
            and ("确认执行" in t or "批准执行" in t):
        return False
    if any(x in t for x in CONTROL_HINTS):
        return True
    # ★ 2026-11-20 第二十二轮：视图别名单命中不再直接判控制——否则
    #   「架构E2E演练：确认 11 层与发布产物」因含「产物」被误判成打开产物库，
    #   dry_run 走 ActionRuntime 而不走架构 dispatch（sa_arch_e2e 判红）。
    #   规则：视图别名 + 明确 UI 意图动词，或任务本身是短促的纯视图名。
    _view = app_ops.detect_view(t)
    if _view:
        if any(v in t for v in _UI_INTENT):
            return True
        return len(t.strip()) <= 8
    return bool(app_ops.detect_operation(t)[0])


def _is_compound(task: str) -> bool:
    t = str(task or "")
    return any(x in t for x in COMPOUND_HINTS)


def _atomic_write(path: Path, obj) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        pass


class ActionStats:
    def __init__(self, root="."):
        self.root = Path(root)
        self.path = self.root / STATS_PATH

    def load(self) -> dict:
        return _state.read_json(self.path) or {"schema": "dgtf.sa.action_stats.v1",
                                              "rows": {}}

    def record_many(self, items) -> None:
        """一次 load + 一次写：同一次 run 的多条统计合并，减少 open 放大。

        items: [(source, kind, ok, latency_ms), ...]
        """
        items = [x for x in (items or []) if x]
        if not items:
            return
        # ★ [SA V0.16.11] 整段 load→改→store 事务持同一路径锁；否则并发
        #   dispatch/arch 各自读到旧 rows，后写者覆盖前写者，丢样本。
        with _state.path_lock(self.path):
            d = self.load()
            rows = dict(d.get("rows") or {})
            for source, kind, ok, latency_ms in items:
                key = "%s|%s" % (source, kind)
                row = dict(rows.get(key) or {"n": 0, "ok": 0, "latency_ms": 0.0})
                row["n"] = int(row.get("n") or 0) + 1
                row["ok"] = int(row.get("ok") or 0) + (1 if ok else 0)
                row["latency_ms"] = round(
                    float(row.get("latency_ms") or 0) * 0.8
                    + float(latency_ms) * 0.2, 2)
                rows[key] = row
            _state.store_json(
                self.path,
                {"schema": "dgtf.sa.action_stats.v1", "rows": rows,
                 "updated_at": time.time()})

    def record(self, source: str, kind: str, ok: bool,
               latency_ms: float = 0.0) -> dict:
        self.record_many([(source, kind, ok, latency_ms)])
        return dict((self.load().get("rows") or {}).get(
            "%s|%s" % (source, kind)) or {})


class ActionRuntime:
    def __init__(self, root=".", llm=None, execute_commands: bool = False,
                 command_mode: str = "auto", max_tool_rounds: int = 2,
                 permission: str = "workspace-write"):
        self.root = Path(root)
        self.llm = llm
        self.execute_commands = bool(execute_commands)
        self.command_mode = str(command_mode or "auto")
        self.permission = str(permission or "workspace-write")
        try:
            self.max_tool_rounds = max(1, min(4, int(max_tool_rounds or 2)))
        except (TypeError, ValueError):
            self.max_tool_rounds = 2
        self.stats = ActionStats(root)

    # ── plan candidates ─────────────────────────────────────────────
    def _rule_plan(self, task: str) -> dict | None:
        actions = []
        # App 页面/受控操作：注册表优先，覆盖全部真实 sheet-page。
        _is_cmd_task = any(x in task for x in ("执行命令", "运行命令"))
        _v = "" if _is_cmd_task else app_ops.detect_view(task)
        _op, _ = (("", {}) if _is_cmd_task
                  else app_ops.detect_operation(task))
        _open_verb = any(x in task for x in ("打开", "进入", "切到", "切换", "显示", "返回"))
        if _op and (not _v or not _open_verb):
            if _op == "close_sheet":
                actions.append({"name": "close_sheet", "label": "回到主对话"})
            else:
                _vr = app_ops.ToolRegistry().validate_operation(_op, {})
                if not _vr.get("ok"):
                    # 缺少必填参数/敏感输入：交给 LLM/普通对话追问，不盲目执行。
                    return None
                actions.append(_vr["action"])
            return {"ok": True, "source": "rule", "kind": "app_actions",
                    "actions": actions, "command": "",
                    "reason": "app_operation_registry"}
        if _v:
            actions.append(app_ops.view_action(_v))
            if "刷新" in task:
                actions.append({"name": "refresh_all", "label": "刷新 App 全部数据"})
            return {"ok": True, "source": "rule", "kind": "app_actions",
                    "actions": actions, "command": "",
                    "reason": "view_registry"}
        act = preflight.app_action(task)
        if act:
            actions.append(act)
        command = ""
        try:
            from dgtf_engine.sa.arch.app_control import _command_text
            command = _command_text(task)
        except Exception:
            command = ""
        if command:
            from dgtf_engine.sa import executor_port
            ok, why, argv = executor_port.resolve_cmd({"cmd": command})
            if ok:
                actions.append({"name": "run_command", "command": command,
                                "argv": argv, "label": "白名单命令"})
        if act and "刷新" in task:
            actions.append({"name": "refresh_all", "label": "刷新 App 全部数据"})
        if not actions:
            return None
        return {"ok": True, "source": "rule", "kind": "app_actions",
                "actions": actions, "command": command,
                "reason": "deterministic_preflight"}

    def _llm_plan(self, task: str, max_rounds: int = 1) -> dict | None:
        if self.llm is None:
            return None
        try:
            out = app_tools.plan_with_llm(
                task, self.llm,
                execute_commands=self.execute_commands,
                max_rounds=max_rounds)
        except Exception as exc:
            return {"ok": False, "source": "llm", "kind": "llm_error",
                    "error": str(exc)[:300]}
        if not out.get("ok"):
            return {"ok": False, "source": "llm", "kind": "llm_no_action",
                    "error": out.get("error") or "no_action",
                    "content": out.get("content") or ""}
        actions = list(out.get("actions") or [])
        return {"ok": True, "source": "llm", "kind": "app_actions",
                "actions": actions, "command": "",
                "reason": "llm_tool_calling",
                "rounds": int(out.get("rounds") or 1)}

    # ── selection ───────────────────────────────────────────────────
    def _score(self, plan: dict, mode: str, compound: bool) -> float:
        source = str(plan.get("source") or "")
        n = len(plan.get("actions") or [])
        base = {"rule": 0.86, "llm": 0.68}.get(source, 0.5)
        st = (self.stats.load().get("rows") or {}).get(
            source + "|" + str(plan.get("kind") or "")) or {}
        if int(st.get("n") or 0):
            base += (float(st.get("ok") or 0) / max(1, int(st.get("n")))) * 0.06
            base -= min(0.10, float(st.get("latency_ms") or 0) / 20000.0)
        if mode == "rule":
            base += 0.2 if source == "rule" else -0.2
        elif mode == "llm":
            base += 0.2 if source == "llm" else -0.2
        elif compound:
            base += 0.10 if source == "llm" else -0.05
            base += min(0.05, n * 0.01)
        return round(base, 4)

    def _select(self, task: str, mode: str):
        mode = "auto" if mode not in ("auto", "rule", "llm", "single", "linked") else mode
        compound = _is_compound(task)
        plans = []
        rule = self._rule_plan(task)
        if rule:
            plans.append(rule)
        # 规则已覆盖复合需求时不必再调 LLM（省成本/降延迟）。
        need_llm = self.llm is not None and (
            rule is None or mode in ("llm", "linked")
            or (mode == "auto" and compound and len(rule.get("actions") or []) < 2))
        if need_llm:
            llm = self._llm_plan(
                task, max_rounds=(self.max_tool_rounds
                                  if (compound or mode == "linked") else 1))
            if llm:
                plans.append(llm)
        if not plans:
            return None, [], "no_candidate", compound
        for p in plans:
            p["score"] = self._score(p, mode, compound)
        plans.sort(key=lambda x: -float(x.get("score") or 0))
        chosen = plans[0]
        if mode == "single" and chosen.get("actions"):
            chosen = dict(chosen)
            chosen["actions"] = chosen["actions"][:1]
        if mode == "linked" and not compound:
            # 显式 linked：至少保留全部动作；规则动作多时已覆盖。
            pass
        return chosen, plans, "selected", compound

    # ── execute / trace ─────────────────────────────────────────────
    def run(self, task: str, *, mode: str = "auto",
            execute_commands: bool | None = None,
            command_mode: str | None = None) -> dict:
        task = str(task or "").strip()
        tid = "act-" + uuid.uuid4().hex[:12]
        t0 = time.time()
        trace = {"schema": "dgtf.sa.action_trace.v1", "trace_id": tid,
                 "task": task, "mode_requested": mode,
                 "started": time.time(), "candidates": [], "steps": [],
                 "fallback": "", "selected": "", "actions": []}
        if not task:
            return {"ok": False, "error": "task_required", "trace_id": tid}
        chosen, plans, reason, compound = self._select(task, mode)
        trace["candidates"] = [
            {"source": p.get("source"), "kind": p.get("kind"),
             "score": p.get("score"), "actions": len(p.get("actions") or []),
             "reason": p.get("reason") or p.get("error") or ""}
            for p in plans
        ]
        if chosen is None:
            trace["fallback"] = "chat"
            trace["steps"].append({"step": "select", "ok": False,
                                   "reason": "no_rule_or_tool"})
            out = {"ok": False, "kind": "fallback_chat",
                   "fallback": "chat", "trace_id": tid,
                   "trace": trace,
                   "final": "未命中 App 控制规则；转普通 SA 对话"}
            self._save_trace(trace)
            return out
        trace["selected"] = chosen.get("source") or ""
        trace["mode_selected"] = ("linked" if (compound or mode == "linked")
                                  else "standalone")
        actions = list(chosen.get("actions") or [])
        trace["actions"] = actions
        executed = []
        use_exec = (self.execute_commands if execute_commands is None
                    else bool(execute_commands))
        for a in actions:
            step = {"step": "action", "name": a.get("name"), "ok": True}
            _is_write_op = (a.get("name") == "app_operation"
                            and str(a.get("method") or "").upper() == "POST")
            if self.permission == "read-only" and _is_write_op:
                step.update({"ok": False, "executed": False,
                             "blocked": "read_only_operation"})
            elif (a.get("name") == "run_command"
                  and self.permission == "read-only"):
                step.update({"ok": False, "executed": False,
                             "blocked": "read_only_permission"})
            elif a.get("name") == "run_command":
                from dgtf_engine.sa.arch.command_policy import execute as _cmd_exec
                _out = _cmd_exec(
                    str(a.get("command") or ""), root=self.root,
                    mode=command_mode or self.command_mode,
                    execute_it=use_exec,
                    stdin=str(a.get("stdin") or ""),
                    timeout_s=float(a.get("timeout_s") or 30),
                    allow_risk=bool(a.get("allow_risk")),
                    permission=self.permission)
                step.update({"ok": bool(_out.get("ok")),
                             "executed": bool(_out.get("executed")),
                             "command_mode": _out.get("mode"),
                             "detail": _out})
                try:
                    self.stats.record("command",
                                      str(_out.get("mode") or "auto"),
                                      bool(_out.get("ok")), 0.0)
                except Exception:
                    pass
            else:
                step.update({"executed": False, "frontend": True})
            executed.append(step)
            trace["steps"].append(step)
        ok = all(s.get("ok") for s in executed)
        trace["finished"] = time.time()
        trace["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
        trace["ok"] = ok
        trace["reason"] = reason
        trace["compound"] = compound
        self.stats.record(str(chosen.get("source") or ""),
                          str(chosen.get("kind") or ""), ok,
                          trace["elapsed_ms"])
        self._save_trace(trace)
        return {"ok": ok, "kind": "app_actions", "source": chosen.get("source"),
                "actions": actions, "trace_id": tid, "trace": trace,
                "mode": trace["mode_selected"], "final": "已执行 App 控制",
                "results": executed}

    def ack(self, trace_id: str, index: int = 0, ok: bool = True,
            source: str = "frontend", approved: bool | None = None) -> dict:
        """前端执行回执：补齐 trace 并记录真实执行结果。"""
        p = self.root / TRACE_DIR / (str(trace_id or "") + ".json")
        try:
            trace = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            trace = {"schema": "dgtf.sa.action_trace.v1",
                     "trace_id": str(trace_id or "")}
        acks = list(trace.get("acks") or [])
        _ack = {"index": int(index or 0), "ok": bool(ok),
                "source": str(source or "frontend"), "ts": time.time()}
        if approved is not None:
            _ack["approved"] = bool(approved)
        acks.append(_ack)
        trace["acks"] = acks
        try:
            self.stats.record(str(source or "frontend"), "ack", bool(ok), 0.0)
        except Exception:
            pass
        _atomic_write(p, trace)
        return trace

    def approve(self, trace_id: str, index: int, approver: str,
                role: str, approved: bool, reason: str = "") -> dict:
        """高风险动作审批：角色/审批人/原因写入 trace。"""
        role = str(role or "").lower()
        if role not in ("owner", "operator"):
            return {"ok": False, "error": "role_not_allowed", "role": role}
        approver = str(approver or "").strip()
        if not approver:
            return {"ok": False, "error": "approver_required"}
        p = self.root / TRACE_DIR / (str(trace_id or "") + ".json")
        try:
            trace = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {"ok": False, "error": "trace_not_found"}
        actions = list(trace.get("actions") or [])
        try:
            a = actions[int(index)]
        except (IndexError, TypeError, ValueError):
            return {"ok": False, "error": "action_not_found"}
        if not (a.get("confirm") or a.get("risk") in ("critical", "high")):
            return {"ok": False, "error": "not_high_risk"}
        rows = list(trace.get("approvals") or [])
        rows.append({"index": int(index), "approver": approver,
                     "role": role, "approved": bool(approved),
                     "reason": str(reason or "")[:500], "ts": time.time()})
        trace["approvals"] = rows
        a["approved"] = bool(approved)
        actions[int(index)] = a
        trace["actions"] = actions
        _atomic_write(p, trace)
        try:
            self.stats.record("approval", role, bool(approved), 0.0)
        except Exception:
            pass
        return {"ok": True, "trace": trace}

    def list_approvals(self, limit: int = 50, offset: int = 0,
                       status: str = "", q: str = "") -> list[dict]:
        """列出最近包含审批记录的 trace，支持筛选/分页。"""
        rows = []
        status = str(status or "").lower()
        q = str(q or "").lower()
        try:
            files = sorted((self.root / TRACE_DIR).glob("*.json"),
                           key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception:
            files = []
        for f in files:
            try:
                t = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            aps = list(t.get("approvals") or [])
            if not aps:
                continue
            approved = bool(aps and aps[-1].get("approved"))
            if status == "approved" and not approved:
                continue
            if status == "rejected" and approved:
                continue
            row = {
                "trace_id": str(t.get("trace_id") or f.stem),
                "task": str(t.get("task") or "")[:200],
                "approvals": aps[-5:],
                "approved": approved,
                "actions": [{"name": a.get("name"),
                             "operation": a.get("operation"),
                             "risk": a.get("risk"),
                             "approved": a.get("approved")}
                            for a in (t.get("actions") or [])],
                "mtime": f.stat().st_mtime,
            }
            if q:
                hay = (row["trace_id"] + " " + row["task"] + " "
                       + " ".join(str(a.get("approver") or "") + " "
                                  + str(a.get("reason") or "") for a in aps)).lower()
                if q not in hay:
                    continue
            rows.append(row)
        off = max(0, int(offset or 0))
        lim = max(1, int(limit or 50))
        return rows[off:off + lim]

    def _save_trace(self, trace: dict) -> None:
        _atomic_write(self.root / TRACE_DIR / (str(trace.get("trace_id")) + ".json"),
                      trace)

    def get_trace(self, trace_id: str) -> dict:
        p = self.root / TRACE_DIR / (str(trace_id or "") + ".json")
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}


def trace_arch(root, arch: dict) -> str:
    """把普通 SA run（backend/DAG/native）也纳入统一 action trace。"""
    root = Path(root)
    rid = str((arch or {}).get("run_id") or ("run-" + uuid.uuid4().hex[:10]))
    tid = "arch-" + rid
    eng = dict((arch or {}).get("engine") or {})
    meta = dict(eng.get("meta") or {})
    plan = dict(meta.get("orchestration_plan") or {})
    mode = str(plan.get("mode") or eng.get("backend") or "")
    backends = list(plan.get("backends") or [])
    if not backends and eng.get("backend"):
        backends = [str(eng.get("backend"))]
    try:
        ms = float(arch.get("ms") or eng.get("ms") or 0)
    except (TypeError, ValueError):
        ms = 0.0
    status = str(arch.get("status") or "")
    ok = status in ("pass", "warn", "degraded")
    _cls = task_class(str(arch.get("task") or ""))
    # ★ [SA V0.16.11] dispatch 已按真实尝试逐条记账时，这里只补运行级
    #   arch 汇总，不再按「整次运行状态 × 计划候选」重复记 backend 成败。
    _l6 = dict(meta.get("l6_accounting") or {})
    _dispatch_stats_owned = bool(_l6.get("stats"))
    candidates = [{"source": "arch", "kind": b, "score": None,
                   "reason": "backend_candidate"} for b in backends]
    if not candidates:
        candidates = [{"source": "arch", "kind": mode or "native",
                       "score": None, "reason": "selected_plan"}]
    trace = {
        "schema": "dgtf.sa.action_trace.v1", "trace_id": tid,
        "arch_run_id": rid, "task": str(arch.get("task") or ""),
        "mode_requested": "auto", "mode_selected": mode,
        "source": "arch", "selected": eng.get("name") or mode,
        "candidates": candidates,
        "actions": list(arch.get("tools") or []),
        "steps": [{"step": "attempt", "backend": str(a.get("backend") or ""),
                   "ok": bool(a.get("ok"))}
                  for a in (arch.get("attempts") or [])],
        "ok": ok, "status": status, "elapsed_ms": round(ms, 1),
        "started": arch.get("created_at") or 0,
        "finished": arch.get("finished_at") or 0,
        "compound": False, "reason": "backend_orchestration",
        "task_class": _cls,
        "reward": (arch.get("feedback_memory") or {}).get("reward"),
    }
    _atomic_write(root / TRACE_DIR / (tid + ".json"), trace)
    try:
        _rows = [("arch", mode or "unknown", ok, ms)]
        if not _dispatch_stats_owned:
            _brows = backends or [str(eng.get("backend") or mode or "unknown")]
            for _b in _brows:
                if _b:
                    _rows.append(("backend", str(_b), ok,
                                  ms / max(1, len(_brows))))
                    _rows.append(("backend_class",
                                  "%s|%s" % (str(_b), _cls), ok,
                                  ms / max(1, len(_brows))))
        ActionStats(root).record_many(_rows)
    except Exception:
        pass
    return tid


def preferred_backend(root=".", min_n: int = 3) -> str:
    """从 ActionStats 的 backend|name 行中选动态最优后端。"""
    try:
        rows = (ActionStats(root).load().get("rows") or {})
    except Exception:
        return ""
    best = None
    for key, row in rows.items():
        if not str(key).startswith("backend|"):
            continue
        n = int((row or {}).get("n") or 0)
        if n < int(min_n):
            continue
        name = str(key).split("|", 1)[1]
        ok = int((row or {}).get("ok") or 0) / max(1, n)
        lat = float((row or {}).get("latency_ms") or 0)
        score = ok - min(0.3, lat / 30000.0)
        if best is None or score > best[0]:
            best = (score, name)
    return best[1] if best else ""


def trace_route(root, task: str, ctx: dict, registry) -> dict:
    """记录 backend/DAG/native 路由候选与选择（不执行）。"""
    try:
        from dgtf_engine.sa import backend_dispatch as _bd
        p = _bd.plan(str(task or ""), dict(ctx or {}), registry)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300], "trace_id": ""}
    tid = "route-" + uuid.uuid4().hex[:12]
    chain = list(p.get("chain") or [])
    _rows = {}
    try:
        _rows = (ActionStats(root).load().get("rows") or {})
    except Exception:
        _rows = {}
    _cands = []
    for i, name in enumerate(chain):
        _row = _rows.get("backend|" + str(name)) or {}
        _n = int(_row.get("n") or 0)
        _score = None
        if _n:
            _score = round(int(_row.get("ok") or 0) / max(1, _n)
                           - min(0.4, float(_row.get("latency_ms") or 0)
                                 / 30000.0), 4)
        _cands.append({"source": "backend", "kind": name,
                       "score": _score, "n": _n,
                       "reason": "plan_chain", "ordinal": i})
    trace = {
        "schema": "dgtf.sa.action_trace.v1", "trace_id": tid,
        "task": str(task or ""), "mode_requested": "auto",
        "mode_selected": "backend_route", "source": "route",
        "selected": chain[0] if chain else "",
        "candidates": _cands,
        "preferred_by_stats": next(
            (c["kind"] for c in sorted(
                [c for c in _cands if c.get("score") is not None],
                key=lambda x: -float(x["score"]))), ""),
        "unavailable": p.get("unavailable") or [],
        "reasons": p.get("reasons") or [],
        "actions": [], "steps": [], "ok": bool(chain),
        "status": "ok" if chain else "no_backend",
        "compound": False, "reason": "backend_route_plan",
    }
    _atomic_write(Path(root) / TRACE_DIR / (tid + ".json"), trace)
    try:
        ActionStats(root).record("route",
                                 "backend" if chain else "none",
                                 bool(chain), 0.0)
    except Exception:
        pass
    return trace


def route_preference(root, task: str, ctx: dict, registry,
                     min_n: int = 2) -> str:
    """在本次 plan 候选链内，用 ActionStats 的 backend|name 选动态最优。"""
    try:
        from dgtf_engine.sa import backend_dispatch as _bd
        p = _bd.plan(str(task or ""), dict(ctx or {}), registry)
    except Exception:
        return ""
    chain = list(p.get("chain") or [])
    if not chain:
        return ""
    try:
        rows = (ActionStats(root).load().get("rows") or {})
    except Exception:
        return ""
    best = None
    for name in chain:
        row = rows.get("backend|" + str(name)) or {}
        n = int(row.get("n") or 0)
        if n < int(min_n):
            continue
        ok = int(row.get("ok") or 0) / max(1, n)
        lat = float(row.get("latency_ms") or 0)
        score = ok - min(0.4, lat / 30000.0)
        if best is None or score > best[0]:
            best = (score, name)
    return best[1] if best else ""


def task_class(task: str) -> str:
    """粗粒度任务类别，用于分层熔断：chat / tool / write。"""
    try:
        from dgtf_engine.sa.backend_dispatch import needs_tools as _nt, write_intent as _wi
        if _wi(task):
            return "write"
        if _nt(task):
            return "tool"
    except Exception:
        pass
    return "chat"


def failing_backends(root=".", min_n: int = 4, max_success: float = 0.35,
                     cooldown_s: float = 600.0,
                     task_cls: str = "") -> list:
    """熔断器（公开入口）：读-判-写全程持 backend_circuit.json 路径锁。

    ★ [SA V0.16.11] 并发请求/自动刷新同时改熔断台账时，不再互相覆盖。
    """
    cpath = Path(root) / CIRCUIT_PATH
    with _state.path_lock(cpath):
        return _failing_backends_locked(
            root, min_n=min_n, max_success=max_success,
            cooldown_s=cooldown_s, task_cls=task_cls)


def _failing_backends_locked(root=".", min_n: int = 4,
                             max_success: float = 0.35,
                             cooldown_s: float = 600.0,
                             task_cls: str = "") -> list:
    """熔断器：样本足够且成功率过低的后端本轮 exclude。

    - 首次失败：打开熔断，立即排除；
    - 冷却到期：允许一次探测（不下发 exclude），让后端有机会恢复；
    - 探测再失败会重新计数并再次熔断；
    - task_cls 非空时优先用 backend_class|name|class 统计，样本不足回退聚合。
    """
    try:
        rows = (ActionStats(root).load().get("rows") or {})
    except Exception:
        return []
    cpath = Path(root) / CIRCUIT_PATH
    try:
        circ = json.loads(cpath.read_text(encoding="utf-8"))
    except Exception:
        circ = {"schema": "dgtf.sa.backend_circuit.v1", "backends": {}}
    books = dict(circ.get("backends") or {})
    now = time.time()
    cls = str(task_cls or "")
    fail = {}
    for key, row in rows.items():
        name = ""
        if str(key).startswith("backend_class|"):
            _, name, c = str(key).split("|", 2)
            if cls and c != cls:
                continue
        elif str(key).startswith("backend|"):
            name = str(key).split("|", 1)[1]
            if cls:
                # 已有 class 统计时不要用聚合覆盖
                ck = "backend_class|%s|%s" % (name, cls)
                if int((rows.get(ck) or {}).get("n") or 0) >= int(min_n):
                    continue
        else:
            continue
        n = int((row or {}).get("n") or 0)
        if n < int(min_n):
            continue
        ok = int((row or {}).get("ok") or 0) / max(1, n)
        if ok < float(max_success):
            fail[name] = {"n": n, "success": round(ok, 4), "class": cls}
    exclude = []
    # ★ [SA V0.16.10] 保留未进入本次 fail 名单的既有冷却记录；
    # ★ [SA V0.16.11] 按完整 key（含 task_cls）判断是否会被本次重写：
    #   原来按 backend 名判断，某 backend 在 tool 类失败会把 chat 类既有
    #   冷却/退避记录顺手删掉。现在别的 class 记录一律保留。
    target_keys = set()
    for _n0 in fail:
        target_keys.add(("%s|%s" % (cls, _n0)) if cls else str(_n0))
    books_new = {}
    for _k0, _r0 in books.items():
        if str(_k0) not in target_keys:
            books_new[str(_k0)] = _r0
    base_cd = max(1.0, float(cooldown_s or 600.0))
    for name, info in fail.items():
        ckey = "%s|%s" % (cls, name) if cls else name
        rec = dict(books.get(ckey) or {})
        opened = float(rec.get("opened_at") or 0)
        next_at = float(rec.get("next_probe_at") or 0)
        if opened and now < (next_at or (opened + base_cd)):
            rec["n"] = info["n"]; rec["success"] = info["success"]
            rec["state"] = "open"; rec["class"] = cls
            books_new[ckey] = rec
            exclude.append(name)
        elif opened:
            rec["state"] = "probing"
            rec["probes"] = int(rec.get("probes") or 0) + 1
            rec["last_probe_at"] = now
            rec["opened_at"] = 0
            rec["next_probe_at"] = 0
            rec["n"] = info["n"]; rec["success"] = info["success"]
            rec["class"] = cls
            books_new[ckey] = rec
        else:
            strikes = int(rec.get("strikes") or 0) + 1
            use_cd = min(base_cd * (2 ** min(3, strikes - 1)), base_cd * 8)
            rec.update({"state": "open", "opened_at": now,
                        "next_probe_at": now + use_cd,
                        "cooldown_s": round(use_cd, 2),
                        "n": info["n"], "success": info["success"],
                        "class": cls, "strikes": strikes})
            books_new[ckey] = rec
            exclude.append(name)
    circ["backends"] = books_new
    circ["updated_at"] = now
    try:
        _atomic_write(cpath, circ)
    except Exception:
        pass
    return sorted(exclude)


def _circuit_raw(root=".") -> dict:
    p = Path(root) / CIRCUIT_PATH
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError("not object")
        return d
    except Exception:
        return {"schema": "dgtf.sa.backend_circuit.v1", "backends": {}}


def circuit_status(root=".", now=None) -> dict:
    """只读熔断台账 + 实时 active/blocked/剩余冷却（与 circuit_blocked_names 同口径）。

    ★ [SA V0.16.21] 原实现原样返回 JSON：过期的 state=open 仍被读成“熔断中”，
    与 backend_router.circuit_blocked_names 的 now < next_probe_at 判断不一致。
    """
    d = _circuit_raw(root)
    books = d.get("backends") if isinstance(d.get("backends"), dict) else {}
    ts = float(now if now is not None else time.time())
    out = {}
    active = 0
    for key, rec in books.items():
        if not isinstance(rec, dict):
            out[key] = rec
            continue
        r = dict(rec)
        try:
            npa = float(r.get("next_probe_at") or 0)
        except Exception:  # noqa: BLE001
            npa = 0.0
        is_open = str(r.get("state") or "") == "open"
        is_active = bool(is_open and npa and ts < npa)
        r["active"] = is_active
        r["blocked"] = is_active
        r["expired"] = bool(is_open and npa and ts >= npa)
        r["cooldown_remaining_s"] = (
            round(max(0.0, npa - ts), 1) if is_active else 0.0)
        out[key] = r
        if is_active:
            active += 1
    d["backends"] = out
    d["checked_at"] = ts
    d["active_count"] = active
    return d


def reset_circuit(root=".", backend: str = "", task_cls: str = "") -> dict:
    """复位熔断台账；支持 class 键（chat|remote）与按 task_cls 选择性复位。

    ★ [SA V0.16.21] 写入侧键是 "{task_cls}|{backend}"，原实现只 pop 裸 backend，
    HTTP 按后端复位静默无效却返回 ok=true。现在：
    - backend 空：清空全部；
    - backend 非空、task_cls 空：清除该后端的所有键（裸键 + 所有 class 键）；
    - backend 非空、task_cls 非空：只清 "{task_cls}|{backend}"（及裸键）。
    last_reset.removed 返回实际删除的键。
    """
    p = Path(root) / CIRCUIT_PATH
    with _state.path_lock(p):
        d = _circuit_raw(root)
        books = dict(d.get("backends") or {})
        removed = []
        if backend:
            b = str(backend)
            c = str(task_cls or "")
            if c:
                cand = [b, c + "|" + b]
            else:
                cand = [k for k in books
                        if k == b or str(k).rsplit("|", 1)[-1] == b]
            for k in cand:
                if k in books:
                    books.pop(k, None)
                    removed.append(k)
        else:
            removed = list(books.keys())
            books = {}
        d["backends"] = books
        d["updated_at"] = time.time()
        d["last_reset"] = {"backend": str(backend or ""),
                           "task_cls": str(task_cls or ""),
                           "removed": removed, "at": time.time()}
        _atomic_write(p, d)
        return d
