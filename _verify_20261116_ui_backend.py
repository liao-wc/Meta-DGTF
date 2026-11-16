# -*- coding: utf-8 -*-
"""验收：调度后端 UI 可见可选 + 主链透传 + 结果区显示降级链。"""
from __future__ import annotations

import json
import re
import ssl
import subprocess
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


def post(path, payload, token, timeout=90):
    c = ssl.create_default_context()
    c.check_hostname = False
    c.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(
        "https://127.0.0.1:8765" + path + "?t=" + token,
        data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=c) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main() -> int:
    html = (ROOT / "dgtf_app" / "static" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "dgtf_app" / "static" / "app.js").read_text(encoding="utf-8")
    check("HTML 有调度后端下拉", 'id="sa-dispatch-backend"' in html)
    block = html.split('id="sa-dispatch-backend"')[1].split("</select>")[0]
    opts = re.findall(r'<option value="([^"]*)"', block)
    check("下拉含 9 个选项", len(opts) == 9, str(opts))
    check("app.js 透传 backend", "_saBody.backend = _saBackend" in js)
    check("app.js 渲染降级链", "降级链" in js and "run.backend" in js)

    token = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
    edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
    if edge.is_file():
        dom = subprocess.run(
            [str(edge), "--headless=new", "--ignore-certificate-errors",
             "--disable-gpu", "--no-first-run", "--dump-dom",
             "https://127.0.0.1:8765/?t=" + token,
             "--virtual-time-budget=6000"],
            capture_output=True, timeout=90).stdout.decode("utf-8", "replace")
        check("无头渲染出下拉", 'id="sa-dispatch-backend"' in dom,
              "DOM %d 字符" % len(dom))
        check("无头渲染出选项文案", "deepseek_web（已登录网页版" in dom)

    r1 = post("/api/super_agent/unified/run",
              {"task": "随便聊两句", "dispatch": True, "dry_run": True,
               "backend": "dry"}, token)
    run1 = r1.get("run") or {}
    check("后端透传到主链", run1.get("backend") == "dry",
          "backend=%s" % run1.get("backend"))

    r2 = post("/api/super_agent/unified/run",
              {"task": "请只回复 UI_OK 六个字符", "dispatch": True}, token)
    run2 = r2.get("run") or {}
    check("自动调度仍选网页版", run2.get("backend") == "deepseek_web" and
          "UI_OK" in str(run2.get("final") or ""),
          "backend=%s final=%r" % (run2.get("backend"),
                                   str(run2.get("final"))[:80]))

    print("\n[结果] 失败项 = %d" % fail)
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
