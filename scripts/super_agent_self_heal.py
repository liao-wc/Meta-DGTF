# -*- coding: utf-8 -*-
"""Super Agent 自愈脚本：检查并修复统一任务、DSH 流、目标、组件与队列。

用法：
  python scripts/super_agent_self_heal.py
  python scripts/super_agent_self_heal.py --loop 30
"""
import argparse
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def _req(path, data=None, timeout=60):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    if data is None:
        req = urllib.request.Request(url, method="GET")
    else:
        req = urllib.request.Request(
            url, data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _heal_once(resume_goal=False):
    result = {"ts": time.time(), "actions": [], "problems": [], "ok": True}

    def _problem(name, detail=""):
        result["problems"].append({"name": name, "detail": str(detail)[:300]})

    try:
        latest = (_req("/api/super_agent/unified/status").get("latest") or {})
    except Exception as exc:  # noqa: BLE001
        _problem("unified_status", exc)
        latest = {}
    if latest.get("needs_recovery"):
        try:
            rr = _req("/api/super_agent/unified/recover", {})
            result["actions"].append("unified_recover")
            if not rr.get("ok"):
                _problem("unified_recover", rr.get("error"))
        except Exception as exc:  # noqa: BLE001
            _problem("unified_recover", exc)

    try:
        goal = _req("/api/dsh/current/goal").get("goal") or {}
        if goal.get("objective") and str(goal.get("phase") or "") != "active":
            try:
                rr = _req("/api/dsh/stream/recover", {
                    "session_id": "",
                    "task": "恢复目标并继续执行未完成任务；先确保目标为 active。"})
                result["actions"].append("goal_resume_prompt")
                if not rr.get("ok"):
                    _problem("goal_resume", rr.get("error"))
            except Exception as exc:  # noqa: BLE001
                _problem("goal_resume", exc)
    except Exception as exc:  # noqa: BLE001
        _problem("dsh_goal", exc)

    try:
        stream = (_req("/api/dsh/current/stream").get("stream") or {})
        err = str(stream.get("error") or "")
        if err:
            _problem("dsh_stream", err)
            if "invalid JSON" in err or "tool input" in err:
                rr = _req("/api/dsh/stream/recover", {
                    "session_id": str(stream.get("target") or ""),
                    "task": "工具参数 JSON 无效导致中断。请从断点继续并恢复目标。"})
                result["actions"].append("stream_recover")
                if not rr.get("ok"):
                    _problem("stream_recover", rr.get("error"))
    except Exception as exc:  # noqa: BLE001
        _problem("dsh_stream", exc)

    try:
        heal = _req("/api/super_agent/unified/heal", {})
        comp = (heal.get("components") or {})
        result["actions"].append("component_heal")
        if not comp.get("dsh") or int(comp.get("children") or 0) < 1:
            _problem("components", comp)
        result["components"] = comp
    except Exception as exc:  # noqa: BLE001
        _problem("component_heal", exc)

    try:
        wd = _req("/api/super_agent/watchdog/tick",
                  {"force": bool(resume_goal)})
        result["watchdog"] = wd
        result["actions"].extend(list(wd.get("actions") or []))
        for _p in (wd.get("problems") or []):
            _problem("watchdog", _p)
    except Exception as exc:  # noqa: BLE001
        _problem("watchdog", exc)
    try:
        _req("/api/agent/queue/recover", {})
        result["actions"].append("queue_recover")
    except Exception as exc:  # noqa: BLE001
        _problem("queue_recover", exc)

    result["ok"] = not result["problems"]
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", type=float, default=0,
                    help="循环间隔秒数；0 表示只跑一次")
    ap.add_argument("--resume-goal", action="store_true",
                    help="额外发送目标恢复插话（检查 activation 并 resume）")
    args = ap.parse_args()
    while True:
        try:
            out = _heal_once(resume_goal=bool(args.resume_goal))
        except Exception as exc:  # noqa: BLE001
            out = {"ok": False, "problems": [{"name": "self_heal", "detail": str(exc)}],
                   "actions": [], "ts": time.time()}
        print(json.dumps(out, ensure_ascii=False, indent=1), flush=True)
        if args.loop <= 0:
            raise SystemExit(0 if out.get("ok") else 1)
        time.sleep(max(5.0, float(args.loop)))


if __name__ == "__main__":
    main()
