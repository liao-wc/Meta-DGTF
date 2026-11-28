# -*- coding: utf-8 -*-
"""浏览器自动化：Edge + Selenium 持久会话。

支持打开/导航/快照/点击/填表/按键/截图/JS/关闭。
所有动作由 action_governor 审计；交互动作要求完全权限。
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

_LOCK = threading.RLock()
_DRIVER = None
_EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
_DRIVER_BUNDLED = (Path(__file__).resolve().parents[2]
                   / "tools" / "edgedriver158" / "msedgedriver.exe")


def _headless_default() -> bool:
    return str(os.getenv("DGTF_BROWSER_HEADLESS", "1")).strip().lower() not in (
        "0", "false", "no", "off")


PROFILE_DIR = (Path(__file__).resolve().parents[2]
               / "dgtf_memory" / "browser_profile" / str(os.getpid()))


def _options(headless=False):
    from selenium.webdriver.edge.options import Options
    o = Options()
    if Path(_EDGE).is_file():
        o.binary_location = _EDGE
    try:
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    for a in ("--start-maximized", "--ignore-certificate-errors",
              "--no-first-run", "--disable-search-engine-choice-screen",
              "--remote-allow-origins=*",
              "--user-data-dir=" + str(PROFILE_DIR)):
        o.add_argument(a)
    if headless:
        for a in ("--headless=new", "--disable-gpu", "--window-size=1400,900"):
            o.add_argument(a)
    o.accept_insecure_certs = True
    return o


def _driver(headless=None):
    global _DRIVER
    with _LOCK:
        if _DRIVER is not None:
            try:
                _ = _DRIVER.current_url
                return _DRIVER
            except Exception:
                try:
                    _DRIVER.quit()
                except Exception:
                    pass
                _DRIVER = None
        from selenium import webdriver
        if headless is None:
            headless = _headless_default()
        _kw = {"options": _options(bool(headless))}
        try:
            if _DRIVER_BUNDLED.is_file():
                from selenium.webdriver.edge.service import Service
                _kw["service"] = Service(str(_DRIVER_BUNDLED))
        except Exception:  # noqa: BLE001
            pass
        _DRIVER = webdriver.Edge(**_kw)
        return _DRIVER


def _info(d, extra=None):
    out = {"ok": True, "title": "", "url": ""}
    try:
        out["title"] = str(d.title or "")[:300]
    except Exception:
        pass
    try:
        out["url"] = str(d.current_url or "")[:1000]
    except Exception:
        pass
    if extra:
        out.update(extra)
    return out


def open_browser(url: str = "", headless=None) -> dict:
    global _DRIVER
    if headless is None:
        headless = _headless_default()
    with _LOCK:
        if _DRIVER is None:
            from selenium import webdriver
            _kw = {"options": _options(bool(headless))}
            try:
                if _DRIVER_BUNDLED.is_file():
                    from selenium.webdriver.edge.service import Service
                    _kw["service"] = Service(str(_DRIVER_BUNDLED))
            except Exception:  # noqa: BLE001
                pass
            _DRIVER = webdriver.Edge(**_kw)
        d = _DRIVER
        if str(url or "").strip():
            d.get(str(url).strip())
            time.sleep(0.5)
        return _info(d, {"started": True})


def goto(url: str) -> dict:
    u = str(url or "").strip()
    if not u:
        return {"ok": False, "error": "url_required"}
    d = _driver()
    with _LOCK:
        d.get(u)
        time.sleep(0.5)
    return _info(d)


def snapshot(max_chars: int = 8000) -> dict:
    d = _driver()
    with _LOCK:
        info = _info(d)
        try:
            body = str(d.find_element("tag name", "body").text or "")
        except Exception:
            body = ""
        links = []
        try:
            for a in d.find_elements("tag name", "a")[:40]:
                try:
                    links.append({"text": str(a.text or "")[:120],
                                  "href": str(a.get_attribute("href") or "")[:500]})
                except Exception:
                    pass
        except Exception:
            pass
        inputs = []
        try:
            for e in d.find_elements("css selector", "input,textarea,select")[:40]:
                try:
                    inputs.append({
                        "tag": str(e.tag_name),
                        "type": str(e.get_attribute("type") or ""),
                        "name": str(e.get_attribute("name") or "")[:100],
                        "id": str(e.get_attribute("id") or "")[:100],
                        "placeholder": str(e.get_attribute("placeholder") or "")[:120],
                    })
                except Exception:
                    pass
        except Exception:
            pass
        buttons = []
        try:
            for e in d.find_elements("css selector",
                                     "button,input[type=submit],a[role=button]")[:30]:
                try:
                    buttons.append(str(e.text or e.get_attribute("value") or "")[:100])
                except Exception:
                    pass
        except Exception:
            pass
        info["text"] = body[:max(200, min(30000, int(max_chars or 8000)))]
        info["links"] = links
        info["inputs"] = inputs
        info["buttons"] = buttons
    return info


def click(selector: str = "", text: str = "") -> dict:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    d = _driver()
    el = None
    with _LOCK:
        if selector:
            try:
                el = WebDriverWait(d, 8).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
            except Exception:
                el = None
        if el is None and text:
            xp = ("//*[self::a or self::button or self::input or "
                  "@role='button'][contains(normalize-space(.), '%s')]"
                  % str(text).replace("'", "\""))
            try:
                el = WebDriverWait(d, 8).until(
                    EC.element_to_be_clickable((By.XPATH, xp)))
            except Exception:
                el = None
        if el is None:
            # 任意包含文本的元素
            xp = "//*[contains(normalize-space(.), '%s')]" % str(text).replace("'", "\"")
            try:
                el = d.find_element(By.XPATH, xp)
            except Exception:
                return {"ok": False, "error": "element_not_found",
                        "selector": selector, "text": text}
        try:
            d.execute_script("arguments[0].scrollIntoView({block:'center'})", el)
        except Exception:
            pass
        try:
            el.click()
        except Exception:
            try:
                d.execute_script("arguments[0].click()", el)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": "%s: %s" % (
                    type(exc).__name__, str(exc)[:200])}
        time.sleep(0.8)
    return _info(d, {"clicked": str(text or selector)[:120]})


def fill(selector: str, text: str) -> dict:
    from selenium.webdriver.common.by import By
    if not selector:
        return {"ok": False, "error": "selector_required"}
    d = _driver()
    with _LOCK:
        try:
            el = d.find_element(By.CSS_SELECTOR, selector)
            el.clear()
            el.send_keys(str(text or ""))
            return _info(d, {"filled": selector, "chars": len(str(text or ""))})
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}


def press(key: str) -> dict:
    from selenium.webdriver.common.keys import Keys
    d = _driver()
    mapping = {"enter": Keys.ENTER, "tab": Keys.TAB,
               "escape": Keys.ESCAPE, "esc": Keys.ESCAPE,
               "backspace": Keys.BACKSPACE, "space": " "}
    k = mapping.get(str(key or "").strip().lower(), str(key or ""))
    with _LOCK:
        try:
            d.switch_to.active_element.send_keys(k)
            time.sleep(0.3)
            return _info(d, {"pressed": str(key)})
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}


def screenshot(path: str = "") -> dict:
    d = _driver()
    p = Path(path).expanduser() if path else (
        Path("dgtf_memory/desktop") / ("browser_%s.png" % time.strftime("%Y%m%d_%H%M%S")))
    if not p.is_absolute():
        p = Path(__file__).resolve().parents[2] / p
    p.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        d.save_screenshot(str(p))
    return {"ok": True, "path": str(p), "bytes": p.stat().st_size,
            "url": str(getattr(d, "current_url", "") or "")}


def eval_js(js: str) -> dict:
    d = _driver()
    if not str(js or "").strip():
        return {"ok": False, "error": "js_required"}
    with _LOCK:
        try:
            v = d.execute_script(str(js))
            import json as _json
            try:
                _json.dumps(v)
                out = v
            except Exception:
                out = str(v)[:4000]
            return {"ok": True, "result": out}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}


def close() -> dict:
    global _DRIVER
    with _LOCK:
        if _DRIVER is None:
            return {"ok": True, "closed": False, "note": "no browser"}
        try:
            _DRIVER.quit()
        except Exception:
            pass
        _DRIVER = None
    return {"ok": True, "closed": True}


def status() -> dict:
    with _LOCK:
        if _DRIVER is None:
            return {"ok": True, "open": False}
        try:
            return {"ok": True, "open": True, "title": str(_DRIVER.title),
                    "url": str(_DRIVER.current_url)}
        except Exception:
            return {"ok": True, "open": False}


__all__ = ["open_browser", "goto", "snapshot", "click", "fill", "press",
           "screenshot", "eval_js", "close", "status"]
