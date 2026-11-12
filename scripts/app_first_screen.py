# -*- coding: utf-8 -*-
"""实机验收收尾：分步回到 App 首屏。"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from live_browser import return_first_screen, status, exec_js  # noqa: E402

ok = return_first_screen()
info = exec_js("return {title:document.title,body:document.body.className,"
               "question:!!document.querySelector('#question'),"
               "panel:document.body.classList.contains('panel-open')};")
print(json.dumps({"ok": bool(ok), "browser": status(), "page": info.get("result")},
                 ensure_ascii=False, indent=1))
raise SystemExit(0 if ok else 1)
