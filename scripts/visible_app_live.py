# -*- coding: utf-8 -*-
"""Visible Edge live acceptance on the real App (port 8765)."""
import json
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
STATUS = ROOT / "docs" / "live_visible_status.json"
status = {"ok": False, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
          "steps": []}


def mark(name, ok, detail=""):
    status["steps"].append({"name": name, "ok": bool(ok),
                            "detail": str(detail)[:500]})
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=1),
                      encoding="utf-8")


o = Options()
o.binary_location = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
for a in ("--ignore-certificate-errors", "--no-sandbox",
          "--start-maximized", "--window-size=1440,1000"):
    o.add_argument(a)
o.accept_insecure_certs = True
d = webdriver.Edge(options=o)
try:
    d.get(BASE + "/?t=" + TOK + "&visible=1")
    WebDriverWait(d, 30).until(lambda x: x.find_elements(By.ID, "pill-dgtf-agent"))
    d.execute_script("document.querySelector('#pill-dgtf-agent').click()")
    time.sleep(1)
    d.execute_script("openSheet('view-agent')")
    WebDriverWait(d, 20).until(lambda x: x.find_elements(By.ID, "dgtf-agent-config-btn"))
    d.execute_script("document.querySelector('#dgtf-agent-config-btn').click()")
    WebDriverWait(d, 25).until(lambda x: x.find_elements(By.ID, "dgtf-agent-saeml-list"))
    time.sleep(1)
    for bid in ("dgtf-agent-saeml-refresh", "dgtf-agent-sa-skills-refresh",
                "dgtf-agent-critique-refresh", "dgtf-agent-proposals-refresh",
                "dgtf-agent-eml-refresh"):
        d.execute_script("const b=document.querySelector('#%s'); if(b) b.click();" % bid)
    time.sleep(2)
    mark("panels_loaded", True)
    for name, box in (("sa_eml", "dgtf-agent-saeml-list"),
                      ("skills", "dgtf-agent-sa-skills-list"),
                      ("critique", "dgtf-agent-critique-list"),
                      ("proposals", "dgtf-agent-proposals-list")):
        txt = d.find_element(By.ID, box).text.strip()
        mark(name, bool(txt), txt[:200])
        if name == "sa_eml":
            mark("sa_eml_metric_split",
                 ("active 一致" in txt and "shadow 观察" in txt), txt[:200])

    # highlight the learning panels so the user can see the live test
    d.execute_script("""
      ['dgtf-agent-saeml-list','dgtf-agent-sa-skills-list',
       'dgtf-agent-critique-list','dgtf-agent-proposals-list'].forEach(function(id){
        var e=document.getElementById(id); if(e){e.style.outline='2px solid #39c5cf';}
      });
      var b=document.getElementById('dgtf-agent-eml-list');
      if(b){b.style.outline='2px solid #39c5cf';}
    """)
    time.sleep(1)

    # operate the visible SA EML gray switch and rollback
    try:
        d.execute_script("document.querySelector('#dgtf-agent-saeml-active').click()")
        time.sleep(2)
        _active_txt = d.find_element(By.ID, "dgtf-agent-saeml-list").text
        mark("gray_active_ui", "模式：active" in _active_txt, _active_txt[:180])
        d.execute_script("document.querySelector('#dgtf-agent-saeml-shadow').click()")
        time.sleep(2)
        _shadow_txt = d.find_element(By.ID, "dgtf-agent-saeml-list").text
        mark("gray_rollback_ui", "模式：shadow" in _shadow_txt, _shadow_txt[:180])
    except Exception as exc:
        mark("gray_switch_ui", False, str(exc)[:300])

    # generate an improvement task through the visible UI
    try:
        d.execute_script("document.querySelector('#dgtf-agent-self-improve-run').click()")
        time.sleep(4)
        _cit = d.find_element(By.ID, "dgtf-agent-critique-list").text
        mark("self_improve_ui", ("已生成改进任务" in _cit), _cit[:200])
    except Exception as exc:
        mark("self_improve_ui", False, str(exc)[:300])

    # submit a live mission through the real UI
    d.execute_script("""
      const g=document.querySelector('#dgtf-agent-mission-goal');
      if(g) g.value='计算600+600';
      const b=document.querySelector('#dgtf-agent-mission-run');
      if(b) b.click();
    """)
    time.sleep(2)
    last = ""
    deadline = time.time() + 90
    while time.time() < deadline:
        time.sleep(2)
        last = d.find_element(By.ID, "dgtf-agent-mission-list").text
        if "600 + 600 = 1200" in last and "done" in last:
            break
    mark("ui_mission", ("600 + 600 = 1200" in last), last[:500])

    try:
        d.execute_script(
            "document.getElementById('dgtf-agent-saeml-list').scrollIntoView({block:'center'})")
    except Exception:
        pass
    time.sleep(1)
    png = ROOT / "docs" / "live_visible_20261111.png"
    d.save_screenshot(str(png))
    status["screenshot"] = str(png)
    status["ok"] = all(s["ok"] for s in status["steps"])
    mark("ready", True, "browser left open for user")

    # keep the visible browser open for the user
    while True:
        time.sleep(60)
except Exception as exc:
    mark("fatal", False, "%s: %s" % (type(exc).__name__, exc))
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    try:
        d.quit()
    except Exception:
        pass
