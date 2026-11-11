# -*- coding: utf-8 -*-
"""Run a task from the App first-screen input through the fixed browser."""
import json
import time
from pathlib import Path

from ensure_live_browser import ensure
from live_browser import click, exec_js, screenshot, type_text

ROOT = Path(__file__).resolve().parent.parent
OUT = {"ok": False, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}

ens = ensure()
OUT["ensure"] = ens
if not exec_js("return !!document.querySelector('#question');").get("result"):
    exec_js("location.reload();")
    time.sleep(4)
# Super Agent mode
exec_js("const b=document.querySelector('#pill-dgtf-agent'); if(b) b.click();")
time.sleep(1)
OUT["typed"] = type_text("#question", "从首屏输入框测试：计算12+12并给出结果")
time.sleep(1)
OUT["clicked"] = click("#run-btn")
time.sleep(3)
log = ""
for _ in range(45):
    log = exec_js("return (document.querySelector('#runlog-body')||{}).innerText||'';").get("result", "") or ""
    if "最终答案" in log or "12 + 12 = 24" in log or "失败" in log:
        break
    time.sleep(2)
OUT["log"] = log[:1000]
OUT["ok"] = ("12 + 12 = 24" in log)
OUT["screenshot"] = screenshot(str(ROOT / "docs" / "live_first_screen_20261111.png"))
(ROOT / "docs" / "live_first_screen_status.json").write_text(
    json.dumps(OUT, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": OUT["ok"], "log": OUT["log"][:400]},
                 ensure_ascii=False))
raise SystemExit(0 if OUT["ok"] else 1)
