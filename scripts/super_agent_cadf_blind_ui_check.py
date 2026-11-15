#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CADF human-blind review UI: headless open panel, vote once, verify stats."""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def api(path):
    req = urllib.request.Request(BASE + path + "?t=" + TOKEN)
    with urllib.request.urlopen(req, context=CTX, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})

    opts = Options()
    opts.binary_location = EDGE
    for a in ("--headless=new", "--ignore-certificate-errors",
              "--disable-gpu", "--no-sandbox", "--window-size=1440,1000"):
        opts.add_argument(a)
    opts.accept_insecure_certs = True
    d = webdriver.Edge(options=opts)
    try:
        votes_path = ROOT / "dgtf_memory" / "cadf_blind_votes.jsonl"
        try:
            before_lines = (votes_path.read_text(encoding="utf-8").splitlines()
                            if votes_path.is_file() else [])
        except Exception:
            before_lines = []
        before = api("/api/super_agent/cadf/blind/next").get("stats") or {}
        d.get(BASE + "/?t=" + TOKEN)
        WebDriverWait(d, 30).until(
            lambda x: x.find_elements(By.ID, "drawer-btn"))
        d.find_element(By.ID, "drawer-btn").click()
        WebDriverWait(d, 10).until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR,
                 '.drawer-nav .nav-btn[data-sheet="view-agent"]')))
        d.find_element(
            By.CSS_SELECTOR,
            '.drawer-nav .nav-btn[data-sheet="view-agent"]').click()
        WebDriverWait(d, 20).until(
            EC.visibility_of_element_located((By.ID, "sa-cadf-blind-box")))
        WebDriverWait(d, 20).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR,
                                        ".sa-cadf-opt button")))
        box = d.find_element(By.ID, "sa-cadf-blind-box")
        check("cadf_blind.ui_visible", box.is_displayed(), box.text[:160])
        q = box.find_element(By.CSS_SELECTOR, ".sa-cadf-q").text
        check("cadf_blind.question", bool(q), q[:160])
        btns = box.find_elements(By.CSS_SELECTOR, ".sa-cadf-opt button")
        check("cadf_blind.options", len(btns) == 2, len(btns))
        try:
            WebDriverWait(d, 10).until(
                lambda x: x.execute_script(
                    "return (typeof _cadfBlindCase !== 'undefined'"
                    " && _cadfBlindCase !== null)"))
        except Exception:
            pass
        _case = d.execute_script(
            "return (typeof _cadfBlindCase === 'undefined')"
            " ? 'undefined' : String(_cadfBlindCase)")
        d.execute_script(
            "window.__voteFetch=[];"
            "const _of=window.fetch;"
            "window.fetch=async function(...a){"
            "  const res=await _of.apply(this,a);"
            "  try{ if(String(a[0]).includes('/cadf/blind/vote'))"
            "    window.__voteFetch.push({body:String(a[1]&&a[1].body)}); }catch(e){}"
            "  return res;};")
        btns[0].click()
        # 投票是异步请求；高负载下 2s 可能还没落盘，轮询到 +1 或超时。
        after = {}
        for _ in range(30):
            time.sleep(0.5)
            after = api("/api/super_agent/cadf/blind/next").get("stats") or {}
            if int(after.get("votes") or 0) >= int(before.get("votes") or 0) + 1:
                break
        _box_after = ""
        try:
            _box_after = d.find_element(By.ID, "sa-cadf-blind-box").text[:200]
        except Exception:
            pass
        check("cadf_blind.vote_recorded",
              int(after.get("votes") or 0) == int(before.get("votes") or 0) + 1,
              {"before": before, "after": after, "case": _case,
               "box": _box_after,
               "fetch": d.execute_script(
                   "return (window.__voteFetch||[])")})
        # 自动化验收票不进入人工盲评统计。
        try:
            lines = (votes_path.read_text(encoding="utf-8").splitlines()
                     if votes_path.is_file() else [])
            if len(lines) > len(before_lines):
                votes_path.write_text(
                    "\n".join(lines[:len(before_lines)])
                    + ("\n" if before_lines else ""),
                    encoding="utf-8")
        except Exception:
            pass
        img = ROOT / "outputs" / "cadf_blind_ui.png"
        d.save_screenshot(str(img))
        check("cadf_blind.screenshot", img.is_file() and img.stat().st_size > 1000,
              {"path": str(img), "bytes": img.stat().st_size if img.is_file() else 0})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    finally:
        try:
            d.quit()
        except Exception:
            pass
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
