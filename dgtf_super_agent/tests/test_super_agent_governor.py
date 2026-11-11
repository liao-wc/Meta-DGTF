# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_app import super_agent_governor as gov


class TestGovernor(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(gov.classify("修改文件并运行测试"), "执行型")
        self.assertEqual(gov.classify("分析一下这个方案"), "分析型")
        self.assertEqual(gov.classify("今天最新价格"), "时效型")
        self.assertEqual(gov.classify("你好"), "问答型")

    def test_build_contains_rules_and_task(self):
        out = gov.build("检查 README")
        self.assertIn("Super Agent 治理层", out["prompt"])
        self.assertIn("检查 README", out["prompt"])
        self.assertIn("验证", out["prompt"])
        self.assertEqual(out["meta"]["governance"], "super-agent-v2")
        self.assertGreater(out["meta"]["prompt_chars"], 100)

    def test_memory_recall_and_redaction(self):
        root = Path(tempfile.mkdtemp())
        p = root / "runs" / "v2main"
        p.mkdir(parents=True)
        (p / "global_memory.json").write_text(json.dumps({"items": [{
            "fp": "x", "ts": 1, "channel": "content",
            "task": "部署脚本", "answer": "使用 run.sh，token=abcdef",
            "quality": 90, "uses": 0, "route": "state"}]},
            ensure_ascii=False), encoding="utf-8")
        with mock.patch.object(gov, "PROJECT_ROOT", root):
            out = gov.build("部署脚本")
        self.assertGreaterEqual(out["meta"]["memory_hits"], 1)
        self.assertIn("部署脚本", out["prompt"])
        self.assertNotIn("token=abcdef", out["prompt"])
        self.assertIn("token=***", out["prompt"])


if __name__ == "__main__":
    unittest.main()
