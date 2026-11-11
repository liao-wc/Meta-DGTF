# -*- coding: utf-8 -*-
"""Full App acceptance through the single fixed visible browser."""
import json
import time
from pathlib import Path

from ensure_live_browser import ensure
from live_browser import click, exec_js, screenshot, return_first_screen

ROOT = Path(__file__).resolve().parent.parent
OUT = {"ok": False, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": []}


def mark(name, ok, detail=""):
    OUT["steps"].append({"name": name, "ok": bool(ok),
                         "detail": str(detail)[:400]})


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
time.sleep(2)
mark("gray_active", "模式：active" in (js("return (document.querySelector('#dgtf-agent-saeml-list')||{}).innerText||'';") or ""))
click("#dgtf-agent-saeml-shadow")
time.sleep(2)
mark("gray_rollback", "模式：shadow" in (js("return (document.querySelector('#dgtf-agent-saeml-list')||{}).innerText||'';") or ""))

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
js("""
 const g=document.querySelector('#dgtf-agent-mission-goal');
 if(g) g.value='计算1000+1000';
 document.querySelector('#dgtf-agent-mission-run').click();
""")
first = ""
for _ in range(60):
    time.sleep(2)
    first = js("const b=document.querySelector('#dgtf-agent-mission-list');"
               " return b&&b.children[0]?b.children[0].innerText:'';") or ""
    if "done" in first:
        break
mark("ui_mission", ("1000 + 1000 = 2000" in first), first[:300])

mark("screenshot", (screenshot(str(ROOT / "docs" / "live_app_acceptance_20261111.png")) or {}).get("ok"))
mark("first_screen", return_first_screen())
OUT["ok"] = all(s["ok"] for s in OUT["steps"])
(ROOT / "docs" / "live_app_acceptance_full.json").write_text(
    json.dumps(OUT, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(OUT, ensure_ascii=False)[:3500])
raise SystemExit(0 if OUT["ok"] else 1)
