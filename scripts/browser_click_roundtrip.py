# -*- coding: utf-8 -*-
"""Browser roundtrip: local page, fill, click, snapshot, screenshot."""
from __future__ import annotations
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dgtf_engine.sa import browser_auto
ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "tmp" / "browser_click_test.html"
HTML.write_text("""<!doctype html>
<html><head><meta charset="utf-8"><title>SA Browser Test</title></head>
<body>
<h1 id="head">BROWSER_READY</h1>
<input id="name" placeholder="name">
<button id="go" onclick="document.getElementById('out').textContent='SUBMITTED:'+document.getElementById('name').value">Go</button>
<div id="out">WAITING</div>
</body></html>
""", encoding="utf-8")
try:
    print(json.dumps(browser_auto.goto(HTML.resolve().as_uri()), ensure_ascii=False)[:500])
    print(json.dumps(browser_auto.fill("#name", "SA_BROWSER_OK"), ensure_ascii=False)[:300])
    print(json.dumps(browser_auto.click("#go"), ensure_ascii=False)[:300])
    time.sleep(0.5)
    snap = browser_auto.snapshot(3000)
    ok = "SUBMITTED:SA_BROWSER_OK" in str(snap.get("text") or "")
    shot = browser_auto.screenshot(str(ROOT / "docs" / "reports" / "sa_browser_click_20261128.png"))
    print(json.dumps({"ok": ok, "text": snap.get("text"),
                      "screenshot": shot}, ensure_ascii=False)[:1200])
    raise SystemExit(0 if ok and shot.get("ok") else 1)
finally:
    browser_auto.close()
