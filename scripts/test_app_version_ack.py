# -*- coding: utf-8 -*-
"""App 版本确认（version ack）：build_stamp + localStorage 防按钮重复出现。

注：旧版有一条 "btn.title not in app.js" 的实现细节断言，已随 UI 演进失效
（app.js 现在多个无关按钮合法使用 btn.title）；这里改为验证 ack 机制本身。
"""
from pathlib import Path

ROOT = Path(".").resolve()
checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if detail and not cond else ""))


def main() -> int:
    js = (ROOT / "dgtf_app/static/app.js").read_text(encoding="utf-8")
    srv = (ROOT / "dgtf_app/server.py").read_text(encoding="utf-8")
    ck("server_build_stamp", "build_stamp" in srv)
    ck("js_version_ack", "dgtf_version_ack" in js)
    ck("js_wait_restart", "waitForAppRestart" in js)
    ck("js_health_fetch", "fetch('/api/health'" in js)
    ck("js_location_replace", "location.replace(url || '/')" in js)
    ck("js_data_build", "data-build" in js)
    ck("js_localstorage_ack", "localStorage.setItem('dgtf_version_ack'" in js)
    ck("js_ack_compare", "_ack === r.build_stamp" in js)
    css = (ROOT / "dgtf_app/static/style.css").read_text(encoding="utf-8")
    ck("css_small_font", "font-size:9px" in css)

    passed = sum(1 for _, ok, _ in checks if ok)
    failed = len(checks) - passed
    print("TOTAL %d PASS %d FAIL %d app version ack: build_stamp + localStorage prevents button reappearing"
          % (len(checks), passed, failed))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
