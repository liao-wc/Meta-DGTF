# -*- coding: utf-8 -*-
"""Run a small autonomy acceptance suite for Super Agent route kernel."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="docs/super_agent_autonomy_latest.json")
    ap.add_argument("--remote", action="store_true")
    ap.add_argument("--max-wall", type=float, default=60.0)
    args = ap.parse_args()

    try:
        from dgtf_app.agent_console import _load_v2main_env
        _load_v2main_env()
    except Exception:
        pass
    from dgtf_super_agent.src.route_kernel import run_route_kernel

    remote_ok = bool(os.getenv("DEEPSEEK_API_KEY"))
    cases = [
        ("identity", "你是谁", "direct"),
        ("arithmetic", "1+1等于几？", "arithmetic"),
        ("workspace", "检查工作区", "workspace"),
        ("local_qa", "法国首都是哪里", "answer"),
    ]
    rows = []
    outdir = Path(tempfile.mkdtemp(prefix="sa_autonomy_"))
    for name, task, expect in cases:
        t = time.time()
        ev = []
        try:
            snap = run_route_kernel(task, ROOT, outdir, mode="state",
                                    emit=ev.append, fallback=False,
                                    max_wall=args.max_wall,
                                    permission="read-only",
                                    remote_enabled=False)
            route = "/".join(snap.get("route_path") or [])
            ans = str(snap.get("answer") or "")
            if expect == "direct":
                ok = route == "direct" and len(ans) > 8
            elif expect == "arithmetic":
                ok = "1 + 1 = 2" in ans
            elif expect == "workspace":
                ok = "state" in route and ("工作区文件" in ans or "收束：" in ans)
            else:
                ok = route.startswith("answer") and len(ans.strip()) >= 1
            rows.append({"name": name, "task": task, "route": route,
                         "status": snap.get("status"), "ok": bool(ok),
                         "answer": ans[:300],
                         "wall_s": round(time.time() - t, 2)})
        except Exception as exc:
            rows.append({"name": name, "task": task, "ok": False,
                         "error": "%s: %s" % (type(exc).__name__, exc),
                         "wall_s": round(time.time() - t, 2)})

    if args.remote and remote_ok:
        t = time.time()
        ev = []
        try:
            snap = run_route_kernel(
                "帮我完成一个多步任务：先读取 README.md 的第一行，再告诉我内容",
                ROOT, outdir, mode="state", emit=ev.append, fallback=False,
                max_wall=args.max_wall, permission="read-only",
                remote_enabled=True,
                remote_base_url="https://api.deepseek.com/v1",
                remote_model="deepseek-chat",
                remote_key_env="DEEPSEEK_API_KEY")
            tools = [e.get("tool") for e in ev if e.get("type") == "tool_call"]
            ans = str(snap.get("answer") or "")
            ok = ("agent_loop" in (snap.get("route_path") or [])
                  and ("Meta-DGTF" in ans or "README" in ans)
                  and bool(tools))
            rows.append({"name": "remote_agent_loop_read", "ok": bool(ok),
                         "route": "/".join(snap.get("route_path") or []),
                         "tools": tools, "answer": ans[:400],
                         "wall_s": round(time.time() - t, 2)})
        except Exception as exc:
            rows.append({"name": "remote_agent_loop_read", "ok": False,
                         "error": "%s: %s" % (type(exc).__name__, exc),
                         "wall_s": round(time.time() - t, 2)})
        t = time.time()
        ev = []
        try:
            snap = run_route_kernel(
                "帮我完成一个多步任务：检查当前 Git 状态并总结分支和最近提交",
                ROOT, outdir, mode="state", emit=ev.append, fallback=False,
                max_wall=args.max_wall, permission="read-only",
                remote_enabled=True,
                remote_base_url="https://api.deepseek.com/v1",
                remote_model="deepseek-chat",
                remote_key_env="DEEPSEEK_API_KEY")
            tools = [e.get("tool") for e in ev if e.get("type") == "tool_call"]
            ans = str(snap.get("answer") or "")
            ok = ("agent_loop" in (snap.get("route_path") or [])
                  and bool(set(tools) & {"git_status", "git_log", "git_branches"})
                  and ("main" in ans or "提交" in ans or "分支" in ans))
            rows.append({"name": "remote_agent_loop_git", "ok": bool(ok),
                         "route": "/".join(snap.get("route_path") or []),
                         "tools": tools, "answer": ans[:400],
                         "wall_s": round(time.time() - t, 2)})
        except Exception as exc:
            rows.append({"name": "remote_agent_loop_git", "ok": False,
                         "error": "%s: %s" % (type(exc).__name__, exc),
                         "wall_s": round(time.time() - t, 2)})

        t = time.time()
        ev = []
        try:
            snap = run_route_kernel(
                "帮我完成一个多步任务：检查 DGTF 引擎状态并列出最近产物",
                ROOT, outdir, mode="state", emit=ev.append, fallback=False,
                max_wall=args.max_wall, permission="read-only",
                remote_enabled=True,
                remote_base_url="https://api.deepseek.com/v1",
                remote_model="deepseek-chat",
                remote_key_env="DEEPSEEK_API_KEY")
            tools = [e.get("tool") for e in ev if e.get("type") == "tool_call"]
            ans = str(snap.get("answer") or "")
            ok = ("agent_loop" in (snap.get("route_path") or [])
                  and "dgtf_status" in tools
                  and ("2.4.1" in ans or "DGTF" in ans))
            rows.append({"name": "remote_agent_loop_dgtf", "ok": bool(ok),
                         "route": "/".join(snap.get("route_path") or []),
                         "tools": tools, "answer": ans[:400],
                         "wall_s": round(time.time() - t, 2)})
        except Exception as exc:
            rows.append({"name": "remote_agent_loop_dgtf", "ok": False,
                         "error": "%s: %s" % (type(exc).__name__, exc),
                         "wall_s": round(time.time() - t, 2)})

        t = time.time()
        ev = []
        try:
            snap = run_route_kernel(
                "帮我完成一个多步任务：打开 https://example.com 并读取页面标题",
                ROOT, outdir, mode="state", emit=ev.append, fallback=False,
                max_wall=args.max_wall, permission="read-only",
                remote_enabled=True,
                remote_base_url="https://api.deepseek.com/v1",
                remote_model="deepseek-chat",
                remote_key_env="DEEPSEEK_API_KEY")
            tools = [e.get("tool") for e in ev if e.get("type") == "tool_call"]
            ans = str(snap.get("answer") or "")
            ok = ("agent_loop" in (snap.get("route_path") or [])
                  and "browser_navigate" in tools
                  and ("Example Domain" in ans or "example.com" in ans.lower()))
            rows.append({"name": "remote_agent_loop_browser", "ok": bool(ok),
                         "route": "/".join(snap.get("route_path") or []),
                         "tools": tools, "answer": ans[:400],
                         "wall_s": round(time.time() - t, 2)})
        except Exception as exc:
            rows.append({"name": "remote_agent_loop_browser", "ok": False,
                         "error": "%s: %s" % (type(exc).__name__, exc),
                         "wall_s": round(time.time() - t, 2)})

        t = time.time()
        try:
            from dgtf_super_agent.src.dsh_client import submit_isolated
            ret = submit_isolated("请只回答：1+1等于几？不要修改文件。", timeout=90)
            ans = str(ret.get("answer") or "")
            ok = ("2" in ans and ret.get("backend") == "super-agent-isolated"
                  and ret.get("dsh_model") is False
                  and Path(ret.get("workspace") or "").exists())
            rows.append({"name": "isolated_super_agent_task", "ok": ok,
                         "session_id": ret.get("session_id"),
                         "backend": ret.get("backend"),
                         "dsh_model": ret.get("dsh_model"),
                         "workspace": ret.get("workspace"),
                         "answer": ans[:200],
                         "wall_s": round(time.time() - t, 2)})
        except Exception as exc:
            rows.append({"name": "dsh_isolated_task", "ok": False,
                         "error": "%s: %s" % (type(exc).__name__, exc),
                         "wall_s": round(time.time() - t, 2)})

        t = time.time()
        ev = []
        try:
            snap = run_route_kernel(
                "帮我完成一个多步任务：先用隔离 DSH 会话回答 3+4，再检查 DGTF 引擎状态，最后总结结果",
                ROOT, outdir, mode="state", emit=ev.append, fallback=False,
                max_wall=args.max_wall, permission="read-only",
                remote_enabled=True,
                remote_base_url="https://api.deepseek.com/v1",
                remote_model="deepseek-chat",
                remote_key_env="DEEPSEEK_API_KEY")
            tools = [e.get("tool") for e in ev if e.get("type") == "tool_call"]
            ans = str(snap.get("answer") or "")
            ok = ("agent_loop" in (snap.get("route_path") or [])
                  and "dsh_isolated_task" in tools
                  and "dgtf_status" in tools
                  and "7" in ans and ("2.4.1" in ans or "DGTF" in ans))
            rows.append({"name": "remote_agent_loop_dsh_dgtf", "ok": bool(ok),
                         "route": "/".join(snap.get("route_path") or []),
                         "tools": tools, "answer": ans[:500],
                         "wall_s": round(time.time() - t, 2)})
        except Exception as exc:
            rows.append({"name": "remote_agent_loop_dsh_dgtf", "ok": False,
                         "error": "%s: %s" % (type(exc).__name__, exc),
                         "wall_s": round(time.time() - t, 2)})

    total = len(rows)
    passed = sum(1 for r in rows if r.get("ok"))
    result = {"ok": passed == total, "passed": passed, "total": total,
              "completion_rate": round(passed / max(1, total), 3),
              "remote": bool(args.remote and remote_ok), "items": rows,
              "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
    out = ROOT / args.json_out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("ok", "passed", "total", "completion_rate", "remote")},
                     ensure_ascii=False))
    print("JSON_OUT", out)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
