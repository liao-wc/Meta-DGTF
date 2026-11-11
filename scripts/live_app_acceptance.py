# -*- coding: utf-8 -*-
"""Live App acceptance: operate the real Super Agent UI and record evidence."""
import json
import ssl
import time
import urllib.request
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
OUT = {"ok": False, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
       "checks": [], "screenshot": ""}


def _get(path):
    ctx = ssl._create_unverified_context()
    return json.loads(urllib.request.urlopen(
        BASE + path + "?t=" + TOK, context=ctx, timeout=30).read().decode())


opts = Options()
opts.binary_location = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
for a in ("--headless=new", "--ignore-certificate-errors",
          "--disable-gpu", "--no-sandbox", "--window-size=1440,1000"):
    opts.add_argument(a)
opts.accept_insecure_certs = True

d = webdriver.Edge(options=opts)
try:
    d.get(BASE + "/?t=" + TOK + "&live=1")
    WebDriverWait(d, 30).until(lambda x: x.find_elements(By.ID, "pill-dgtf-agent"))
    d.execute_script("document.querySelector('#pill-dgtf-agent').click()")
    time.sleep(1)
    d.execute_script("if (typeof openSheet==='function') openSheet('view-agent')")
    WebDriverWait(d, 20).until(lambda x: x.find_elements(By.ID, "dgtf-agent-config-btn"))
    d.execute_script("document.querySelector('#dgtf-agent-config-btn').click()")
    WebDriverWait(d, 25).until(lambda x: x.find_elements(By.ID, "dgtf-agent-saeml-list"))
    time.sleep(1)

    # refresh every learning panel through the real buttons
    for bid in ("dgtf-agent-saeml-refresh", "dgtf-agent-sa-skills-refresh",
                "dgtf-agent-critique-refresh", "dgtf-agent-proposals-refresh",
                "dgtf-agent-eml-refresh"):
        d.execute_script(
            "const b=document.querySelector('#%s'); if(b) b.click();" % bid)
    time.sleep(2)
    checks = []
    for name, box in (("sa_eml", "dgtf-agent-saeml-list"),
                      ("skills", "dgtf-agent-sa-skills-list"),
                      ("critique", "dgtf-agent-critique-list"),
                      ("proposals", "dgtf-agent-proposals-list"),
                      ("dgtf_eml", "dgtf-agent-eml-list")):
        txt = d.find_element(By.ID, box).text.strip()
        checks.append({"name": name, "ok": bool(txt), "text": txt[:300]})

    ver = _get("/api/agent/status").get("version")
    checks.append({"name": "app_version", "ok": ver == "2.10.50", "text": str(ver)})

    # operate a real mission through the UI
    d.execute_script("""
      const g=document.querySelector('#dgtf-agent-mission-goal');
      const b=document.querySelector('#dgtf-agent-mission-run');
      if(g){g.value='计算100+100';}
      if(b){b.click();}
    """)
    time.sleep(2)
    deadline = time.time() + 45
    last = ""
    while time.time() < deadline:
        d.execute_script(
            "const b=document.querySelector('#dgtf-agent-mission-refresh'); if(b) b.click();")
        time.sleep(2)
        last = d.find_element(By.ID, "dgtf-agent-mission-list").text
        if "done" in last:
            break
    checks.append({"name": "ui_mission", "ok": "done" in last, "text": last[:500]})

    png = ROOT / "docs" / "live_app_acceptance_20261111.png"
    d.save_screenshot(str(png))
    OUT["screenshot"] = str(png)
    try:
        el = d.find_element(By.ID, "dgtf-agent-saeml-list")
        d.execute_script("arguments[0].scrollIntoView({block:'center'})", el)
        time.sleep(1)
        png2 = ROOT / "docs" / "live_app_learning_20261111.png"
        d.save_screenshot(str(png2))
        OUT["learning_screenshot"] = str(png2)
    except Exception:
        pass
    OUT["checks"] = checks
    OUT["ok"] = all(c["ok"] for c in checks)
finally:
    d.quit()

(ROOT / "docs" / "live_app_acceptance_latest.json").write_text(
    json.dumps(OUT, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": OUT["ok"], "checks": OUT["checks"]},
                 ensure_ascii=False)[:4000])
raise SystemExit(0 if OUT["ok"] else 1)
