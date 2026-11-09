# -*- coding: utf-8 -*-
"""App persistent shell panel: open, send, read, close."""
import json, time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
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
    WebDriverWait(d, 10).until(lambda x: x.find_elements(By.ID, "dgtf-agent-shell-live"))
    d.execute_script("document.querySelector('#dgtf-agent-shell-live').click()")
    WebDriverWait(d, 15).until(lambda x: "已连接" in (x.execute_script(
        "return document.querySelector('#dgtf-shell-status').textContent") or ""))
    step("shell_open", True)
    inp = d.find_element(By.ID, "dgtf-shell-input")
    inp.send_keys("Write-Output ui-persistent-ok")
    d.execute_script("document.querySelector('#dgtf-shell-send').click()")
    WebDriverWait(d, 15).until(lambda x: "ui-persistent-ok" in (x.execute_script(
        "return document.querySelector('#dgtf-shell-out').textContent") or ""))
    step("shell_output", True, d.execute_script(
        "return document.querySelector('#dgtf-shell-out').textContent")[-300:])
    d.execute_script("document.querySelector('#dgtf-shell-close').click()")
    WebDriverWait(d, 10).until(lambda x: "已关闭" in (x.execute_script(
        "return document.querySelector('#dgtf-shell-status').textContent") or ""))
    step("shell_close", True)
    out["ok"] = True
except Exception as exc:  # noqa: BLE001
    out["error"] = "%s: %s" % (type(exc).__name__, exc)
finally:
    if d is not None:
        try: d.quit()
        except Exception: pass
(ROOT / "docs" / "agent_persistent_shell_ui_e2e_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False)[:3000])
raise SystemExit(0 if out["ok"] else 1)
