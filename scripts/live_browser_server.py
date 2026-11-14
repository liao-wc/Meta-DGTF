# -*- coding: utf-8 -*-
"""One fixed visible Edge browser controlled over local HTTP (port 9223)."""
import json
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
URL = "https://127.0.0.1:8765/?t=" + TOK
PORT = 9223

opts = Options()
opts.binary_location = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
for a in ("--headless=new", "--ignore-certificate-errors", "--no-sandbox",
          "--window-size=1440,1000"):
    opts.add_argument(a)
opts.accept_insecure_certs = True
driver = webdriver.Edge(options=opts)
driver.get(URL)
WebDriverWait(driver, 30).until(
    lambda d: d.find_elements(By.ID, "pill-dgtf-agent"))
try:
    driver.maximize_window()
except Exception:
    pass


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

    def do_GET(self):
        try:
            if self.path.startswith("/status"):
                self._json(200, {"ok": True, "url": driver.current_url,
                                 "title": driver.title,
                                 "ready": bool(driver.find_elements(
                                     By.ID, "pill-dgtf-agent"))})
                return
            self._json(404, {"ok": False, "error": "not_found"})
        except Exception as exc:
            self._json(500, {"ok": False, "error": str(exc)})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b"{}"
            data = json.loads(raw.decode("utf-8") or "{}")
            if self.path.startswith("/exec"):
                out = driver.execute_script(str(data.get("script") or ""))
                self._json(200, {"ok": True, "result": out})
                return
            if self.path.startswith("/type"):
                from selenium.webdriver.common.keys import Keys
                sel = str(data.get("selector") or "")
                text = str(data.get("text") or "")
                el = driver.find_element(By.CSS_SELECTOR, sel)
                el.click()
                try:
                    el.clear()
                except Exception:
                    el.send_keys(Keys.CONTROL, "a")
                el.send_keys(text)
                self._json(200, {"ok": True})
                return
            if self.path.startswith("/click"):
                sel = str(data.get("selector") or "")
                driver.execute_script(
                    "const e=document.querySelector(arguments[0]);"
                    " if(e) e.click();", sel)
                self._json(200, {"ok": True})
                return
            if self.path.startswith("/maximize"):
                try:
                    driver.maximize_window()
                except Exception:
                    pass
                self._json(200, {"ok": True})
                return
            if self.path.startswith("/screenshot"):
                p = Path(str(data.get("path") or
                             (ROOT / "docs" / "live_browser_latest.png")))
                p.parent.mkdir(parents=True, exist_ok=True)
                driver.save_screenshot(str(p))
                self._json(200, {"ok": True, "path": str(p)})
                return
            if self.path.startswith("/navigate"):
                driver.get(str(data.get("url") or URL))
                self._json(200, {"ok": True})
                return
            self._json(404, {"ok": False, "error": "not_found"})
        except Exception as exc:
            self._json(500, {"ok": False,
                             "error": "%s: %s" % (type(exc).__name__, exc),
                             "trace": traceback.format_exc()[-1000:]})


if __name__ == "__main__":
    (ROOT / "docs" / "live_browser_server.pid").write_text(
        str(__import__("os").getpid()), encoding="utf-8")
    (ROOT / "docs" / "live_browser_state.json").write_text(
        json.dumps({"port": PORT, "url": URL, "pid": __import__("os").getpid(),
                    "started": time.time()}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
