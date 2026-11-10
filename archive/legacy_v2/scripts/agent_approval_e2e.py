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

def req(path, data=None, headers=None, timeout=30):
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
req("/api/agent/config", {"backend": "v2", "permission": "approval",
                           "max_steps": 8, "max_tokens": 25000,
                           "max_wall_seconds": 180},
    {"X-CSRF-Token": csrf})
target = ROOT / "_audit_tmp" / "approval_ui_e2e.txt"
try: target.unlink()
except Exception: pass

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
        out["steps"].append({"step": name, "ok": bool(ok), "detail": str(detail)[:600]})
        if not ok:
            raise AssertionError(name + ": " + str(detail))

    d.get(BASE + "/?t=" + TOK + "&e2e=1")
    WebDriverWait(d, 25).until(EC.presence_of_element_located((By.ID, "pill-dgtf-agent")))
    d.execute_script("document.querySelector('#pill-dgtf-agent').click()")
    q = d.find_element(By.ID, "question")
    q.clear()
    q.send_keys("在工作区 _audit_tmp 创建 approval_ui_e2e.txt，内容写 approved，然后读取确认。")
    d.execute_script("document.querySelector('#run-btn').click()")
    WebDriverWait(d, 90).until(lambda x: ("阶段 0" in x.find_element(By.ID, "runlog-body").text)
                               or ("失败" in x.find_element(By.ID, "runlog-body").text))
    step("super_agent_started", True, d.find_element(By.ID, "runlog-body").text[:400])
    approvals = 0
    deadline = time.time() + 120
    while time.time() < deadline:
        if ("最终答案" in d.find_element(By.ID, "runlog-body").text
                or "运行失败" in d.find_element(By.ID, "runlog-body").text):
            break
        btns = d.find_elements(By.XPATH, "//button[normalize-space()='批准']")
        if btns:
            d.execute_script("arguments[0].click()", btns[0])
            approvals += 1
            time.sleep(1.5)
            continue
        time.sleep(1)
    text = d.find_element(By.ID, "runlog-body").text
    step("approval_buttons", approvals > 0, "approvals=" + str(approvals))
    step("dialog_final", ("最终答案" in text) or ("approved" in text.lower()), text[:1200])
    step("file_created", target.is_file() and "approved" in target.read_text(encoding="utf-8", errors="replace"))
    d.save_screenshot(str(ROOT / "_audit_tmp" / "approval_ui_e2e.png"))
    out["ok"] = all(x["ok"] for x in out["steps"])
except Exception as exc:
    out["error"] = type(exc).__name__ + ": " + str(exc)
finally:
    if d is not None:
        try: d.quit()
        except Exception: pass
    try:
        req("/api/agent/config", {"backend": "dry", "permission": "workspace-write",
                                   "max_steps": 8, "max_tokens": 80000,
                                   "max_wall_seconds": 300},
            {"X-CSRF-Token": csrf})
    except Exception: pass
(ROOT / "_audit_tmp" / "approval_ui_e2e.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
