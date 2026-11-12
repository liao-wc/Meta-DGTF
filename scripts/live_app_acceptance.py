# -*- coding: utf-8 -*-
"""Full App acceptance through the single fixed visible browser."""
import json
import ssl
import time
import urllib.request
from pathlib import Path

from ensure_live_browser import ensure
from live_browser import click, exec_js, screenshot, return_first_screen

ROOT = Path(__file__).resolve().parent.parent
OUT = {"ok": False, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": []}


def mark(name, ok, detail=""):
    OUT["steps"].append({"name": name, "ok": bool(ok),
                         "detail": str(detail)[:400]})


def api_get(path):
    tok = (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()
    ctx = ssl._create_unverified_context()
    url = ("https://127.0.0.1:8765" + path + "?t=" + tok)
    return json.loads(urllib.request.urlopen(
        url, context=ctx, timeout=30).read().decode("utf-8", "replace"))


def js(script):
    r = exec_js(script)
    return r.get("result") if isinstance(r, dict) and r.get("ok") else None


def wait_for(expr, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        if js("return !!(" + expr + ");"):
            return True
        time.sleep(0.5)
    return False


ens = ensure()
mark("browser", ens.get("ok"), ens)
js("location.reload();")
time.sleep(4)
click("#pill-dgtf-agent")
time.sleep(1)
js("if(typeof openSheet==='function') openSheet('view-agent');")
time.sleep(1)
click("#dgtf-agent-config-btn")
mark("config", wait_for("document.querySelector('#dgtf-agent-saeml-list')"))

for sel in ("dgtf-agent-saeml-refresh", "dgtf-agent-sa-skills-refresh",
            "dgtf-agent-critique-refresh", "dgtf-agent-proposals-refresh",
            "dgtf-agent-eml-refresh"):
    click("#" + sel)
time.sleep(2)
for name, sel in (("sa_eml", "dgtf-agent-saeml-list"),
                  ("skills", "dgtf-agent-sa-skills-list"),
                  ("critique", "dgtf-agent-critique-list"),
                  ("proposals", "dgtf-agent-proposals-list")):
    txt = js("return (document.querySelector('#%s')||{}).innerText || '';" % sel) or ""
    mark(name, bool(txt.strip()), txt[:160])

# gray active + rollback
click("#dgtf-agent-saeml-active")
_active_txt = ""
for _i in range(8):
    time.sleep(1)
    _active_txt = (js("return (document.querySelector('#dgtf-agent-saeml-list')||{}).innerText||'';") or "")
    if "模式：active" in _active_txt:
        break
mark("gray_active", "模式：active" in _active_txt, _active_txt[:160])
click("#dgtf-agent-saeml-shadow")
_shadow_txt = ""
for _i in range(8):
    time.sleep(1)
    _shadow_txt = (js("return (document.querySelector('#dgtf-agent-saeml-list')||{}).innerText||'';") or "")
    if "模式：shadow" in _shadow_txt:
        break
mark("gray_rollback", "模式：shadow" in _shadow_txt, _shadow_txt[:160])

# self improvement via UI
click("#dgtf-agent-self-improve-run")
time.sleep(5)
ctext = js("return (document.querySelector('#dgtf-agent-critique-list')||{}).innerText||'';") or ""
mark("self_improve", ("已生成改进任务" in ctext), ctext[:200])

# resolve latest proposal via UI if open
ptext = js("return (document.querySelector('#dgtf-agent-proposals-list')||{}).innerText||'';") or ""
if "open" in ptext:
    click("#dgtf-agent-proposal-resolve")
    time.sleep(3)
    ptext2 = js("return (document.querySelector('#dgtf-agent-proposals-list')||{}).innerText||'';") or ""
    mark("proposal_resolve", "open" not in ptext2, ptext2[:200])
else:
    mark("proposal_resolve", True, "no open proposal")

# submit a real mission through the UI
pre = js("const b=document.querySelector('#dgtf-agent-mission-list');"
         " return b&&b.children[0]?b.children[0].innerText.split(' ')[0]:'';") or ""
js("""
 const g=document.querySelector('#dgtf-agent-mission-goal');
 if(g) g.value='计算1000+1000';
 document.querySelector('#dgtf-agent-mission-run').click();
""")
mid = ""
for _ in range(30):
    time.sleep(2)
    head = js("const b=document.querySelector('#dgtf-agent-mission-list');"
              " return b&&b.children[0]?b.children[0].innerText.split(' ')[0]:'';") or ""
    if head and head != pre:
        mid = head
        break
status = ""
result = ""
for _ in range(60):
    time.sleep(2)
    try:
        ms = api_get("/api/agent/missions").get("missions") or []
    except Exception:
        ms = []
    cur = [m for m in ms if str(m.get("id") or "").startswith(mid)]
    if cur:
        m = cur[0]
        status = str(m.get("status") or "")
        result = str(m.get("result") or "")
        if status in ("done", "failed"):
            break
mark("ui_mission", ("1000 + 1000 = 2000" in result), (mid + " " + status + " " + result)[:300])

mark("screenshot", (screenshot(str(ROOT / "docs" / "live_app_acceptance_20261111.png")) or {}).get("ok"))
mark("first_screen", return_first_screen())
OUT["ok"] = all(s["ok"] for s in OUT["steps"])
(ROOT / "docs" / "live_app_acceptance_full.json").write_text(
    json.dumps(OUT, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(OUT, ensure_ascii=False)[:3500])
raise SystemExit(0 if OUT["ok"] else 1)
