# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.approval_audit import (
    APPROVAL_REL, clear_decided, history, summary)


def _seed(td):
    p = Path(td) / APPROVAL_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    items = [
        {"approval_id": "a1", "status": "approved", "goal_id": "g1",
         "goal_title": "批准", "risk": "high", "matches": ["write_file"],
         "created": 1, "decided_at": 2, "decided_by": "app"},
        {"approval_id": "a2", "status": "rejected", "goal_id": "g2",
         "goal_title": "拒绝", "risk": "high", "matches": ["run_shell"],
         "created": 3, "decided_at": 4, "decided_by": "app"},
        {"approval_id": "a3", "status": "pending", "goal_id": "g3",
         "goal_title": "待批", "risk": "high", "matches": ["write_file"],
         "created": 5},
    ]
    p.write_text(json.dumps({"items": items}), encoding="utf-8")
    return p


class TestApprovalAudit(unittest.TestCase):
    def test_history_order_and_filter(self):
        with tempfile.TemporaryDirectory() as td:
            _seed(td)
            out = history(td)
            self.assertEqual(out["total"], 3)
            self.assertEqual([x["approval_id"] for x in out["items"]],
                             ["a3", "a2", "a1"])
            only = history(td, status="rejected")
            self.assertEqual(only["count"], 1)
            self.assertEqual(only["items"][0]["approval_id"], "a2")

    def test_summary(self):
        with tempfile.TemporaryDirectory() as td:
            _seed(td)
            s = summary(td)
            self.assertEqual(s["total"], 3)
            self.assertEqual(s["pending"], 1)
            self.assertEqual(s["by_status"]["approved"], 1)

    def test_clear_decided_keeps_pending(self):
        with tempfile.TemporaryDirectory() as td:
            p = _seed(td)
            out = clear_decided(td, keep_pending=True)
            self.assertTrue(out["ok"])
            self.assertEqual(out["removed"], 2)
            rows = json.loads(p.read_text(encoding="utf-8"))["items"]
            self.assertEqual([x["approval_id"] for x in rows], ["a3"])


if __name__ == "__main__":
    unittest.main()
