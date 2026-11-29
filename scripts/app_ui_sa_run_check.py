# -*- coding: utf-8 -*-
"""UI acceptance: submit a Super Agent task in the real browser UI."""
from __future__ import annotations
import json, os, sys, time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
EDGE = os.environ.get("DGTF_EDGE") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
TASK = (sys.argv[1] if len(sys.argv) > 1 else
        "帮我调用 MCP 工具 sa-desktop.desktop_windows")
EXPECT = (sys.argv[2] if len(sys.argv) > 2 else "MCP")
PERM = (sys.argv[3] if len(sys.argv) > 3 else "danger-full-access")
opts = Options()
if Path(EDGE).is_file():
    opts.binary_location = EDGE
for a in ("--headless=new", "--ignore-certificate-errors", "--disable-gpu",
          "--no-sandbox", "--window-size=1500,1000"):
    opts.add_argument(a)
opts.accept_insecure_certs = True
d = webdriver.Edge(options=opts)
out = {"ok": False}
try:
    d.get("https://127.0.0.1:8765/?t=" + TOKEN)
    WebDriverWait(d, 25).until(EC.presence_of_element_located((By.ID, "question")))
    try:
        d.execute_script(
            "try{localStorage.setItem('dgtf_agent_permission',arguments[0]);"
            "}catch(_){}"
            "try{if(typeof dgtfAgentCfg==='object'&&dgtfAgentCfg)"
            "{dgtfAgentCfg.permission=arguments[0];}}catch(_){}", PERM)
    except Exception:  # noqa: BLE001
        pass
    d.execute_script(
        "window.__saCheckTask = arguments[0];"
        "var q=document.getElementById('question');"
        "if(q){q.value=arguments[0];"
        "q.dispatchEvent(new Event('input',{bubbles:true}));}"
        "return (typeof startUnifiedSaHome);", TASK)
    d.execute_script("startUnifiedSaHome(arguments[0]); return true;", TASK)
    end = time.time() + 150
    final = ""
    status = ""
    while time.time() < end:
        time.sleep(2)
        try:
            status = d.execute_script(
                "var e=document.getElementById('sa-home-status');"
                "return e ? (e.innerText||'') : '';") or ""
        except Exception:  # noqa: BLE001
            status = ""
        try:
            final = d.execute_script(
                "var ns=document.querySelectorAll('.sa-main-body');"
                "if(!ns.length) return '';"
                "return ns[ns.length-1].innerText||'';") or ""
        except Exception:  # noqa: BLE001
            final = ""
        if final and (EXPECT in final or "mcp_call" in final):
            break
        if "done" in status.lower() or "完成" in status:
            if final:
                break
    shot = ROOT / "docs" / "reports" / "app_ui_sa_run_20261129.png"
    d.save_screenshot(str(shot))
    out = {"ok": bool(final) and (EXPECT in final or "mcp_call" in final),
           "task": TASK, "expect": EXPECT, "status": status[:500],
           "final": final[:1600], "screenshot": str(shot),
           "screenshot_bytes": shot.stat().st_size if shot.is_file() else 0}
finally:
    try:
        d.quit()
    except Exception:  # noqa: BLE001
        pass
(ROOT / "docs" / "reports" / "app_ui_sa_run_check_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out.get(k) for k in ("ok", "status", "final",
                                         "screenshot_bytes")},
                 ensure_ascii=False, indent=1))
raise SystemExit(0 if out.get("ok") else 1)
