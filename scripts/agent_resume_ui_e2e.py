# -*- coding: utf-8 -*-
import json, ssl, time, urllib.request, http.cookiejar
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

def api(path, data=None, headers=None, timeout=60):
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
    return r.read().decode("utf-8", "replace")

csrf = json.loads(api("/api/csrf"))["csrf"]
out = {"ok": False, "steps": []}
d = None
try:
    opts = Options()
    opts.binary_location = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    for a in ["--headless=new", "--ignore-certificate-errors", "--disable-gpu", "--no-sandbox"]:
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    d = webdriver.Edge(options=opts)

    def step(name, ok, detail=""):
        out["steps"].append({"step": name, "ok": bool(ok), "detail": str(detail)[:700]})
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
      for (var i=0;i<sel.options.length;i++){ if(sel.options[i].value==='resume-ui-e2e'){sel.selectedIndex=i;sel.dispatchEvent(new Event('change'));break;} }
    """)
    step("session_selected", d.execute_script("return document.querySelector('#dgtf-agent-session').value") == "resume-ui-e2e")
    d.execute_script("document.querySelector('#dgtf-agent-resume').click()")
    WebDriverWait(d, 60).until(lambda x: ("3+3 等于 6" in x.find_element(By.ID, "runlog-body").text)
                               or ("运行失败" in x.find_element(By.ID, "runlog-body").text)
                               or ("错误" in x.find_element(By.ID, "runlog-body").text))
    text = d.find_element(By.ID, "runlog-body").text
    step("resume_final", "3+3 等于 6" in text, text[:1200])
    step("checkpoint_deleted", not (ROOT / "dgtf_memory/agent_console/checkpoints/resume-ui-e2e.json").is_file())
    d.save_screenshot(str(ROOT / "_audit_tmp" / "resume_ui_e2e.png"))
    out["ok"] = all(x["ok"] for x in out["steps"])
except Exception as exc:
    out["error"] = type(exc).__name__ + ": " + str(exc)
finally:
    if d is not None:
        try: d.quit()
        except Exception: pass
    try:
        api("/api/agent/config", {"backend": "dry", "permission": "workspace-write",
                                  "max_tokens": 80000, "max_steps": 8,
                                  "max_tool_steps": 6, "max_wall_seconds": 300},
            {"X-CSRF-Token": csrf})
    except Exception: pass
(ROOT / "_audit_tmp" / "resume_ui_e2e.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
