# -*- coding: utf-8 -*-
"""UI acceptance: App overview shows storage consistency line."""
from __future__ import annotations
import json, os, sys, time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
EDGE = os.environ.get("DGTF_EDGE") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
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
    # 欢迎页先点“Super Agent”入口，概览面板才会渲染。
    try:
        btns = d.find_elements(By.XPATH, "//button[contains(., 'Super Agent')]")
        if btns:
            d.execute_script("arguments[0].click()", btns[0])
            time.sleep(2)
        tabs = d.find_elements(XPATH, "//button[normalize-space()='概览']")
        if tabs:
            d.execute_script("arguments[0].click()", tabs[0])
            time.sleep(2)
    except Exception:  # noqa: BLE001
        pass
    box = WebDriverWait(d, 30).until(
        EC.presence_of_element_located((By.ID, "dgtf-agent-overview")))
    try:
        d.execute_script(
            "if (typeof showDgtfAgentOverview === 'function')"
            " { showDgtfAgentOverview(); }")
    except Exception:  # noqa: BLE001
        pass
    end = time.time() + 25
    text = ""
    while time.time() < end:
        text = d.execute_script(
            "var e=document.getElementById('dgtf-agent-overview');"
            "return e ? (e.innerText || e.textContent || '') : '';")
        if "存储一致性" in text:
            break
        time.sleep(1)
    shot = ROOT / "docs" / "reports" / "app_ui_overview_20261129.png"
    d.save_screenshot(str(shot))
    out = {"ok": "存储一致性" in text and "goals" in text
           and "操作预检" in text and "双向监督" in text
           and "后台" in text and "现场可见" in text and "混合分工" in text,
           "contains_storage": "存储一致性" in text,
           "contains_goals": "goals" in text,
           "contains_playbook": "操作预检" in text,
           "contains_mutual": "双向监督" in text,
           "contains_background": "后台" in text,
           "contains_activity": "现场可见" in text,
           "contains_hybrid": "混合分工" in text,
           "text": text[:1200],
           "screenshot": str(shot),
           "screenshot_bytes": shot.stat().st_size if shot.is_file() else 0}
finally:
    try:
        d.quit()
    except Exception:  # noqa: BLE001
        pass
(ROOT / "docs" / "reports" / "app_ui_storage_check_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out.get("ok") else 1)
