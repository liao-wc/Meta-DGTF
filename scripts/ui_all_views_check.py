# -*- coding: utf-8 -*-
"""真实浏览器：逐个打开 15 个真实 sheet-page。"""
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

from dgtf_engine.sa.arch import app_ops

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
EDGE = os.environ.get("DGTF_EDGE") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def main() -> int:
    opts = Options()
    if Path(EDGE).is_file():
        opts.binary_location = EDGE
    for a in ("--headless=new", "--ignore-certificate-errors", "--disable-gpu",
              "--no-sandbox"):
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    d = webdriver.Edge(options=opts)
    rows = []
    try:
        d.get("https://127.0.0.1:8765/?t=" + TOKEN)
        WebDriverWait(d, 20).until(EC.presence_of_element_located((By.ID, "question")))
        for vid in sorted(app_ops.VIEWS):
            # 用 view_action 的 target：没有独立页面的视图（如 dash-history 的
            # 「最近跑过」）会路由到承载它内容的页面（读数台），按 vid 直查会永远红。
            try:
                target = app_ops.view_action(vid).get("target") or vid
            except Exception:  # noqa: BLE001
                target = vid
            d.execute_script("openSheet(arguments[0])", target)
            time.sleep(0.25)
            ok = bool(d.execute_script(
                "var e=document.querySelector(arguments[0]);"
                "return !!(e && e.classList.contains('active'))", "#" + target))
            rows.append({"view": vid, "ok": ok, "target": target})
    finally:
        d.quit()
    out = {"schema": "dgtf.app_ui.views.v1", "ok": all(r["ok"] for r in rows),
           "views": rows, "count": len(rows),
           "pass": sum(1 for r in rows if r["ok"])}
    (ROOT / "docs" / "ui_all_views_latest.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "pass": out["pass"], "count": out["count"]}))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
