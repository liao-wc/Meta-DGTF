# -*- coding: utf-8 -*-
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TOOL = ROOT / "scripts" / "dgtf_tool.py"


def run(*args):
    p = subprocess.run([sys.executable, str(TOOL), *args],
                       cwd=str(ROOT), capture_output=True, text=True, timeout=60,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


class TestDgtfTool(unittest.TestCase):
    def test_list_tools(self):
        rc, out, _ = run("list")
        self.assertEqual(rc, 0)
        d = json.loads(out)
        names = {t["name"] for t in d["tools"]}
        self.assertIn("dgtf_verify", names)
        self.assertIn("dgtf_memory_recall", names)

    def test_memory_remember_recall(self):
        root = Path(tempfile.mkdtemp())
        rc, out, err = run("memory", "--action", "remember",
                           "--task", "部署脚本", "--answer", "使用 run.sh",
                           "--root", str(root))
        self.assertEqual(rc, 0, err)
        self.assertTrue(json.loads(out)["remembered"])
        rc, out, err = run("memory", "--action", "recall",
                           "--query", "部署脚本", "--root", str(root))
        self.assertEqual(rc, 0, err)
        rows = json.loads(out)["rows"]
        self.assertTrue(rows)
        self.assertIn("部署脚本", rows[0]["task"])


if __name__ == "__main__":
    unittest.main()
