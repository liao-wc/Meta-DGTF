# -*- coding: utf-8 -*-
"""前端版本自动刷新契约（防 2.15.47 自动刷新逻辑被回退）。"""
from __future__ import annotations

import re
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class TestFrontendVersionRefresh(unittest.TestCase):
    def _read_stable(self, p: Path, marker: str) -> str:
        text = ""
        for _ in range(20):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                text = ""
            if marker in text:
                return text
            time.sleep(0.1)
        return text

    def test_app_js_auto_reload_markers(self):
        p = ROOT / "dgtf_app" / "static" / "app.js"
        js = self._read_stable(p, "__dgtfLoadedVersion")
        for token in ("__dgtfLoadedVersion", "dgtf_auto_reload_stamp",
                      "location.reload()", "checkAppVersion(true)",
                      "frontend_changed"):
            self.assertIn(token, js, token)
        self.assertIn("setInterval", js)

    def test_index_cache_tag_versioned(self):
        p = ROOT / "dgtf_app" / "static" / "index.html"
        idx = p.read_text(encoding="utf-8", errors="replace")
        tags = sorted(set(re.findall(r'\?v=([^"\'&]+)', idx)))
        self.assertTrue(tags, "index.html 缺少 ?v= 缓存串")
        for t in tags:
            self.assertRegex(t, r"^\d+\.\d+\.\d+")


if __name__ == "__main__":
    unittest.main()
