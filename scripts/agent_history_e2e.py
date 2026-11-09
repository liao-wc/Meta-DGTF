# -*- coding: utf-8 -*-
import json, ssl, time, uuid, urllib.request, http.cookiejar
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

ROOT = Path(r"D:\Meta-DGTF-道生三阶模型")
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
ctx = ssl._create_unverified_context()
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar),
                                 urllib.request.HTTPSHandler(context=ctx))

def req(path, data=None, headers=None, timeout=60):
    sep = "&" if "?" in path else "?"
    h = dict(headers or {})
    b = None
    if data is not None:
        b = json.dumps(data).encode()
        h["Content-Type"] = "application/json"
    r = op.open(urllib.request.Request(BASE + path + sep + "t=" + TOK,
                                       data=b, headers=h,
                                       method="POST" if data is not None else "GET"),
                timeout=timeout)
    return r.status, json.loads(r.read().decode("utf-8", "replace"))

csrf = req("/api/csrf")[1]["csrf"]
sid = "hist-" + uuid.uuid4().hex[:8]
# run a dry session to persist trace
url = BASE + "/api/agent/autonomous/stream?t=" + TOK
body = json.dumps({"task": "检查工作区", "backend": "dry",
                   "permission": "read-only", "session_id": sid}).encode()
r = op.open(urllib.request.Request(url, data=body,
                                   headers={"Content-Type": "application/json",
                                            "X-CSRF-Token": csrf},
                                   method="POST"), timeout=90)
for _ in r:
    pass

out = {"ok": False, "sid": sid, "steps": []}
d = None
try:
    opts = Options()
    opts.binary_location = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    for a in ["--headless=new", "--ignore-certificate-errors", "--disable-gpu", "--no-sandbox"]:
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    d = webdriver.Edge(options=opts)

    def step(name, ok, detail=""):
        out["steps"].append({"step": name, "ok": bool(ok), "detail": str(detail)[:600]})
        if not ok:
            raise AssertionError(name + ": " + str(detail))

    d.get(BASE + "/?t=" + TOK + "&e2e=1")
    WebDriverWait(d, 25).until(EC.presence_of_element_located((By.ID, "pill-dgtf-agent")))
    d.execute_script("openSheet('view-agent')")
    WebDriverWait(d, 15).until(EC.visibility_of_element_located((By.ID, "view-agent")))
    d.execute_script("document.querySelector('#dgtf-agent-config-btn').click()")
    WebDriverWait(d, 10).until(EC.visibility_of_element_located((By.ID, "dgtf-agent-config-box")))
    WebDriverWait(d, 15).until(lambda x: x.execute_script(
        "return document.querySelector('#dgtf-agent-session') && document.querySelector('#dgtf-agent-session').options.length > 1"))
    d.execute_script("""
      var sel=document.querySelector('#dgtf-agent-session');
      for (var i=0;i<sel.options.length;i++){ if(sel.options[i].value==='%s'){sel.selectedIndex=i;sel.dispatchEvent(new Event('change'));break;} }
    """ % sid)
    step("session_selected", d.execute_script("return document.querySelector('#dgtf-agent-session').value") == sid)
    d.execute_script("document.querySelector('#dgtf-agent-load-trace').click()")
    WebDriverWait(d, 20).until(lambda x: "历史运行" in x.find_element(By.ID, "runlog-body").text)
    text = d.find_element(By.ID, "runlog-body").text
    step("history_replay", ("阶段 0" in text) and ("list_files" in text), text[:800])
    d.execute_script("document.querySelector('#dgtf-agent-new-session').click()")
    val = d.execute_script("return document.querySelector('#dgtf-agent-session').value")
    step("new_session", val == "", "value=" + str(val))
    d.save_screenshot(str(ROOT / "_audit_tmp" / "history_ui_e2e.png"))
    out["ok"] = all(x["ok"] for x in out["steps"])
except Exception as exc:
    out["error"] = type(exc).__name__ + ": " + str(exc)
finally:
    if d is not None:
        try: d.quit()
        except Exception: pass
(ROOT / "_audit_tmp" / "history_ui_e2e.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
