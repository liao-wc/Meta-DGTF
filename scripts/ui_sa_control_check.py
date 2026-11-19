# -*- coding: utf-8 -*-
"""真实浏览器验证：SA 对话里说「打开SA面板」会执行 app_action 打开面板。"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
EDGE = os.environ.get("DGTF_EDGE") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def main() -> int:
    opts = Options()
    if Path(EDGE).is_file():
        opts.binary_location = EDGE
    for a in ("--headless=new", "--ignore-certificate-errors", "--disable-gpu",
              "--no-sandbox", "--start-maximized"):
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    d = webdriver.Edge(options=opts)
    out = {"schema": "dgtf.sa.chat_control.v1", "ok": False, "steps": []}
    try:
        d.get("https://127.0.0.1:8765/?t=" + TOKEN)
        WebDriverWait(d, 20).until(EC.presence_of_element_located((By.ID, "question")))
        d.execute_script("openSheet('view-chat')")
        time.sleep(1)
        d.execute_script("document.querySelector('#pill-dgtf-agent').click()")
        time.sleep(0.8)
        d.execute_script(
            "var q=document.querySelector('#question');"
            "q.value='打开SA面板';"
            "q.dispatchEvent(new Event('input',{bubbles:true}))")
        d.execute_script("startRun()")
        WebDriverWait(d, 25).until(lambda x: x.execute_script(
            "return !!(document.querySelector('#view-agent') && "
            "document.querySelector('#view-agent').classList.contains('active'))"))
        out["steps"].append({"step": "sa_panel_opened", "ok": True})
        out["ok"] = True
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:500]
    finally:
        try:
            d.save_screenshot(str(ROOT / "docs" / "ui_sa_control_latest.png"))
        except Exception:
            pass
        try:
            d.quit()
        except Exception:
            pass
    (ROOT / "docs" / "ui_sa_control_latest.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
