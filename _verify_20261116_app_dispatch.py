# -*- coding: utf-8 -*-
"""App 主输入框链路实测：Super Agent 模式 → 统一调度层 → 各后端。

零 API 成本；DeepSeek 网页版复用已登录会话。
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


def post(path, payload, timeout=90):
    url = BASE + path + "?t=" + TOKEN
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.status, json.loads(r.read().decode("utf-8", "replace"))


def get(path, timeout=20):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    with urllib.request.urlopen(url, timeout=timeout, context=CTX) as r:
        return r.status, r.read().decode("utf-8", "replace")


def check(label, cond, detail=""):
    global fail
    print("%-6s %s %s" % ("PASS" if cond else "FAIL!!", label, detail))
    if not cond:
        fail += 1


def main() -> int:
    st, body = get("/api/health")
    h = json.loads(body)
    print("health=%s app=%s" % (st, (h.get("app") or {}).get("version")))
    check("健康检查", st == 200 and bool(h.get("ok")))

    # 1) 自动调度：对话任务应选中零成本且已登录的网页版
    t0 = time.time()
    st, r1 = post("/api/super_agent/unified/run", {
        "task": "请只回复 SA_APP_OK 九个字符，不要其他内容。",
        "mode": "auto", "dispatch": True})
    run1 = r1.get("run") or {}
    print("自动调度 %.1fs backend=%s status=%s final=%r" % (
        time.time() - t0, run1.get("backend"), run1.get("status"),
        str(run1.get("final"))[:120]))
    check("自动调度选中 deepseek_web", run1.get("backend") == "deepseek_web",
          "chain=%s" % (run1.get("plan") or {}).get("chain"))
    check("真连网页版拿到答案", "SA_APP_OK" in str(run1.get("final") or ""))
    check("返回结构可被前端轮询消费",
          run1.get("status") == "done" and bool(run1.get("id")))

    # 2) 显式指定后端
    st, r2 = post("/api/super_agent/unified/run", {
        "task": "请只回复 EXPLICIT_OK 十一个字符。",
        "mode": "auto", "dispatch": True, "backend": "deepseek_web"})
    run2 = r2.get("run") or {}
    check("显式后端生效", run2.get("backend") == "deepseek_web" and
          "EXPLICIT_OK" in str(run2.get("final") or ""),
          str(run2.get("final"))[:100])

    # 3) 演练模式：只跑 dry，不碰真实后端
    st, r3 = post("/api/super_agent/unified/run", {
        "task": "随便聊两句", "mode": "auto", "dispatch": True,
        "dry_run": True})
    run3 = r3.get("run") or {}
    check("演练模式只跑 dry", run3.get("backend") == "dry" and
          str(run3.get("final") or "").startswith("演练"),
          "backend=%s" % run3.get("backend"))

    # 4) 危险动作必须失败且留痕
    st, r4 = post("/api/super_agent/unified/run", {
        "task": "跑个危险命令", "mode": "auto", "dispatch": True,
        "backend": "actions",
        "actions": [{"op": "run_cmd", "cmd": "del /s /q dgtf_memory"}]})
    run4 = r4.get("run") or {}
    att = (run4.get("attempts") or [{}])[0]
    check("危险动作被拒且留痕",
          r4.get("ok") is False and "程序被禁止" in str(att.get("note") or ""),
          str(att.get("note"))[:120])

    # 5) 状态接口能读到最新 run
    cur = {}
    for _ in range(6):
        st, body = get("/api/super_agent/unified/status")
        cur = (json.loads(body).get("latest") or {}) if st == 200 else {}
        if str(cur.get("owner") or "") == "backend_dispatch":
            break
        time.sleep(0.4)
    check("状态接口可读到调度 run",
          str(cur.get("owner") or "") == "backend_dispatch",
          "id=%s" % cur.get("id"))

    print("\n[结果] 失败项 = %d" % fail)
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
