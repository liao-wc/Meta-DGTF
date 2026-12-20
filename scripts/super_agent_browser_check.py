#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Real-browser regression for Super Agent first-screen flow (Selenium + Edge)."""
import json
import sys
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
SHOT = ROOT / "outputs" / "super_agent_browser_check.png"


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    opts = Options()
    for arg in ("--headless=new", "--ignore-certificate-errors",
                "--window-size=1440,900", "--disable-gpu", "--no-sandbox"):
        opts.add_argument(arg)
    driver = None
    try:
        driver = webdriver.Edge(options=opts)
        driver.set_page_load_timeout(60)
        driver.get(BASE + "/?t=" + TOKEN)
        wait = WebDriverWait(driver, 45)
        wait.until(EC.presence_of_element_located((By.ID, "pill-dgtf-agent")))
        wait.until(EC.presence_of_element_located((By.ID, "question")))
        check("page.loaded", "Meta-DGTF" in (driver.title or ""),
              driver.title)

        # 1b) Unsent composer draft survives a page reload.
        driver.execute_script(
            "localStorage.setItem('dgtf_question_draft','草稿恢复验收')")
        driver.refresh()
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.ID, "question")))
        draft_val = driver.find_element(By.ID, "question").get_attribute("value")
        check("draft.restored", draft_val == "草稿恢复验收",
              {"value": draft_val})
        driver.execute_script(
            "localStorage.removeItem('dgtf_question_draft');"
            "var q=document.getElementById('question');"
            "q.value='';q.dispatchEvent(new Event('input'));")

        # 1) Click Super Agent should only select mode, not switch view.
        driver.execute_script(
            "document.getElementById('pill-dgtf-agent').click();")
        time.sleep(0.8)
        stage_empty = driver.execute_script(
            "return document.body.classList.contains('stage-empty');")
        welcome_visible = driver.execute_script(
            "var w=document.getElementById('welcome');"
            "return !!w && getComputedStyle(w).display !== 'none';")
        existing_turns = driver.find_elements(
            By.CSS_SELECTOR, ".sa-home-turn")
        existing_visible = any(t.is_displayed() for t in existing_turns)
        no_switch = (stage_empty and welcome_visible) or existing_visible
        check("click.super_agent_no_switch", no_switch,
              {"stage_empty": stage_empty, "welcome_visible": welcome_visible,
               "existing_turns": len(existing_turns),
               "existing_visible": existing_visible})
        try:
            nav = driver.find_elements(By.CSS_SELECTOR,
                                       ".drawer-nav .nav-btn")[0]
            check("sidebar.super_agent_sheet",
                  nav.get_attribute("data-sheet") == "view-agent",
                  nav.get_attribute("data-sheet"))
            _label = driver.execute_script(
                "return document.querySelector('.drawer-nav .nav-btn .nb-name')"
                ".textContent.trim()")
            check("sidebar.super_agent_label", _label == "Super Agent", _label)
            _hh = driver.execute_script(
                "var h=document.querySelector('#drawer .drawer-head');"
                "return h ? h.getBoundingClientRect().height : -1")
            _fh = driver.execute_script(
                "var f=document.querySelector('#drawer .drawer-foot');"
                "return f ? f.getBoundingClientRect().height : -1")
            check("sidebar.compact_head_footer",
                  _hh > 0 and _hh <= 46 and _fh > 0 and _fh <= 48,
                  {"head_h": _hh, "foot_h": _fh})
        except Exception as exc:  # noqa: BLE001
            check("sidebar.super_agent_sheet", False, str(exc)[:120])

        def send(text):
            q = driver.find_element(By.ID, "question")
            q.clear()
            q.send_keys(text)
            driver.execute_script("document.getElementById('run-btn').click();")
            try:
                WebDriverWait(driver, 3).until(EC.alert_is_present())
                driver.switch_to.alert.accept()
            except Exception:
                pass

        # 2) First message expands unified view and renders output.
        # ★ 2026-12-21：统一首页把回复渲染在 .sa-home-turn / .sa-main-reply 里，
        #   旧 runlog 头部在首页视图隐藏；等待真实回复文本非空再断言，避免竞态假红。
        send("你好")
        wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, ".sa-home-turn")))
        def _body_tc(d):
            return str(d.execute_script(
                "return (document.getElementById('runlog-body')||{}).textContent||''"))
        WebDriverWait(driver, 120).until(lambda d: len(d.find_elements(
            By.CSS_SELECTOR, ".sa-main-reply")) >= 1
            and "你好" in _body_tc(d))
        body_text = _body_tc(driver)
        check("turn1.output", ("你好" in body_text) and ("等待执行过程" not in body_text),
              body_text[:300])
        _rl_ok = bool(driver.execute_script(
            "var rl=document.getElementById('runlog'); if(!rl) return false;"
            "var r=rl.getBoundingClientRect();"
            "return !rl.classList.contains('hidden') && r.width>0 && r.height>0;"))
        check("header.visible", _rl_ok, {"runlog_visible": _rl_ok})
        try:
            WebDriverWait(driver, 15).until(
                lambda d: "GitHub" in str(d.execute_script(
                    "var e=document.getElementById('sa-ext-status');"
                    "return e ? (e.textContent||'') : '';")))
            gov_text = str(driver.execute_script(
                "var e=document.getElementById('sa-ext-status');"
                "return e ? (e.textContent||'') : '';"))
            check("ext.status.visible",
                  "GitHub" in gov_text and "经验" in gov_text, gov_text)
        except Exception:
            _gov = str(driver.execute_script(
                "var e=document.getElementById('sa-ext-status');"
                "return e ? (e.textContent||'') : '';"))
            check("ext.status.visible", False, _gov)
        check("content.no_runtime_group", "运行输出" not in body_text,
              body_text[:300])
        if str(__import__("os").getenv("DGTF_UI_ONE_TURN", "")).lower() in (
                "1", "true", "yes", "on"):
            SHOT.parent.mkdir(parents=True, exist_ok=True)
            driver.save_screenshot(str(SHOT))
            check("screenshot.saved", SHOT.is_file(),
                  {"path": str(SHOT), "bytes": SHOT.stat().st_size if SHOT.is_file() else 0})
            out["ok"] = all(c["ok"] for c in out["checks"])
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0 if out["ok"] else 1

        # 3) Second message should preserve the first turn.
        send("你好")
        WebDriverWait(driver, 180).until(lambda d: len(d.find_elements(
            By.CSS_SELECTOR, ".sa-home-turn")) >= 2)
        WebDriverWait(driver, 180).until(lambda d: len(d.find_elements(
            By.CSS_SELECTOR, ".sa-main-reply")) >= 2)
        body_text2 = str(driver.execute_script(
            "return (document.getElementById('runlog-body')||{}).textContent||''"))
        turns = len(driver.find_elements(By.CSS_SELECTOR, ".sa-home-turn"))
        replies = len(driver.find_elements(By.CSS_SELECTOR, ".sa-main-reply"))
        check("turn2.preserved", turns >= 2 and replies >= 2,
              {"turns": turns, "replies": replies})
        check("turn2.no_waiting", "等待执行过程" not in body_text2,
              body_text2[:300])

        SHOT.parent.mkdir(parents=True, exist_ok=True)
        driver.save_screenshot(str(SHOT))
        check("screenshot.saved", SHOT.is_file(),
              {"path": str(SHOT),
               "bytes": SHOT.stat().st_size if SHOT.is_file() else 0})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:500]
        if driver is not None:
            try:
                SHOT.parent.mkdir(parents=True, exist_ok=True)
                driver.save_screenshot(str(SHOT))
            except Exception:
                pass
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
