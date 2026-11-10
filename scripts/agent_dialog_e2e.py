# -*- coding: utf-8 -*-
"""DGTF-Agent 对话框内集成 E2E（Edge headless，可复跑）。

验证：
- 输入框旁 DGTF-Agent 按钮
- 结果写入 App 对话展开页 #runlog-body
- Agent 面板 DGTF-Agent 配置按钮/配置框
- 不存在独立控制台入口

默认把证据写到 _audit_tmp/；--write-docs 才写 docs/。
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
EDGE = os.environ.get("DGTF_EDGE") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://127.0.0.1:8765")
    ap.add_argument("--token", default="")
    ap.add_argument("--token-file", default="")
    ap.add_argument("--write-docs", action="store_true")
    args = ap.parse_args()
    token = args.token.strip()
    if not token:
        tf = Path(args.token_file) if args.token_file else ROOT / "dgtf_memory" / ".access_token"
        token = tf.read_text(encoding="utf-8").strip()
    outdir = ROOT / ("docs" if args.write_docs else "_audit_tmp")
    outdir.mkdir(parents=True, exist_ok=True)
    opts = Options()
    if Path(EDGE).is_file():
        opts.binary_location = EDGE
    for a in ["--headless=new", "--ignore-certificate-errors", "--disable-gpu", "--no-sandbox"]:
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    out = {"ok": False, "steps": []}
    d = None
    try:
        d = webdriver.Edge(options=opts)

        def step(name, ok, detail=""):
            out["steps"].append({"step": name, "ok": bool(ok), "detail": str(detail)[:500]})
            if not ok:
                raise AssertionError(name + ": " + str(detail))

        d.get(args.base.rstrip("/") + "/?t=" + token + "&e2e=1")
        WebDriverWait(d, 25).until(EC.presence_of_element_located((By.ID, "pill-dgtf-agent")))
        step("composer_button", True, d.title)
        step("panel_config_button", bool(d.find_elements(By.ID, "dgtf-agent-config-btn")))
        step("no_separate_console", not d.find_elements(By.ID, "agent-team-open"))
        # 交互顺序：先点按钮选中，再输入问题，再发送运行
        d.execute_script("document.querySelector('#pill-dgtf-agent').click()")
        selected = d.execute_script(
            "return document.querySelector('#pill-dgtf-agent').classList.contains('on')")
        step("mode_selected", selected)
        q = d.find_element(By.ID, "question")
        q.clear()
        q.send_keys("1+1等于几？")
        d.execute_script("document.querySelector('#run-btn').click()")
        WebDriverWait(d, 60).until(lambda x: ("最终答案" in x.find_element(By.ID, "runlog-body").text)
                                   or ("自主 Agent 失败" in x.find_element(By.ID, "runlog-body").text))
        time.sleep(2)
        collapsed = d.execute_script(
            "return Array.from(document.querySelectorAll('.sa-process-details')).every(x => !x.open)")
        step("process_collapsed", collapsed)
        d.execute_script(
            "document.querySelectorAll('.sa-process-details').forEach(x => { x.open = true; })")
        time.sleep(0.3)
        text = d.find_element(By.ID, "runlog-body").text
        step("dialog_output", (("阶段 0" in text) or ("阶段 layer:0" in text)) and ("最终答案" in text or "dry Super Agent" in text),
             text[:900])
        step("tool_event_visible", ("list_files" in text) or ("read_file" in text), text[:500])
        on = d.execute_script("return document.querySelector('#pill-dgtf-agent').classList.contains('on')")
        step("mode_persistent", on)
        d.execute_script("openSheet('view-agent')")
        WebDriverWait(d, 15).until(EC.visibility_of_element_located((By.ID, "view-agent")))
        collapsed = d.execute_script(
            "return getComputedStyle(document.querySelector('#view-agent-config')).display === 'none'")
        step("config_page_collapsed", collapsed)
        d.execute_script("document.querySelector('#dgtf-agent-config-btn').click()")
        WebDriverWait(d, 10).until(EC.visibility_of_element_located((By.ID, "dgtf-agent-config-box")))
        step("config_page", True)
        shot = ("agent_dialog_e2e_20261109.png" if args.write_docs
                else "agent_dialog_e2e.png")
        d.save_screenshot(str(outdir / shot))
        out["ok"] = all(s["ok"] for s in out["steps"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, exc)
    finally:
        if d is not None:
            try:
                d.quit()
            except Exception:  # noqa: BLE001
                pass
    (outdir / "agent_dialog_e2e_latest.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())