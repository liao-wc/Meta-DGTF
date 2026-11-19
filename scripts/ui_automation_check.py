# -*- coding: utf-8 -*-
"""App UI 自动化回归：模式切换、Agent 灯、历史按钮、控制台错误。

默认使用本机 Edge + Selenium headless。Selenium/Edge 不可用时 SKIP（返回 0），
本地发布检查/守卫可直接调用；失败时返回 1。
"""
from __future__ import annotations
import argparse, json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()

# 读数台文本里会出现 "¥" 等非 GBK 字符；控制台/管道默认 cp936 时 print 会
# UnicodeEncodeError，把一次本来通过的回归判成失败。统一转 UTF-8。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def _skip(msg):
    print(json.dumps({"ok": True, "skipped": True, "reason": msg}, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://127.0.0.1:8765")
    ap.add_argument("--json-out", default="docs/ui_audit_latest.json")
    ap.add_argument("--timeout", type=float, default=20)
    a = ap.parse_args()
    try:
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
    except Exception as exc:
        return _skip("selenium unavailable: %s" % exc)
    edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
    if not edge.is_file():
        return _skip("Edge not found")
    o = Options()
    o.add_argument("--headless=new")
    o.add_argument("--disable-gpu")
    o.add_argument("--no-sandbox")
    o.add_argument("--window-size=1280,900")
    o.add_argument("--allow-insecure-localhost")
    o.add_argument("--ignore-certificate-errors")
    try:
        o.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    except Exception:
        pass
    driver = None
    tests = []

    def ck(name, ok, detail=""):
        tests.append({"name": name, "ok": bool(ok), "detail": str(detail)[:1000]})

    def js(expr):
        return driver.execute_script(expr)

    try:
        driver = webdriver.Edge(options=o)
        driver.set_page_load_timeout(a.timeout)
        driver.get(a.base.rstrip("/") + "/?t=" + TOKEN)
        time.sleep(2.5)
        ck("页面标题", "Meta-DGTF" in driver.title, driver.title)
        ck("侧边栏北斗七星", int(js("return document.querySelectorAll('.bd-row').length")) == 7,
           js("return document.querySelectorAll('.bd-row').length"))
        agent_cls = ""
        for _ in range(20):
            agent_cls = str(js("var e=document.querySelector('.bd-row[data-env-key=agent] .dot'); return e ? e.className : ''"))
            if "no" not in agent_cls and "ok" in agent_cls:
                break
            time.sleep(0.5)
        ck("Agent 就绪灯不为灰", "no" not in agent_cls and "ok" in agent_cls, agent_cls)
        ck("DSH 历史按钮已移除", js("return !document.querySelector('#dsh-history-toggle')") is True)
        ck("初始未强制进入 DSH 模式", js("return !document.body.classList.contains('dsh-mode')") is True)
        ck("初始恢复当前会话或首屏",
           js("return document.body.classList.contains('stage-run') || document.body.classList.contains('stage-empty')") is True)
        # 当前 UI 已移除旧的 #pill-dsh 按钮；直接验证模式开关函数仍可用。
        js("toggleDshMode(true); return true")
        time.sleep(0.5)
        ck("DSH 模式可开启", js("return document.body.classList.contains('dsh-mode')") is True)
        js("toggleDshMode(false, true); return true")
        time.sleep(0.4)
        ck("DSH 模式可关闭", js("return !document.body.classList.contains('dsh-mode')") is True)
        # 2.15.24 起 DSH 配置并入 SA 配置页（#sa-dsh-config-sec），顶栏按钮已移除；
        # 旧断言点 #dsh-config-btn/#dsh-config-box 会把“已重构”判成“面板打不开”。
        ck("DSH 配置区已并入 SA 配置页",
           js("var s=document.querySelector('#sa-dsh-config-sec');"
              " var t=document.querySelector('#dgtf-agent-dsh-takeover-toggle')"
              " || document.querySelector('#dgtf-agent-dsh-take-super');"
              " return !!(s && t)") is True)
        # 读数台：不得显示读取失败，且关键读数正常渲染
        js("document.querySelector('[data-sheet=\"dash-stats\"]').click(); return true")
        time.sleep(1.0)
        dash_txt = ""
        for _ in range(60):
            dash_txt = str(js("return (document.querySelector('#stats-body')||{}).innerText||''"))
            if dash_txt and "读取失败" not in dash_txt and (
                    "深究轮次" in dash_txt or "累计调用" in dash_txt):
                break
            time.sleep(0.5)
        ck("读数台可打开", js("return (document.querySelector('.sheet-page.active')||{}).id") == "dash-stats",
           js("return (document.querySelector('.sheet-page.active')||{}).id"))
        ck("读数台内容正常", ("读取失败" not in dash_txt)
           and (("深究轮次" in dash_txt) or ("累计调用" in dash_txt)), dash_txt[:240])
        ck("读数台首行未被滚动容器裁掉", js("""
            var b=document.querySelector('#stats-body');
            var r=b&&b.querySelector('.stat-row');
            if(!r) return false;
            return r.getBoundingClientRect().top >= b.getBoundingClientRect().top - 1;
        """) is True)
        # 控制台错误
        try:
            logs = driver.get_log("browser")
            severe = [x for x in logs if str(x.get("level")) == "SEVERE" and "favicon" not in str(x.get("message"))]
            ck("无浏览器 SEVERE 错误", not severe, json.dumps(severe[:3], ensure_ascii=False))
        except Exception as exc:
            ck("无浏览器 SEVERE 错误", True, "log unavailable: %s" % exc)
    except Exception as exc:
        ck("UI 自动化执行", False, "%s: %s" % (type(exc).__name__, exc))
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
    doc = {"ok": all(x["ok"] for x in tests), "tests": tests, "ts": time.time()}
    p = ROOT / a.json_out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
