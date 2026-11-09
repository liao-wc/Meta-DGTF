# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))

from agent_console import health, run_team  # noqa: E402


class TestAgentConsole(unittest.TestCase):
    def test_health(self):
        h = health()
        self.assertTrue(h["ok"])
        self.assertTrue(str(h["version"]).startswith("V"))
        self.assertTrue(h["backends"]["dry"])

    def test_dry_team(self):
        out = run_team("App Agent 控制台单元测试", backend="dry", rounds=1)
        self.assertTrue(out["ok"])
        self.assertEqual(out["schema"], "meta_dgtf_app.agent_console.v1")
        self.assertEqual(out["team"]["total"]["status"], "done")
        self.assertEqual(out["team"]["chain_order"], ["0", "1"])

    def test_empty_question(self):
        with self.assertRaises(ValueError):
            run_team("", backend="dry")


if __name__ == "__main__":
    unittest.main()
