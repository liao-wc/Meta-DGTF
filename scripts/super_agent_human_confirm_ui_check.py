#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Headless E2E: human confirmation modal open -> check -> save -> API state, then reset."""
import json
import ssl
import time
import urllib.request
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()


def api_post(payload):
    req = urllib.request.Request(
        BASE + "/api/super_agent/human_confirmations?t=" + TOKEN,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def api_get():
    with urllib.request.urlopen(
            BASE + "/api/super_agent/human_confirmations?t=" + TOKEN,
            context=CTX, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}
    api_post({"items": {"key_rotation": {"done": False, "note": ""}}})
    opts = Options()
    opts.binary_location = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    for a in ("--headless=new", "--ignore-certificate-errors", "--disable-gpu",
              "--no-sandbox", "--window-size=1440,1100"):
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    d = webdriver.Edge(options=opts)
    try:
        d.get(BASE + "/?t=" + TOKEN)
        WebDriverWait(d, 30).until(EC.presence_of_element_located((By.ID, "drawer-btn")))
        d.find_element(By.ID, "drawer-btn").click()
        nav = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
            (By.CSS_SELECTOR, '.drawer-nav .nav-btn[data-sheet="view-agent"]')))
        nav.click()
        opener = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
            (By.ID, "sa-human-confirm-open")))
        WebDriverWait(d, 10).until(lambda x: x.execute_script(
            "return (document.querySelector('#sa-human-confirm-open')||{})"
            ".dataset.bound === '1'"))
        d.execute_script("arguments[0].scrollIntoView({block:'center'})", opener)
        opener.click()
        WebDriverWait(d, 10).until(
            lambda x: x.execute_script(
                "return document.querySelector('#sa-human-confirm-modal')"
                ".style.display") == "flex")
        box = d.find_element(By.ID, "sa-human-confirm-box")
        cb = WebDriverWait(d, 10).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "#sa-human-confirm-box input[data-hc-key]")))
        # 等待整轮渲染结束（统计文本更新且保存按钮出现），避免点击后被重绘覆盖。
        WebDriverWait(d, 10).until(lambda x: "已确认" in (
            x.find_element(By.ID, "sa-human-confirm-stats").text or ""))
        save = WebDriverWait(d, 10).until(
            EC.presence_of_element_located(
                (By.XPATH,
                 "//div[@id='sa-human-confirm-box']//button"
                 "[contains(text(),'保存')]")))
        d.execute_script("arguments[0].click()", cb)
        d.execute_script("arguments[0].click()", save)
        saved = False
        for _ in range(20):
            time.sleep(0.5)
            st = api_get()
            if (st.get("items") or {}).get("key_rotation", {}).get("done") is True:
                saved = True
                break
        out["checks"].append({"name": "ui.save_roundtrip", "ok": saved})
        out["ok"] = saved
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:200]
    finally:
        try:
            d.quit()
        except Exception:
            pass
        api_post({"items": {"key_rotation": {"done": False, "note": ""}}})
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
