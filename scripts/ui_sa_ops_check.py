# -*- coding: utf-8 -*-
"""真实浏览器：SA 对话打开多个 App 页面（全覆盖抽样）。"""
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
CASES = [
    ("打开备份恢复", "view-backup"),
    ("打开联网检索库", "view-web"),
    ("打开外部投递", "view-outbox"),
]


def _driver():
    opts = Options()
    if Path(EDGE).is_file():
        opts.binary_location = EDGE
    for a in ("--headless=new", "--ignore-certificate-errors", "--disable-gpu",
              "--no-sandbox", "--start-maximized"):
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    return webdriver.Edge(options=opts)


def main() -> int:
    out = {"schema": "dgtf.sa.view_coverage.v1", "ok": False, "cases": []}
    for task, target in CASES:
        d = _driver()
        ok, err = False, ""
        try:
            d.get("https://127.0.0.1:8765/?t=" + TOKEN)
            WebDriverWait(d, 20).until(EC.presence_of_element_located((By.ID, "question")))
            d.execute_script("document.querySelector('#pill-dgtf-agent').click()")
            time.sleep(0.4)
            d.execute_script(
                "var q=document.querySelector('#question');"
                "q.value=arguments[0];"
                "q.dispatchEvent(new Event('input',{bubbles:true}))", task)
            d.execute_script("startRun()")
            try:
                WebDriverWait(d, 25).until(lambda x: x.execute_script(
                    "return !!(document.querySelector(arguments[0]) && "
                    "document.querySelector(arguments[0]).classList.contains('active'))",
                    "#" + target))
                ok = True
            except Exception as exc:  # noqa: BLE001
                try:
                    if d.switch_to.alert:
                        err = "alert:" + d.switch_to.alert.text[:160]
                        d.switch_to.alert.accept()
                except Exception:
                    err = type(exc).__name__ + ": " + str(exc)[:200]
        except Exception as exc:  # noqa: BLE001
            err = type(exc).__name__ + ": " + str(exc)[:300]
        finally:
            out["cases"].append({"task": task, "target": target,
                                 "ok": ok, "error": err})
            try:
                d.quit()
            except Exception:
                pass
    d = _driver()
    ok, err = False, ""
    try:
        d.get("https://127.0.0.1:8765/?t=" + TOKEN)
        WebDriverWait(d, 20).until(EC.presence_of_element_located((By.ID, "question")))
        d.execute_script("document.querySelector('#pill-dgtf-agent').click()")
        time.sleep(0.4)
        d.execute_script(
            "var q=document.querySelector('#question');q.value=arguments[0];"
            "q.dispatchEvent(new Event('input',{bubbles:true}))", "查看备份列表")
        d.execute_script("startRun()")
        WebDriverWait(d, 25).until(lambda x: "App 操作完成" in (
            x.execute_script("var e=document.querySelector('#sa-unified-status');"
                             "return e ? e.textContent : ''") or ""))
        ok = True
    except Exception as exc:  # noqa: BLE001
        err = type(exc).__name__ + ": " + str(exc)[:250]
    finally:
        out["cases"].append({"task": "查看备份列表", "target": "app_operation",
                             "ok": ok, "error": err})
        try:
            d.quit()
        except Exception:
            pass
    out["ok"] = all(c["ok"] for c in out["cases"])
    (ROOT / "docs" / "ui_sa_ops_latest.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=True))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
