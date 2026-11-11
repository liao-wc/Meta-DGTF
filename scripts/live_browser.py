# -*- coding: utf-8 -*-
"""Client for the fixed visible App browser (port 9223)."""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:9223"


def call(path, data=None, timeout=60):
    body = json.dumps(data or {}, ensure_ascii=False).encode("utf-8")
    last = None
    for _ in range(6):
        req = urllib.request.Request(BASE + path, data=body,
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code >= 500:
                time.sleep(1)
                continue
            raise
        except Exception as exc:
            last = exc
            time.sleep(1)
    if last is not None:
        raise last
    raise RuntimeError("browser_call_failed")


def status():
    try:
        with urllib.request.urlopen(BASE + "/status", timeout=10) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def exec_js(script):
    return call("/exec", {"script": script})


def type_text(selector, text):
    return call("/type", {"selector": selector, "text": text})


def click(selector):
    return call("/click", {"selector": selector})


def screenshot(path=""):
    return call("/screenshot", {"path": path})


def return_first_screen():
    """Reload the App and land on the first screen; never leave a test view open."""
    exec_js("location.href=location.protocol+'//'+location.host"
            "+location.pathname+location.search;")
    time.sleep(5)
    r = exec_js("return !!document.querySelector('#question');")
    return bool(r.get("result"))


def navigate(url):
    return call("/navigate", {"url": url})


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(json.dumps(status(), ensure_ascii=False))
    elif cmd == "screenshot":
        print(json.dumps(screenshot(sys.argv[2] if len(sys.argv) > 2 else ""),
                         ensure_ascii=False))
    elif cmd == "click":
        print(json.dumps(click(sys.argv[2]), ensure_ascii=False))
    elif cmd == "exec":
        print(json.dumps(exec_js(sys.argv[2]), ensure_ascii=False))
    else:
        print(json.dumps({"ok": False, "error": "unknown"}))
