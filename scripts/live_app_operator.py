# -*- coding: utf-8 -*-
"""Operate the single fixed visible App browser (port 9223)."""
import json
import time
from pathlib import Path

from ensure_live_browser import ensure
from live_browser import click, exec_js, screenshot, status, return_first_screen

ROOT = Path(__file__).resolve().parent.parent
OUT = {"ok": False, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
       "steps": []}


def mark(name, ok, detail=""):
    OUT["steps"].append({"name": name, "ok": bool(ok),
                         "detail": str(detail)[:500]})


def one(script):
    r = exec_js(script)
    return r.get("result") if isinstance(r, dict) and r.get("ok") else None


def wait_for(expr, timeout=25):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if one("return !!(" + expr + ");"):
            return True
        time.sleep(0.5)
    return False


_ensure = ensure()
st = status()
OUT["ensure"] = _ensure
mark("browser_status", st.get("ok"), st.get("url"))
if st.get("ok"):
    click("#pill-dgtf-agent")
    time.sleep(1)
    one("if (typeof openSheet==='function') openSheet('view-agent');")
    wait_for("document.querySelector('#dgtf-agent-config-btn')")
    click("#dgtf-agent-config-btn")
    mark("config_open", wait_for("document.querySelector('#dgtf-agent-saeml-list')"))
    for sel in ("dgtf-agent-saeml-refresh", "dgtf-agent-sa-skills-refresh",
                "dgtf-agent-critique-refresh", "dgtf-agent-proposals-refresh",
                "dgtf-agent-eml-refresh"):
        click("#" + sel)
    time.sleep(2)
    for name, sel in (("sa_eml", "dgtf-agent-saeml-list"),
                      ("skills", "dgtf-agent-sa-skills-list"),
                      ("critique", "dgtf-agent-critique-list"),
                      ("proposals", "dgtf-agent-proposals-list")):
        txt = one("return (document.querySelector('#%s')||{}).innerText || '';" % sel)
        mark(name, bool(txt), (txt or "")[:200])

    # resolve the latest open proposal through the App UI
    try:
        click("#dgtf-agent-proposal-resolve")
        time.sleep(2)
        ptxt = one("return (document.querySelector('#dgtf-agent-proposals-list')||{}).innerText || '';") or ""
        mark("proposal_resolve_ui", ("resolved" in ptxt), ptxt[:200])
    except Exception as exc:
        mark("proposal_resolve_ui", False, str(exc)[:300])

    # submit a real mission through the App UI
    one("""
      const g=document.querySelector('#dgtf-agent-mission-goal');
      if(g) g.value='计算900+900';
      const b=document.querySelector('#dgtf-agent-mission-run');
      if(b) b.click();
    """)
    time.sleep(2)
    last = ""
    deadline = time.time() + 60
    while time.time() < deadline:
        time.sleep(2)
        last = one("return (document.querySelector('#dgtf-agent-mission-list')||{}).innerText || '';") or ""
        if "900 + 900 = 1800" in last and "done" in last:
            break
    mark("ui_mission", ("900 + 900 = 1800" in last), last[:400])

    shot = screenshot(str(ROOT / "docs" / "live_fixed_browser_20261111.png"))
    mark("screenshot", shot.get("ok"), shot.get("path"))
    OUT["ok"] = all(s["ok"] for s in OUT["steps"])
    mark("first_screen", return_first_screen())
    mark("ready", True, "fixed browser left open on first screen")

(ROOT / "docs" / "live_fixed_browser_status.json").write_text(
    json.dumps(OUT, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(OUT, ensure_ascii=False)[:3000])
raise SystemExit(0 if OUT["ok"] else 1)
