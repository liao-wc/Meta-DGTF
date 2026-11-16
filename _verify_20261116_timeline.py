# -*- coding: utf-8 -*-
"""验收：输入框 → 调度层 → 会话视图的 timeline 输出层。"""
from __future__ import annotations

import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
fail = 0


def check(label, cond, detail=""):
    global fail
    print("%-6s %s %s" % ("PASS" if cond else "FAIL!!", label, detail))
    if not cond:
        fail += 1


def main() -> int:
    js = (ROOT / "dgtf_app" / "static" / "app.js").read_text(encoding="utf-8")
    check("前端认 timeline 结构", "Array.isArray(run.timeline)" in js)
    check("前端保留旧 steps 兼容", "Array.isArray(run.steps)" in js)

    token = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
    c = ssl.create_default_context()
    c.check_hostname = False
    c.verify_mode = ssl.CERT_NONE
    url = "https://127.0.0.1:8765/api/super_agent/unified/run?t=" + token
    payload = {
        "task": "在 tmp 下建个时间线验收目录", "dispatch": True,
        "backend": "actions",
        "actions": [{"op": "mkdir", "path": "tmp/timeline_check"},
                    {"op": "write_file", "path": "tmp/timeline_check/a.txt",
                     "content": "TIMELINE_OK"}]}
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req, timeout=60, context=c).read().decode(
        "utf-8", "replace"))
    run = r.get("run") or {}
    tl = run.get("timeline") or []
    types = [str(x.get("type") or "") for x in tl]
    print("status=%s backend=%s timeline=%d types=%s" % (
        run.get("status"), run.get("backend"), len(tl), types))
    for x in tl[:6]:
        print("  [%s] %s" % (x.get("type"), str(x.get("text"))[:150]))
    check("run 带 timeline", bool(tl))
    check("包含调度链事件", "dispatch_plan" in types)
    check("包含后端尝试事件", "dispatch_attempt" in types)
    check("包含动作事件", "action" in types)
    check("时间线文本可读", any("mkdir" in str(x.get("text") or "") for x in tl))
    f = ROOT / "tmp" / "timeline_check" / "a.txt"
    check("任务真的完成", f.is_file() and f.read_text(encoding="utf-8") == "TIMELINE_OK")

    # 清理验收产物
    import shutil
    d = ROOT / "tmp" / "timeline_check"
    if d.is_dir():
        shutil.rmtree(d)

    print("\n[结果] 失败项 = %d" % fail)
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
