# -*- coding: utf-8 -*-
"""统一 Super Agent 总控端到端验收：App 接管、单任务执行、团队并行。"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def _token():
    # App 重启会轮换访问口令；每次请求重读，避免运行中途 401。
    try:
        return (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        return ""


def _health_ok(deadline_s=90):
    end = time.time() + max(5, int(deadline_s))
    while time.time() < end:
        try:
            with urllib.request.urlopen(BASE + "/api/health?t=" + TOKEN,
                                        context=CTX, timeout=6) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(2.0)
    return False


def post(path, data, timeout=60, retries=3):
    """POST 带重试：并行自动化会重启 App，连接被重置时等恢复后重试。"""
    last = None
    for i in range(max(1, int(retries))):
        try:
            req = urllib.request.Request(
                BASE + path + "?t=" + _token(), data=json.dumps(data).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i + 1 < retries:
                _health_ok(60)
                time.sleep(2.0)
    raise last


def get(path, retries=3):
    sep = "&" if "?" in path else "?"
    last = None
    for i in range(max(1, int(retries))):
        try:
            with urllib.request.urlopen(BASE + path + sep + "t=" + _token(),
                                        context=CTX, timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i + 1 < retries:
                _health_ok(60)
                time.sleep(2.0)
    raise last


def wait_latest(deadline=180):
    end = time.time() + deadline
    latest = {}
    while time.time() < end:
        time.sleep(3)
        latest = (get("/api/super_agent/unified/status") or {}).get("latest") or {}
        if latest.get("status") not in ("running", "queued"):
            break
    return latest


def wait_run(run_id, deadline=300):
    """只认本次提交的 run，避免并发会话覆盖全局 latest 造成误判。"""
    end = time.time() + deadline
    latest = {}
    while time.time() < end:
        time.sleep(3)
        latest = (get("/api/super_agent/unified/status") or {}).get("latest") or {}
        if run_id and str(latest.get("id") or "") != str(run_id):
            continue
        if latest.get("status") not in ("running", "queued"):
            break
    if run_id and str(latest.get("id") or "") != str(run_id):
        return {"status": "timeout", "final": ""}
    return latest


def wait_queue(queue_id, deadline=900):
    """按队列行等待团队任务（并发环境下比全局 latest 更可靠）。

    只认本次提交的 queue_id：行状态 done/failed 即结束，超时返回 timeout。
    """
    end = time.time() + deadline
    row = {}
    qid = str(queue_id or "")
    while time.time() < end:
        time.sleep(3)
        try:
            q = get("/api/agent/closed_loop/queue") or {}
        except Exception:  # noqa: BLE001
            continue
        row = next((x for x in (q.get("rows") or [])
                    if str(x.get("id") or "") == qid), {})
        st = str(row.get("status") or "")
        if st in ("done", "failed"):
            return {"status": st,
                    "final": str(row.get("answer") or row.get("error") or ""),
                    "row": row}
    return {"status": "timeout", "final": "", "row": row}


def main():
    result = {"ok": False}
    action = (post("/api/super_agent/unified/run", {
        "task": "打开 Super Agent 配置", "mode": "auto"}) or {}).get("run") or {}
    result["app_action"] = {"kind": action.get("kind"),
                            "status": action.get("status"),
                            "target": (action.get("action") or {}).get("target")}
    local = (post("/api/super_agent/unified/run", {
        "task": "请只回复：统一总控验收通过", "mode": "auto"}) or {}).get("run") or {}
    local_done = wait_run(local.get("id"), 260)
    result["local"] = {"start_kind": local.get("kind"),
                       "status": local_done.get("status"),
                       "final": local_done.get("final"),
                       "local_session_id": local_done.get("local_session_id")}
    team = (post("/api/super_agent/unified/run", {
        "task": "请只读检查并只回复：统一团队验收通过", "mode": "team"}) or {}).get("run") or {}
    team_done = (wait_queue(team.get("queue_id"), 1800)
                 if str(team.get("queue_id") or "")
                 else wait_run(team.get("id"), 1800))
    result["team"] = {"start_kind": team.get("kind"),
                      "queue_id": team.get("queue_id"),
                      "status": team_done.get("status"),
                      "final": team_done.get("final"),
                      "components": team_done.get("components"),
                      "four_party": bool((team_done.get("four_loop") or {}).get("four_party"))}
    heal = post("/api/super_agent/unified/heal", {}) or {}
    result["heal"] = {"ok": bool(heal.get("ok")),
                      "actions": heal.get("actions"),
                      "components": heal.get("components")}
    # DSH 流错误恢复通道：用临时会话验证接受继续执行请求。
    _sess = post("/api/dsh/sessions/new", {}) or {}
    _stream_sid = str(_sess.get("session_id") or "")
    _srec = post("/api/dsh/stream/recover", {
        "session_id": _stream_sid,
        "task": "请只回复：流恢复验收"}) if _stream_sid else {}
    try:
        if _stream_sid:
            post("/api/dsh/sessions/" + _stream_sid + "/cancel", {})
    except Exception:
        pass
    result["stream_recovery"] = {"session_id": _stream_sid,
                                 "ok": bool(_srec.get("ok")),
                                 "accepted": bool(_srec.get("accepted"))}
    # 自愈恢复：构造一个中断会话，验证统一会话自动换会话并重提任务。
    import sys
    sys.path.insert(0, str(ROOT / "dgtf_app"))
    from agent_console import save_session as _save_session
    recover_sid = "local-recover-check-" + str(int(time.time()))
    _save_session(recover_sid, [{
        "task": "请只回复：统一自愈验收通过", "final": "执行中断",
        "ts": time.time(), "session_id": recover_sid,
        "executor": "dsh", "dsh_session_id": "session-dead",
        "steps": [], "status": "interrupted"}])
    ctrl = ROOT / "dgtf_memory" / "agent_console" / "super_agent_unified_control.json"
    ctrl.write_text(json.dumps({"latest": {
        "id": "sa-recover-check", "task": "请只回复：统一自愈验收通过",
        "mode": "auto", "kind": "local", "status": "interrupted",
        "local_session_id": recover_sid, "dsh_session_id": "session-dead",
        "final": "执行中断", "recoveries": 0}}, ensure_ascii=False),
        encoding="utf-8")
    before = (get("/api/super_agent/unified/status") or {}).get("latest") or {}
    rr = post("/api/super_agent/unified/recover", {}) or {}
    recovered = wait_latest(150)
    result["recovery"] = {
        "needs_recovery_before": bool(before.get("needs_recovery")),
        "recover_ok": bool(rr.get("ok")),
        "status": recovered.get("status"),
        "final": recovered.get("final"),
        "dsh_session_id": recovered.get("dsh_session_id"),
        "recoveries": recovered.get("recoveries")}
    result["ok"] = bool(
        result["app_action"]["kind"] == "app_action"
        and result["app_action"]["status"] == "done"
        and result["local"]["start_kind"] == "local"
        and result["local"]["status"] == "done"
        and "统一总控验收通过" in str(result["local"]["final"])
        and result["team"]["start_kind"] == "team"
        and result["team"]["status"] == "done"
        and "统一团队验收通过" in str(result["team"]["final"])
        and result["recovery"]["needs_recovery_before"]
        and result["recovery"]["recover_ok"]
        and result["recovery"]["status"] == "done"
        and "统一自愈验收通过" in str(result["recovery"]["final"])
        and bool(result["team"].get("four_party"))
        and result["heal"]["ok"]
        and bool((result["heal"].get("components") or {}).get("dsh"))
        and int((result["heal"].get("components") or {}).get("children") or 0) >= 1
        and result["stream_recovery"]["ok"]
        and result["stream_recovery"]["accepted"])
    print(json.dumps(result, ensure_ascii=False, indent=1))
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
