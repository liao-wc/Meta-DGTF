# -*- coding: utf-8 -*-
"""四者闭环编排：引擎生成 → 治理决策 → App 证据 → DSH 执行可用性 → 自学习。

本模块只做一件事：把一次任务的所有阶段串成可审计链路。
DSH 仅在任务明显需要执行、且 DSH 可用时选择；否则走本地引擎/本地自主。
"""
from __future__ import annotations

import json
import secrets
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_DIR = ROOT / "dgtf_memory" / "closed_loop"
LATEST = EVIDENCE_DIR / "latest.json"

_EXEC_HINTS = ("运行", "执行", "命令", "脚本", "文件", "修复", "安装",
               "重启", "shell", "code", "文件系统", "终端", "补丁",
               "检查", "验证", "读取", "搜索", "项目", "代码", "配置",
               "日志", "调度", "部署", "测试", "git", "接口")


def classify_executor(task, dsh_available):
    text = str(task or "").lower()
    needs_exec = any(k.lower() in text for k in _EXEC_HINTS)
    if needs_exec and dsh_available:
        return "dsh", "需要执行且 DSH 可用"
    return "local", "本地引擎/本地自主"





def _dsh_restore_session(sid):
    from dgtf_super_agent.src import dsh_client as dc
    try:
        if sid:
            dc._post("/api/dsh/app_state/action", {
                "action": "select", "session_id": sid}, timeout=20)
    except Exception:
        pass



def _pick_idle_child():
    """优先返回 App 已登记且空闲的子会话（子1/子2/子3）。"""
    try:
        from dgtf_super_agent.src import dsh_client as dc
        ast = dc._get("/api/dsh/app_state", timeout=15) or {}
        st = ast.get("state") or {}
        running = set(str(x) for x in (ast.get("running") or []))
        for c in (st.get("children") or []):
            sid = str(c.get("session_id") or "")
            if sid and sid not in running:
                return {"session_id": sid,
                        "name": str(c.get("name") or "")}
    except Exception:
        pass
    return None


def _dsh_execute(task, timeout=180):
    """在独立 DSH 子会话执行任务，不切当前 pin。"""
    import time as _t
    from dgtf_super_agent.src import dsh_client as dc
    out = {"executed": False, "session_id": "", "answer": "", "error": "",
           "messages": 0, "deferred": False, "switched": False}
    original = ""
    try:
        st = dc._get("/api/dsh/current/status", timeout=10)
        original = str(st.get("session_id") or "")
        if st.get("running"):
            out["deferred"] = True
            out["error"] = "dsh_busy_current_turn"
            return out
    except Exception:
        pass
    try:
        # 优先复用 App 已有的子会话（子1/子2/子3），不再每次新建。
        sid = ""
        _child = _pick_idle_child()
        if _child:
            sid = str(_child.get("session_id") or "")
            out["existing_child"] = str(_child.get("name") or "")
        if not sid:
            _new = dc._post("/api/dsh/sessions/new", {})
            sid = str((_new or {}).get("session_id") or "")
            out["created_new"] = bool(sid)
        if not sid:
            raise RuntimeError("no_idle_child_and_create_failed")
        out["session_id"] = sid
        # DSH 桌面端只执行当前会话：临时切换，执行后恢复。
        dc._post("/api/dsh/app_state/action", {
            "action": "select", "session_id": sid}, timeout=20)
        out["switched"] = True
        dc._post("/api/dsh/sessions/prompt", {
            "session_id": sid, "task": task, "mode": "queue"})
        deadline = _t.time() + max(20, int(timeout or 180))
        answer = ""
        while _t.time() < deadline:
            _t.sleep(1.5)
            m = dc._get("/api/dsh/sessions/" + sid + "/messages?limit=80",
                       timeout=30)
            msgs = (m or {}).get("messages") or []
            out["messages"] = len(msgs)
            for x in msgs:
                if x.get("role") == "assistant" and str(x.get("text") or "").strip():
                    answer = str(x.get("text") or "")
            if answer and not (m or {}).get("running"):
                break
        out["answer"] = answer[:4000]
        out["executed"] = bool(answer)
        if not answer:
            out["error"] = "dsh_no_assistant_reply"
            out["timed_out"] = True
            try:
                dc._post("/api/dsh/sessions/" + sid + "/cancel", {},
                         timeout=20)
            except Exception:
                pass
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, exc)
    finally:
        if out.get("switched"):
            _dsh_restore_session(original)
    return out


