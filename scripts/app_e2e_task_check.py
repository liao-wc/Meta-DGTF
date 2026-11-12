# -*- coding: utf-8 -*-
"""App 实机端到端验收：配置面板派发任务 → 子会话执行 → 统一输出。"""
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
TASK = "请只读检查并只回复：实机UI验收通过。"


def get(path):
    sep = "&" if "?" in path else "?"
    with urllib.request.urlopen(BASE + path + sep + "t=" + TOKEN,
                                context=CTX, timeout=30) as r:
        return json.loads(r.read().decode())


def main():
    out = {"ok": False}
    exec_js("location.href=location.protocol+'//'+location.host+'/?e2e=1';")
    time.sleep(6)
    exec_js("return (()=>{const e=document.getElementById('dgtf-agent-config-btn');"
            "if(e){e.click();return true}return false})();")
    time.sleep(2)
    out["opened"] = exec_js(
        "return !!document.querySelector('#view-agent-config.active');").get("result")
    # 先验证计划预览
    exec_js("var i=document.getElementById('sa-task-input');"
            "i.value=" + json.dumps(TASK) + ";"
            "i.dispatchEvent(new Event('input'));"
            "document.getElementById('sa-plan-preview').click();return true;")
    time.sleep(1.5)
    out["plan_preview"] = exec_js(
        "return (document.getElementById('sa-dispatch-msg')||{}).textContent;").get("result")
    # 派发
    exec_js("document.getElementById('sa-task-dispatch').click();return true;")
    time.sleep(2)
    msg = exec_js(
        "return (document.getElementById('sa-dispatch-msg')||{}).textContent;").get("result") or ""
    out["dispatch_msg"] = msg
    qid = ""
    for part in str(msg).split():
        if part.startswith("dshq-"):
            qid = part
    out["queue_id"] = qid
    row = None
    deadline = time.time() + 150
    while qid and time.time() < deadline:
        time.sleep(3)
        rows = get("/api/agent/closed_loop/queue").get("rows") or []
        hit = [x for x in rows if x.get("id") == qid]
        if hit:
            row = hit[0]
            if row.get("status") in ("done", "failed"):
                break
    out["queue_status"] = (row or {}).get("status")
    out["queue_answer"] = str((row or {}).get("answer") or "")[:400]
    out["elapsed_s"] = (row or {}).get("elapsed_s")
    time.sleep(2)
    out["card"] = exec_js(
        "return {chip:(document.getElementById('sa-state-chip')||{}).textContent,"
        "unified:(document.getElementById('super-agent-unified-text')||{}).textContent.slice(0,300),"
        "history:(document.getElementById('sa-task-history')||{}).innerText.slice(0,300)};").get("result") or {}
    exec_js("try{if(typeof closeSheet==='function')closeSheet();}catch(e){} return true;")
    time.sleep(0.8)
    out["closed"] = exec_js(
        "return {panel:document.body.classList.contains('panel-open'),"
        "composer:!!document.querySelector('#question')};").get("result") or {}
    out["first_screen"] = return_first_screen()
    out["browser"] = status()
    ok = (out.get("opened") and out.get("queue_status") == "done"
          and "实机UI验收通过" in (out.get("queue_answer") or "")
          and out["card"].get("unified")
          and not out["closed"].get("panel")
          and out["first_screen"])
    out["ok"] = bool(ok)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
