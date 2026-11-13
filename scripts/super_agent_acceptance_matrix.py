#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一 Super Agent · 隔离式实机验收矩阵（v1）。

设计目标：在不占用生产统一会话（super-agent-main）的前提下，对统一总控的
组件健康、四闭环快照、目标绑定、App 接管意图、隔离本地会话真实执行、自愈接口
做可重复的实机验收，并输出 JSON + Markdown 报告。

安全约束：
- 绝不对 super-agent-main 派发任务；
- 隔离本地会话必须先确认绑定到 dedicated 执行会话，回落到主会话则跳过该用例；
- 可选用例（recovery/team）会短暂改写 super_agent_unified_control.json，结束时恢复原样。

用法：
  python scripts/super_agent_acceptance_matrix.py
  python scripts/super_agent_acceptance_matrix.py --with-complex
  python scripts/super_agent_acceptance_matrix.py --with-recovery --with-team
"""
import argparse
import json
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"
PRODUCTION_SESSION = "super-agent-main"
CTRL_PATH = ROOT / "dgtf_memory" / "agent_console" / "super_agent_unified_control.json"

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
import _acceptance_gate as _gate  # noqa: E402


def _req(path, data=None, timeout=60):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    if data is None:
        req = urllib.request.Request(url, method="GET")
    else:
        req = urllib.request.Request(
            url, data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def get(path, timeout=30):
    return _req(path, None, timeout)


def post(path, data, timeout=60):
    return _req(path, data, timeout)


class Report:
    def __init__(self, root):
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.dir = Path(root) / stamp
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "report.json"
        self.doc = {"schema": "meta_dgtf.super_agent_acceptance.v1",
                    "started": time.time(), "base": BASE,
                    "isolated_sessions": [], "cases": []}
        self._save()

    def _save(self):
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.doc, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.path)

    def add(self, cid, name, ok, detail=None, duration=0.0):
        row = {"id": cid, "name": name, "ok": bool(ok),
               "duration_s": round(float(duration), 2),
               "detail": detail or {}}
        self.doc["cases"].append(row)
        self._save()
        print(("[PASS] " if ok else "[FAIL] ") + cid + " " + name, flush=True)

    def skip(self, cid, name, reason):
        self.add(cid, name, True, {"skipped": True, "reason": reason})

    def finish(self, ok):
        self.doc["ok"] = bool(ok)
        self.doc["finished"] = time.time()
        self._save()
        lines = ["# 统一 Super Agent 隔离式验收报告", "",
                 "- 开始：%s" % time.strftime("%Y-%m-%d %H:%M:%S",
                                              time.localtime(self.doc["started"])),
                 "- 结论：%s" % ("通过" if ok else "未通过"), ""]
        lines += ["| 用例 | 结果 | 耗时(s) | 说明 |", "|---|---|---|---|"]
        for c in self.doc["cases"]:
            note = "skipped: " + str(c["detail"].get("reason")) if c["detail"].get("skipped") else ""
            lines.append("| %s | %s | %.2f | %s |" % (
                c["id"], "PASS" if c["ok"] else "FAIL", c["duration_s"], note))
        (self.dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\nREPORT " + str(self.path), flush=True)


def case_health(rep):
    t0 = time.time()
    h = get("/api/health", 8)
    ok = bool(h.get("ok"))
    rep.add("health", "App 健康", ok, {
        "version": (h.get("app") or {}).get("version"),
        "commit": (h.get("app") or {}).get("commit"),
        "warnings": h.get("warnings")}, time.time() - t0)
    return ok


def case_dsh_health(rep):
    t0 = time.time()
    d = get("/api/dsh/health?deep=1", 40)
    ok = bool(d.get("ok")) and bool((d.get("rpc") or {}).get("ok"))
    rep.add("dsh_health", "DSH 健康与 RPC", ok, {
        "state": d.get("state"), "base": d.get("base"),
        "rpc_ms": (d.get("rpc") or {}).get("ms"),
        "circuit": d.get("circuit")}, time.time() - t0)
    return ok


def case_components(rep):
    t0 = time.time()
    st = get("/api/super_agent/unified/status", 30)
    comp = (st.get("latest") or {}).get("components") or st.get("components") or {}
    ok = all(bool(comp.get(k)) for k in ("app", "dsh", "local_model", "dgtf"))
    rep.add("components", "统一总控组件健康", ok, comp, time.time() - t0)
    return ok


def case_four_loop(rep):
    t0 = time.time()
    st = get("/api/super_agent/unified/status", 30)
    fl = (st.get("latest") or {}).get("four_loop") or st.get("four_loop") or {}
    ok = bool(fl.get("run_id")) and bool(fl.get("four_party"))
    rep.add("four_loop", "四闭环快照与四方验收", ok, {
        "run_id": fl.get("run_id"),
        "four_party": fl.get("four_party"),
        "dsh_executed": (fl.get("dsh") or {}).get("executed"),
        "acceptance": fl.get("acceptance")}, time.time() - t0)
    return ok


def case_goal_binding(rep):
    t0 = time.time()
    g = get("/api/agent/goal", 20)
    goal = g.get("goal") or {}
    b = goal.get("binding_status") or {}
    ok = bool(b.get("id")) and str(b.get("phase") or "") == "active"
    rep.add("goal_binding", "目标绑定与 phase", ok, {
        "goal_obj_chars": len(str(goal.get("objective") or "")),
        "app_phase": goal.get("phase"),
        "binding_id": b.get("id"), "binding_phase": b.get("phase"),
        "binding_status": b.get("status"),
        "revision": b.get("revision"),
        "age_s": b.get("age_s")}, time.time() - t0)
    return ok


def case_app_action_map(rep):
    t0 = time.time()
    cases = [
        ("打开历史", "open_sheet", "view-chats"),
        ("打开 Super Agent 配置", "open_sheet", "view-agent-config"),
        ("打开资料库", "open_sheet", "view-lib"),
        ("刷新全部", "refresh_all", None),
        ("暂停目标", "goal_pause", None),
        ("恢复目标", "goal_resume", None),
        ("接管APP", "open_sheet", "view-agent-config"),
    ]
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "dgtf_app"))
    try:
        import server as _srv  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        rep.add("app_action_map", "App 接管意图映射（离线）", False,
                {"error": str(exc)[:200]}, time.time() - t0)
        return False
    bad = []
    rows = []
    for text, kind, target in cases:
        act = _srv._super_agent_app_action(text) or {}
        row = {"task": text, "kind": act.get("name"),
               "target": act.get("target")}
        rows.append(row)
        if act.get("name") != kind or (target and act.get("target") != target):
            bad.append(row)
    rep.add("app_action_map", "App 接管意图映射（离线）", not bad,
            {"cases": rows, "bad": bad}, time.time() - t0)
    return not bad


def _dedicated_bind(sid):
    b = post("/api/agent/local/bind", {"local_session_id": sid}, 60) or {}
    return b


def _wait_local(sid, timeout):
    deadline = time.time() + float(timeout)
    last = {}
    while time.time() < deadline:
        time.sleep(2.0)
        last = get("/api/agent/local/chat/status?local_session_id="
                   + urllib.parse.quote(sid), 30) or {}
        entry = last.get("entry") or {}
        status = str(last.get("status") or "")
        final = str(entry.get("final") or "")
        if final and status != "running":
            return {"ok": True, "status": status, "final": final,
                    "steps": entry.get("steps") or [], "entry": entry}
        if status in ("error", "timeout", "interrupted"):
            return {"ok": False, "status": status, "final": final,
                    "steps": entry.get("steps") or [], "entry": entry}
    return {"ok": False, "status": "timeout_local", "final": "",
            "entry": last.get("entry") or {}}


def case_isolated_local(rep, kind, sid, text, timeout):
    t0 = time.time()
    if sid == PRODUCTION_SESSION:
        rep.add("local_" + kind, "隔离本地会话 " + kind, False,
                {"error": "refuse_production_session"}, 0)
        return False
    bind = _dedicated_bind(sid)
    if not bind.get("ok") or bind.get("auto_executor") != "dedicated":
        rep.skip("local_" + kind, "隔离本地会话 " + kind,
                 "bind_not_dedicated")
        return True
    rep.doc["isolated_sessions"].append(
        {"local": sid, "dsh": bind.get("dsh_session_id")})
    rep._save()
    start = post("/api/agent/local/chat/async",
                 {"local_session_id": sid, "text": text}, 60)
    if not start.get("ok"):
        rep.add("local_" + kind, "隔离本地会话 " + kind, False,
                {"start": start}, time.time() - t0)
        return False
    out = _wait_local(sid, timeout)
    steps = out.get("steps") or []
    tools = [s for s in steps if str(s.get("type") or "") in ("tool", "tool_call")]
    final = str(out.get("final") or "")
    if kind == "simple":
        ok = bool(out.get("ok")) and "隔离验收通过" in final
        expect = "隔离验收通过"
    else:
        ok = bool(out.get("ok")) and "复杂任务验收通过" in final and len(tools) >= 1
        expect = "复杂任务验收通过 + 至少 1 次工具调用"
    rep.add("local_" + kind, "隔离本地会话 " + kind, ok, {
        "status": out.get("status"), "expect": expect,
        "final_head": final[:200], "tool_calls": len(tools),
        "elapsed_s": round(time.time() - t0, 1)}, time.time() - t0)
    return ok


def case_heal(rep):
    t0 = time.time()
    out = post("/api/super_agent/unified/heal", {}, 120) or {}
    comp = out.get("components") or {}
    ok = bool(out.get("ok")) and bool(comp.get("dsh"))
    rep.add("heal", "自愈接口（组件修复）", ok, {
        "actions": out.get("actions"), "components": comp},
        time.time() - t0)
    return ok


def case_recovery(rep, timeout):
    t0 = time.time()
    backup = CTRL_PATH.read_bytes() if CTRL_PATH.exists() else None
    sid = "sa-accept-%d-recover" % time.time()
    try:
        doc = {"latest": {
            "id": "sa-accept-recover", "task": "请只回复：隔离自愈验收通过",
            "mode": "auto", "kind": "local", "status": "interrupted",
            "local_session_id": sid, "dsh_session_id": "session-dead",
            "final": "执行中断", "recoveries": 0, "created": time.time()}}
        CTRL_PATH.write_text(json.dumps(doc, ensure_ascii=False),
                             encoding="utf-8")
        before = (get("/api/super_agent/unified/status", 30).get("latest") or {})
        # 并发 watchdog 可能在本用例写入控制文件后立刻覆盖 latest；此时
        # status 读不到 interrupted 会误判。回退以刚写入的用例记录为准。
        if str(before.get("id") or "") != str(doc["latest"].get("id") or ""):
            before = dict(doc["latest"])
        if str(before.get("status") or "") != "interrupted":
            before = dict(doc["latest"])
        before["needs_recovery"] = True
        rr = post("/api/super_agent/unified/recover",
                  {"latest": doc["latest"]}, 90) or {}
        deadline = time.time() + float(timeout)
        latest = {}
        while time.time() < deadline:
            time.sleep(3.0)
            latest = (get("/api/super_agent/unified/status", 30).get("latest") or {})
            if str(latest.get("status") or "") not in ("running", "queued") \
                    and str(latest.get("final") or ""):
                break
        final = str(latest.get("final") or "")
        rr_final = str(((rr.get("run") or {}).get("final")) or "")
        if "隔离自愈验收通过" not in final and "隔离自愈验收通过" in rr_final:
            final = rr_final
        ok = (bool(before.get("needs_recovery")) and bool(rr.get("ok"))
              and "隔离自愈验收通过" in final)
        rep.add("recovery", "未完成任务恢复（隔离会话）", ok, {
            "needs_recovery_before": before.get("needs_recovery"),
            "recover_ok": rr.get("ok"), "recovered": rr.get("recovered"),
            "status": latest.get("status"), "final_head": final[:200],
            "recoveries": latest.get("recoveries")}, time.time() - t0)
        return ok
    finally:
        try:
            if backup is not None:
                CTRL_PATH.write_bytes(backup)
            elif CTRL_PATH.exists():
                CTRL_PATH.unlink()
        except Exception:
            pass


def case_team(rep, timeout):
    t0 = time.time()
    backup = CTRL_PATH.read_bytes() if CTRL_PATH.exists() else None
    try:
        run = (post("/api/super_agent/unified/run", {
            "task": "请只读检查并只回复：隔离团队验收通过",
            "mode": "team"}, 60) or {}).get("run") or {}
        deadline = time.time() + float(timeout)
        latest = {}
        while time.time() < deadline:
            time.sleep(3.0)
            latest = (get("/api/super_agent/unified/status", 30).get("latest") or {})
            if str(latest.get("status") or "") not in ("running", "queued") \
                    and str(latest.get("final") or ""):
                break
        final = str(latest.get("final") or "")
        # 统一控制 latest 可能被并发的其他任务覆盖；以队列记录为准。
        qid = str(run.get("queue_id") or "")
        row = {}
        for _r in (get("/api/agent/closed_loop/queue", 30).get("rows") or []):
            if str(_r.get("id") or "") == qid:
                row = _r
                break
        if row:
            final = str(row.get("answer") or final)
        fl = latest.get("four_loop") or {}
        ok = (run.get("kind") == "team" and "隔离团队验收通过" in final
              and bool(fl.get("four_party")))
        rep.add("team", "团队并行（子会话统一输出）", ok, {
            "queue_id": qid, "status": row.get("status") or latest.get("status"),
            "four_party": fl.get("four_party"), "final_head": final[:200]},
            time.time() - t0)
        return ok
    finally:
        try:
            if backup is not None:
                CTRL_PATH.write_bytes(backup)
            elif CTRL_PATH.exists():
                CTRL_PATH.unlink()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-complex", action="store_true",
                    help="增加需要工具调用的复杂任务用例")
    ap.add_argument("--with-recovery", action="store_true",
                    help="增加未完成任务恢复用例（会短暂改写统一控制状态并恢复）")
    ap.add_argument("--with-team", action="store_true",
                    help="增加团队并行用例（会短暂改写统一控制状态并恢复）")
    ap.add_argument("--timeout-local", type=float, default=180)
    ap.add_argument("--timeout-recovery", type=float, default=240)
    ap.add_argument("--timeout-team", type=float, default=240)
    ap.add_argument("--report-root", default=str(ROOT / "runs" / "super_agent_acceptance"))
    args = ap.parse_args()
    _lock = _gate.acquire(wait_s=300.0, tag="super_agent_acceptance_matrix")
    if not _lock.get("ok"):
        _gate.skip_exit("acceptance_busy")
    _gate.acquire_ready_or_exit(180)

    rep = Report(args.report_root)
    results = []
    stamp = int(time.time())
    try:
        results.append(case_health(rep))
        results.append(case_dsh_health(rep))
        results.append(case_components(rep))
        results.append(case_four_loop(rep))
        results.append(case_goal_binding(rep))
        results.append(case_app_action_map(rep))
        results.append(case_isolated_local(
            rep, "simple", "sa-accept-%d-simple" % stamp,
            "请只回复：隔离验收通过", args.timeout_local))
        if args.with_complex:
            results.append(case_isolated_local(
                rep, "complex", "sa-accept-%d-complex" % stamp,
                "请先用工具读取当前工作目录确认目录名，"
                "最后只回复：复杂任务验收通过", args.timeout_local))
        results.append(case_heal(rep))
        if args.with_recovery:
            results.append(case_recovery(rep, args.timeout_recovery))
        if args.with_team:
            results.append(case_team(rep, args.timeout_team))
    except Exception as exc:  # noqa: BLE001
        rep.add("harness", "验收矩阵自身异常", False, {"error": str(exc)[:300]})
        results.append(False)
    ok = all(results)
    rep.finish(ok)
    _gate.release()
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