def run(task, root=None, execute_dsh=True):
    """跑一条四者闭环，返回可审计结果。"""
    import sys
    root = Path(root or ROOT)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from dgtf_super_agent.src.route_kernel import run_route_kernel
    from dgtf_super_agent.src import self_learning
    from dgtf_super_agent.src.dsh_client import available as dsh_available

    task = str(task or "").strip()
    if not task:
        raise ValueError("task_required")
    run_id = "closed-" + time.strftime("%Y%m%d_%H%M%S") + "-" + secrets.token_hex(4)
    out_dir = root / "runs" / "v2main" / "closed_loop" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    dsh_ok = False
    try:
        dsh_ok = bool(dsh_available())
    except Exception:
        dsh_ok = False
    executor, reason = classify_executor(task, dsh_ok)
    if not execute_dsh and executor == "dsh":
        executor, reason = "local", "本次验收不实际委派 DSH"

    events = []
    t0 = time.time()
    error = ""
    snap = {}
    try:
        snap = run_route_kernel(
            task, root=str(root), out_dir=str(out_dir), mode="state",
            emit=lambda ev: events.append(ev), permission="read-only",
            max_steps=4, max_tokens=8000, max_wall=120.0,
            fallback=True, engine_bridge=True, all_on_profile=True,
            production_engine=True, self_feedback=True, answer_llm=True,
            llm_base_url="http://127.0.0.1:8773/v1", llm_model="local",
            remote_enabled=False, autonomy_enabled=True,
            prefer_dsh=False, dsh_available=dsh_ok,
            preferred_executor=executor)
    except Exception as exc:  # noqa: BLE001
        error = "%s: %s" % (type(exc).__name__, exc)
    quality = snap.get("quality") or {}
    answer = str(snap.get("answer") or "")
    route_path = snap.get("route_path") or []
    evidence = {
        "schema": "meta_dgtf.closed_loop.v1",
        "run_id": run_id,
        "task": task,
        "created_at": time.time(),
        "wall_s": round(time.time() - t0, 2),
        "error": error,
        "governance": {
            "executor": executor,
            "reason": reason,
            "dsh_available": dsh_ok,
            "remote_enabled": False,
            "policy": "engine-local-first + dsh-for-execution",
        },
        "engine": {
            "answer": answer[:4000],
            "route_path": route_path,
            "quality": quality,
            "status": snap.get("status") or "",
            "events": len(events),
        },
        "app": {
            "evidence_dir": str(out_dir),
            "latest_file": str(LATEST),
        },
        "dsh": {
            "available": dsh_ok,
            "selected": executor == "dsh",
            "note": "仅记录/选择 DSH，本次是否实际执行由 route_kernel 决定",
        },
        "learning": {},
        "final_answer": answer[:4000],
    }
    # 需要执行且 DSH 可用时，在独立 DSH 子会话实际执行。
    if executor == "dsh" and execute_dsh:
        dsh_result = _dsh_execute(task, timeout=180)
        evidence["dsh"].update(dsh_result)
        if dsh_result.get("answer"):
            evidence["final_answer"] = dsh_result["answer"]
    # 自学习记录：使用 mission 形状，供 self_learning 统计。
    try:
        mission = {"id": run_id, "goal": task,
                   "status": "done" if (not error and snap) else "failed",
                   "attempts": 1,
                   "steps": [{"title": "closed_loop", "status": "done",
                              "detail": "route=" + "/".join(map(str, route_path))}]}
        self_learning.record(root, mission)
        evidence["learning"] = {"recorded": True, "mission_id": run_id,
                                "category": self_learning.category(task)}
    except Exception as exc:  # noqa: BLE001
        evidence["learning"] = {"recorded": False, "error": str(exc)[:300]}
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (out_dir / "closed_loop.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=1), encoding="utf-8")
    LATEST.write_text(json.dumps(evidence, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    return evidence






DSH_QUEUE = EVIDENCE_DIR / "dsh_queue.json"


def queue_dsh_execution(task, sessions=None, priority=0):
    """把委派任务放入队列；默认让所有子会话执行并统一输出。

    priority 越大越先被派发（交互任务 > 后台任务），用于多会话并发时的队列仲裁。
    """
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        rows = json.loads(DSH_QUEUE.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            rows = []
    except Exception:
        rows = []
    req = {"id": "dshq-" + secrets.token_hex(6), "task": str(task or "").strip(),
           "status": "pending", "created": time.time(),
           "priority": int(priority or 0),
           "sessions": list(sessions or ["all"])}
    rows.append(req)
    DSH_QUEUE.write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    return req


def pending_dsh_executions():
    try:
        rows = json.loads(DSH_QUEUE.read_text(encoding="utf-8"))
        return [r for r in rows if r.get("status") == "pending"]
    except Exception:
        return []




def unify_super_agent(task, results):
    """把多个子会话结果统一为 Super Agent 的一份最终输出。"""
    rows = []
    for r in (results or []):
        answer = str((r or {}).get("answer") or "").strip()
        if answer:
            rows.append({"session": str((r or {}).get("session_name") or ""),
                         "session_id": str((r or {}).get("session_id") or ""),
                         "answer": answer})
    best = ""
    for r in sorted(rows, key=lambda x: len(x["answer"]), reverse=True):
        best = r["answer"]
        break
    sources = [r["session"] for r in rows if r["session"]]
    if not rows:
        unified = "Super Agent 统一输出：没有可用的子会话结果。"
    elif len(rows) == 1:
        unified = "Super Agent 统一输出：\n" + best
    else:
        unified = ("Super Agent 统一输出：\n" + best
                   + "\n\n（汇总来源：" + " / ".join(sources) + "）")
    governance = {"mode": "local-super-agent-unified-output",
                  "backend": "dgtf_super_agent", "dsh_required": False,
                  "model": "local", "source_count": len(rows)}
    # 精确回复类任务：所有子会话答案完全一致时，保留原文，禁止本地模型改写。
    _answers = [r["answer"] for r in rows]
    if _answers and len(set(_answers)) == 1 and len(_answers[0]) <= 300:
        unified = "Super Agent 统一输出：\n" + _answers[0]
        if len(rows) > 1:
            unified += "\n\n（汇总来源：" + " / ".join(sources) + "）"
        governance["llm_used"] = False
        governance["preserved_exact"] = True
        return {"unified_answer": unified, "sources": rows,
                "source_count": len(rows), "governance": governance}
    if rows:
        try:
            import os as _os
            from .llm import OpenAICompatibleClient
            _parts = []
            for r in rows:
                _parts.append("[%s] %s" % (r["session"], r["answer"][:2000]))
            _prompt = ("你是本地 Super Agent。请把以下子会话结果统一成一份最终输出。\n"
                       "只给出统一后的答案，不要解释过程。\n\n任务："
                       + str(task or "")[:2000] + "\n\n子会话结果：\n"
                       + "\n\n".join(_parts))
            _client = OpenAICompatibleClient(
                base_url=_os.getenv("DGTF_LLM_BASE_URL",
                                    "http://127.0.0.1:8773/v1"),
                model=_os.getenv("DGTF_LLM_MODEL", "local"),
                api_key_env="LOCAL_LLM_API_KEY", timeout=45)
            _msg = _client.chat([
                {"role": "system",
                 "content": "你是本地自主 Super Agent，只输出统一结论。"},
                {"role": "user", "content": _prompt}],
                temperature=0.1, max_tokens=500)
            _text = str(getattr(_msg, "content", "") or "").strip()
            _bad = (not _text or _text.startswith("{") or _text.startswith("[")
                    or "suspicious_candidates" in _text or len(_text) < 2)
            if not _bad:
                unified = "Super Agent 统一输出：\n" + _text[:4000]
                governance["llm_used"] = True
            else:
                governance["llm_used"] = False
                governance["llm_rejected"] = _text[:120]
        except Exception as _exc:  # noqa: BLE001
            governance["llm_used"] = False
            governance["llm_error"] = str(_exc)[:200]
        if not governance.get("llm_used") and len(rows) > 1:
            try:
                from dgtf_app import llm_credentials as _lc_team
                _lc_team.apply_env()
                if _lc_team.api_key():
                    from .llm import OpenAICompatibleClient as _LLM_TEAM
                    _client2 = _LLM_TEAM(
                        base_url=_lc_team.base_url(),
                        model=_lc_team.model(),
                        api_key_env="Super_Agent_API_KEY", timeout=45)
                    _msg2 = _client2.chat([
                        {"role": "system",
                         "content": "你是 Super Agent，统一多个子会话结论。"},
                        {"role": "user", "content": _prompt}],
                        temperature=0.1, max_tokens=600)
                    _text2 = str(getattr(_msg2, "content", "") or "").strip()
                    if (_text2 and not _text2.startswith(("{", "["))
                            and len(_text2) >= 2):
                        unified = "Super Agent 统一输出：\n" + _text2[:4000]
                        governance["llm_used"] = True
                        governance["llm_source"] = "super_agent_key"
            except Exception as _exc2:  # noqa: BLE001
                governance["remote_error"] = str(_exc2)[:200]
        if (not governance.get("llm_used") and len(rows) > 1
                and len(set(_answers)) > 1):
            _blocks = []
            for r in rows:
                _nm = r.get("session") or r.get("session_id") or "子会话"
                _blocks.append("【%s】\n%s" % (_nm, r["answer"][:1200]))
            unified = ("Super Agent 统一输出：\n"
                       + "\n\n".join(_blocks)
                       + "\n\n综合结论：\n" + best[:2000])
            governance["aggregation"] = "multi_result"
            governance["llm_used"] = False
    return {"unified_answer": unified, "sources": rows,
            "source_count": len(rows), "governance": governance}




TURN_ERRORS = EVIDENCE_DIR / "turn_errors.jsonl"


def record_turn_error(task, error, stage="dsh", session="", retry=False):
    """记录 DSH 回合级错误，供 Super Agent 重试/降级审计。"""
    import json as _json
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    rec = {"ts": time.time(), "task": str(task or "")[:500],
           "error": str(error or "")[:1000], "stage": str(stage or ""),
           "session": str(session or ""), "retry": bool(retry)}
    with TURN_ERRORS.open("a", encoding="utf-8") as f:
        f.write(_json.dumps(rec, ensure_ascii=False) + "\n")
    try:
        ev = json.loads(LATEST.read_text(encoding="utf-8"))
        arr = ev.setdefault("turn_errors", [])
        arr.append(rec)
        ev["turn_errors"] = arr[-20:]
        LATEST.write_text(json.dumps(ev, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    except Exception:
        pass
    return rec


def record_dsh_execution(task, command, output, exit_code=0, session_id="",
                        run_evidence=None, mode="current-dsh-session",
                        session_label="", final_answer=None, unified=None):
    """记录一次真实 DSH 执行，接入四者闭环证据。"""
    evidence = run_evidence or run(task, execute_dsh=False)
    evidence["dsh"] = {
        "available": True,
        "selected": True,
        "executed": True,
        "mode": str(mode or "current-dsh-session"),
        "session_id": str(session_id or ""),
        "session_label": str(session_label or ""),
        "command": str(command or "")[:1000],
        "output": str(output or "")[:4000],
        "exit_code": int(exit_code or 0),
        "note": "由当前 DSH 活跃会话执行只读工具动作；不是子会话调度。",
    }
    evidence["final_answer"] = str(
        final_answer or (evidence.get("engine") or {}).get("answer") or "")
    if unified:
        evidence["super_agent_unified"] = unified
    evidence["acceptance"] = {
        "four_party": True,
        "engine": bool((evidence.get("engine") or {}).get("answer")),
        "app_evidence": True,
        "super_agent_learning": bool((evidence.get("learning") or {}).get("recorded")),
        "dsh_executed": True,
        "dsh_mode": str(mode or "current-dsh-session"),
    }
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    run_dir = Path((evidence.get("app") or {}).get("evidence_dir") or EVIDENCE_DIR)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "closed_loop.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=1), encoding="utf-8")
    LATEST.write_text(json.dumps(evidence, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    acc = ROOT / "docs" / "closed_loop_dsh_acceptance.json"
    acc.parent.mkdir(parents=True, exist_ok=True)
    acc.write_text(json.dumps({"ok": True, "run_id": evidence.get("run_id"),
                               "dsh": evidence["dsh"],
                               "final_answer": evidence["final_answer"],
                               "acceptance": evidence["acceptance"],
                               "checked_at": time.time()},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    return evidence


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--no-dsh", action="store_true")
    a = ap.parse_args()
    out = run(a.task, execute_dsh=not a.no_dsh)
    print(json.dumps(out, ensure_ascii=False, indent=1))
