# -*- coding: utf-8 -*-
"""界面侧实测：重启后的 App 健康检查 / UI 提示 / 任务接口跑 run_cmd。

只走 HTTP，和系统 python 无依赖。零 API 成本。
"""
from __future__ import annotations

import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

fail = 0


def call(path: str, payload: dict | None = None):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=20, context=CTX) as r:
        return r.status, r.read().decode("utf-8", "replace")


def check(label, cond, detail=""):
    global fail
    print("%-6s %s %s" % ("PASS" if cond else "FAIL!!", label, detail))
    if not cond:
        fail += 1


def main() -> int:
    # 1) 健康
    st, body = call("/api/health")
    h = json.loads(body)
    print("health HTTP=%s app=%s" % (st, (h.get("app") or {}).get("version")))
    check("健康检查 200", st == 200 and bool(h.get("ok")))

    # 2) 页面 HTML：动作提示必须含 run_cmd（新代码已加载）
    st, html = call("/")
    tip_hit = "run_cmd" in html and "只放行验证类命令" in html
    check("UI 动作提示含 run_cmd", tip_hit,
          "（HTML %d 字符，run_cmd 出现 %d 次）" % (len(html), html.count("run_cmd")))

    # 3) preview：危险命令必须被 App 进程里的新代码拒掉
    st, body = call("/api/agent/mission", {
        "action": "preview",
        "actions": [{"op": "run_cmd", "cmd": "rm -rf /"}]})
    prev = json.loads(body)
    check("App 拒绝危险命令（新代码已生效）",
          not prev.get("ok") and "程序被禁止" in str(prev), str(prev.get("items"))[:140])

    # 4) preview：合法命令只校验不执行
    st, body = call("/api/agent/mission", {
        "action": "preview",
        "actions": [{"op": "run_cmd", "cmd": "git status --short"}]})
    prev2 = json.loads(body)
    check("App 预览 run_cmd", bool(prev2.get("ok")) and
          "预览不执行" in str(prev2.get("items")), str(prev2.get("items"))[:140])

    # 5) start：任务入口真跑
    st, body = call("/api/agent/mission", {
        "action": "start", "goal": "界面侧实测 run_cmd",
        "actions": [{"op": "run_cmd", "cmd": "git status --short"}],
        "tick_s": 0.3, "max_steps": 1})
    started = json.loads(body)
    mid = str((started.get("state") or {}).get("mission_id") or "")
    check("start 接受 run_cmd", bool(started.get("ok")) and bool(mid),
          "mission_id=%s" % mid)
    if not mid:
        print("start 返回:", body[:500])
        return 1

    final = {}
    for _ in range(60):
        st, body = call("/api/agent/mission")
        data = json.loads(body)
        rows = [m for m in (data.get("missions") or []) if m.get("mission_id") == mid]
        if rows:
            final = rows[0]
            if str(final.get("status")) in ("done", "blocked"):
                break
        time.sleep(0.3)
    print("终态: status=%s stop_reason=%s step=%s" %
          (final.get("status"), final.get("stop_reason"), final.get("step")))
    check("任务跑到 done", final.get("status") == "done" and final.get("step") == 1)

    # 6) 历史里能看到命令输出
    st, body = call("/api/agent/mission")
    data = json.loads(body)
    hist = (data.get("history") or [])
    notes = [str(h.get("note") or "") for h in hist]
    hit = [n for n in notes if "rc=0" in n]
    check("界面侧能看到命令读数", bool(hit), str(hit[:2])[:200])

    print("\n[结果] 失败项 = %d" % fail)
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
