# -*- coding: utf-8 -*-
"""App 性能与 UX 实机验收：首屏、接口、配置面板、架构流水线、收尾。"""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from live_browser import exec_js, return_first_screen, status  # noqa: E402

TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def api_ms(path):
    t = time.time()
    try:
        sep = "&" if "?" in path else "?"
        urllib.request.urlopen(BASE + path + sep + "t=" + TOKEN,
                               context=CTX, timeout=20).read()
        return {"ok": True, "ms": round((time.time() - t) * 1000)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "ms": round((time.time() - t) * 1000),
                "error": str(exc)[:120]}


def main():
    started = time.time()
    exec_js("location.href=location.protocol+'//'+location.host"
            "+'/?perf=1';")
    time.sleep(6)
    nav = exec_js("return (()=>{const n=performance.getEntriesByType('navigation')[0]||{};"
                  "return {dom:n.domContentLoadedEventEnd||0,load:n.loadEventEnd||0,"
                  "duration:n.duration||0,title:document.title};})();").get("result") or {}
    apis = {p: api_ms(p) for p in
            ("/api/health", "/api/agent/closed_loop/state",
             "/api/dsh/current/events?full=1&limit=20")}
    t0 = time.time()
    exec_js("return (()=>{const e=document.getElementById('dgtf-agent-config-btn');"
            "if(e){e.click();return true}return false})();")
    opened = False
    for _ in range(20):
        time.sleep(0.3)
        if exec_js("return !!document.querySelector('#view-agent-config.active');").get("result"):
            opened = True
            break
    open_ms = round((time.time() - t0) * 1000)
    panel = exec_js("return {body:document.body.className,"
                    "pipeline:[...document.querySelectorAll('#sa-plan-pipeline .sa-plan-step')].map(e=>e.textContent),"
                    "roles:[...document.querySelectorAll('#sa-roles .sa-role')].map(e=>e.textContent),"
                    "policy:(document.getElementById('sa-policy')||{}).textContent,"
                    "arch:(document.getElementById('sa-architecture')||{}).innerText.slice(0,120)};").get("result") or {}
    exec_js("try{if(typeof closeSheet==='function')closeSheet();}catch(e){} return true;")
    time.sleep(0.8)
    closed = exec_js("return {panel:document.body.classList.contains('panel-open'),"
                     "welcome:getComputedStyle(document.getElementById('welcome')).display,"
                     "composer:!!document.querySelector('#question')};").get("result") or {}
    first = return_first_screen()
    result = {
        "ok": bool(opened and not closed.get("panel") and closed.get("composer")
                   and first and all(v.get("ok") for v in apis.values())),
        "elapsed_s": round(time.time() - started, 2),
        "nav": nav,
        "api": apis,
        "open_config_ms": open_ms,
        "panel": panel,
        "closed": closed,
        "first_screen": first,
        "browser": status(),
    }
    print(json.dumps(result, ensure_ascii=False, indent=1))
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
