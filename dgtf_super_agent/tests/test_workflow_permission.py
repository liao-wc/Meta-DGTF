# -*- coding: utf-8 -*-
"""workflow_engine 只读权限门禁。"""
from __future__ import annotations

import unittest

from dgtf_engine.sa.workflow_engine import WorkflowError, run_pipeline


class TestWorkflowPermission(unittest.TestCase):
    def test_read_only_rejects_write_stage(self):
        with self.assertRaises(WorkflowError) as cm:
            run_pipeline(["x"], [{"name": "w", "writes": True}],
                         lambda i, s, p, n: "ok", permission="read-only")
        self.assertIn("read_only_workflow", str(cm.exception))

    def test_read_only_allows_read_stage(self):
        rows = run_pipeline(["x"], [{"name": "r"}],
                            lambda i, s, p, n: "ok", permission="read-only")
        self.assertTrue(rows[0]["ok"])


if __name__ == "__main__":
    unittest.main()
