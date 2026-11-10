# -*- coding: utf-8 -*-
"""Dialog E2E for backend=dgtf_super_agent (standalone Super Agent V2 chain)."""
import json, ssl, time, urllib.request, http.cookiejar
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
ctx = ssl._create_unverified_context(); jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar),
                                 urllib.request.HTTPSHandler(context=ctx))
def req(path, data=None):
    b = json.dumps(data).encode() if data is not None else None
    h = {"Content-Type": "application/json"} if b is not None else {}
    r = op.open(urllib.request.Request(BASE + path + "?t=" + TOK, data=b, headers=h,
                                       method="POST" if b is not None else "GET"), timeout=60)
    return json.loads(r.read().decode("utf-8", "replace"))
old = req("/api/agent/config").get("config") or {}
try:
    cfg = dict(old); cfg["backend"] = "dgtf_super_agent"; cfg["permission"] = "read-only"
    req("/api/agent/config", cfg)
    opts = Options(); opts.binary_location = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    for a in ["--headless=new", "--ignore-certificate-errors", "--disable-gpu", "--no-sandbox"]:
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    out = {"ok": False, "steps": []}
    d = webdriver.Edge(options=opts)
    try:
        d.get(BASE + "/?t=" + TOK + "&e2e=1")
        WebDriverWait(d, 25).until(lambda x: x.find_elements(By.ID, "pill-dgtf-agent"))
        d.execute_script("document.querySelector('#pill-dgtf-agent').click()")
        q = d.find_element(By.ID, "question"); q.clear(); q.send_keys("检查工作区")
        d.execute_script("document.querySelector('#run-btn').click()")
        WebDriverWait(d, 90).until(lambda x: ("最终答案" in x.find_element(By.ID, "runlog-body").text)
                                   or ("自主 Agent 失败" in x.find_element(By.ID, "runlog-body").text))
        time.sleep(2)
        d.execute_script(
            "document.querySelectorAll('.sa-process-details').forEach(x => { x.open = true; })")
        time.sleep(0.3)
        text = d.find_element(By.ID, "runlog-body").text
        out["steps"].append({"step": "v2main_final", "ok": ("最终答案" in text) and ("Super Agent" in text), "detail": text[:1200]})
        out["steps"].append({"step": "tool_events", "ok": ("list_files" in text), "detail": ""})
        try:
            d.execute_script("document.querySelector('#sa-history-select').focus()")
            try:
                WebDriverWait(d, 10).until(lambda x: len(x.execute_script("return Array.from(document.querySelector('#sa-history-select').options).map(o=>o.value).filter(Boolean)")) > 0)
            except Exception:
                pass
            opts = d.execute_script("return Array.from(document.querySelector('#sa-history-select').options).map(o=>o.value).filter(Boolean)")
            if opts:
                d.execute_script("const s=document.querySelector('#sa-history-select'); s.value=s.options[1].value; s.dispatchEvent(new Event('change'));")
                WebDriverWait(d, 15).until(lambda x: "历史运行" in x.find_element(By.ID, "rl-meta").text or "历史运行" in x.find_element(By.ID, "runlog-body").text)
                out["steps"].append({"step": "history_load", "ok": True, "detail": str(len(opts)) + " 个历史会话"})
            else:
                out["steps"].append({"step": "history_load", "ok": True, "detail": "无历史会话，跳过"})
        except Exception as exc:
            out["steps"].append({"step": "history_load", "ok": False, "detail": str(exc)[:200]})
        d.execute_script("openSheet('view-agent')")
        WebDriverWait(d, 15).until(lambda x: x.find_elements(By.ID, "dgtf-agent-config-btn"))
        d.execute_script("document.querySelector('#dgtf-agent-config-btn').click()")
        WebDriverWait(d, 20).until(lambda x: ("Super Agent" in x.find_element(By.ID, "dgtf-agent-overview").text or "Super Agent" in x.find_element(By.ID, "dgtf-agent-overview").text))
        ov = d.find_element(By.ID, "dgtf-agent-overview").text
        out["steps"].append({"step": "super_agent_overview", "ok": (("Super Agent" in ov) or ("Super Agent" in ov)), "detail": ov[:300]})
        WebDriverWait(d, 10).until(lambda x: x.find_elements(By.ID, "dgtf-agent-remote-enabled"))
        d.execute_script("document.querySelector('#dgtf-agent-remote-enabled').checked=true; document.querySelector('#dgtf-agent-config-save').click()")
        time.sleep(2)
        cfg = req("/api/agent/config").get("config") or {}
        out["steps"].append({"step": "remote_toggle_save", "ok": bool(cfg.get("remote_api_enabled")), "detail": str(cfg.get("remote_api_enabled"))})
        d.execute_script("document.querySelector('#dgtf-agent-remote-enabled').checked=false; document.querySelector('#dgtf-agent-config-save').click()")
        time.sleep(2)
        cfg = req("/api/agent/config").get("config") or {}
        out["steps"].append({"step": "remote_toggle_restore", "ok": not cfg.get("remote_api_enabled"), "detail": str(cfg.get("remote_api_enabled"))})
        d.execute_script("document.querySelector('#dgtf-agent-quality-threshold').value=40; document.querySelector('#dgtf-agent-config-save').click()")
        time.sleep(2)
        cfg = req("/api/agent/config").get("config") or {}
        out["steps"].append({"step": "quality_threshold_save", "ok": int(cfg.get("quality_threshold") or 0) == 40, "detail": str(cfg.get("quality_threshold"))})
        d.execute_script("document.querySelector('#dgtf-agent-quality-threshold').value=50; document.querySelector('#dgtf-agent-config-save').click()")
        time.sleep(2)
        cfg = req("/api/agent/config").get("config") or {}
        out["steps"].append({"step": "quality_threshold_restore", "ok": int(cfg.get("quality_threshold") or 0) == 50, "detail": str(cfg.get("quality_threshold"))})
        out["ok"] = all(s["ok"] for s in out["steps"])
    finally:
        d.quit()
finally:
    try:
        cfg = dict(old); req("/api/agent/config", cfg)
    except Exception:
        pass
(ROOT / "docs" / "agent_v2main_dialog_e2e_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False)[:2500])
raise SystemExit(0 if out.get("ok") else 1)
