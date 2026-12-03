# -*- coding: utf-8 -*-
"""外部通道框架测试：默认关闭/dry-run，不触网。"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.integrations.external_channels import (
    load_config, notify, write_default_config)


class TestExternalChannels(unittest.TestCase):
    def test_default_disabled_no_network(self):
        with tempfile.TemporaryDirectory() as td:
            out = notify("test", {"x": 1}, root=td)
        self.assertTrue(out.get("ok"))
        self.assertTrue(out.get("skipped"))

    def test_dry_run_when_enabled(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dgtf_memory" / "integrations.json"
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps({
                "enabled": True, "dry_run": True,
                "channels": {"webhook": {"enabled": True, "dry_run": True,
                                         "url": "https://example.invalid"}}}),
                encoding="utf-8")
            out = notify("test", {"x": 1}, channel="webhook", root=td)
        self.assertTrue(out.get("dry_run"))
        self.assertFalse(out.get("status"))

    def test_init_config(self):
        with tempfile.TemporaryDirectory() as td:
            p = write_default_config(td)
            cfg = load_config(td)
            exists = p.is_file()
        self.assertTrue(exists)
        self.assertFalse(cfg.get("enabled"))


if __name__ == "__main__":
    unittest.main()
