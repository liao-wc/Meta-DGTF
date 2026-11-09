# -*- coding: utf-8 -*-
"""App UI natural-language schedule: prompt -> 每5分钟 -> schedule interval 300."""
import json, ssl, urllib.request, http.cookiejar
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
ctx = ssl._create_unverified_context()
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar),
                                 urllib.request.HTTPSHandler(context=ctx))
def api(path, data=None):
    b = json.dumps(data).encode() if data is not None else None
    h = {"Content-Type": "application/json"} if b is not None else {}
    req = urllib.request.Request("https://127.0.0.1:8765" + path + "?t=" + TOK,
                                 data=b, headers=h, method="POST" if b else "GET")
    return json.loads(op.open(req, timeout=30).read().decode())
csrf = api("/api/csrf")["csrf"]
out = {"ok": False, "steps": []}
d = None
try:
    opts = Options()
    if Path(EDGE).is_file():
        opts.binary_location = EDGE
    for a in ["--headless=new", "--ignore-certificate-errors", "--disable-gpu", "--no-sandbox"]:
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    d = webdriver.Edge(options=opts)
    def step(name, ok, detail=""):
        out["steps"].append({"step": name, "ok": bool(ok), "detail": str(detail)[:400]})
        if not ok:
            raise AssertionError(name + ": " + str(detail))
    d.get("https://127.0.0.1:8765/?t=" + TOK + "&e2e=1")
    WebDriverWait(d, 25).until(lambda x: x.find_elements(By.ID, "pill-dgtf-agent"))
    d.execute_script("openSheet('view-agent')")
    WebDriverWait(d, 15).until(lambda x: x.find_elements(By.ID, "view-agent"))
    d.execute_script("document.querySelector('#dgtf-agent-config-btn').click()")
    WebDriverWait(d, 10).until(lambda x: x.find_elements(By.ID, "dgtf-agent-schedules"))
    d.execute_script("document.querySelector('#dgtf-agent-schedules').click()")
    a1 = WebDriverWait(d, 10).until(EC.alert_is_present())
    a1.send_keys("自然语言测试")
    a1.accept()
    a2 = WebDriverWait(d, 10).until(EC.alert_is_present())
    a2.send_keys("每5分钟")
    a2.accept()
    a3 = WebDriverWait(d, 10).until(EC.alert_is_present())
    a3.dismiss()
    rows = api("/api/agent/schedules")["schedules"]
    target = [x for x in rows if x.get("task") == "自然语言测试"]
    step("schedule_created", bool(target), rows)
    step("interval_300", target and int(target[0].get("interval_seconds") or 0) == 300,
         target[0] if target else {})
    for x in target:
        op.open(urllib.request.Request(
            "https://127.0.0.1:8765/api/agent/schedules/delete?t=" + TOK,
            data=json.dumps({"id": x["id"]}).encode(),
            headers={"Content-Type": "application/json", "X-CSRF-Token": csrf},
            method="POST"), timeout=30).read()
    out["ok"] = True
except Exception as exc:  # noqa: BLE001
    out["error"] = "%s: %s" % (type(exc).__name__, exc)
finally:
    if d is not None:
        try: d.quit()
        except Exception: pass
(ROOT / "docs" / "agent_schedule_nl_e2e_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False)[:3000])
raise SystemExit(0 if out["ok"] else 1)
