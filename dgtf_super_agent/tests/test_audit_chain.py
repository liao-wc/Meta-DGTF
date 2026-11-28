# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path
from dgtf_super_agent.src.dgtf_arch import action_governor as ag


class TestAuditChain(unittest.TestCase):
    def test_chain_ok(self):
        with tempfile.TemporaryDirectory() as td:
            orig = ag.AUDIT_FILE
            ag.AUDIT_FILE = Path(td) / "audit.jsonl"
            try:
                ag._audit({"event": "t1", "n": 1})
                ag._audit({"event": "t2", "n": 2})
                v = ag.verify_audit()
            finally:
                ag.AUDIT_FILE = orig
            self.assertTrue(v.get("ok"), v)
            self.assertEqual(v.get("rows"), 2)

    def test_repair_restores_chain(self):
        with tempfile.TemporaryDirectory() as td:
            orig = ag.AUDIT_FILE
            p = Path(td) / "audit.jsonl"
            ag.AUDIT_FILE = p
            try:
                ag._audit({"event": "a"})
                ag._audit({"event": "b"})
                lines = p.read_text(encoding="utf-8").splitlines()
                import json
                row = json.loads(lines[0])
                row["prev_hash"] = "broken"
                lines[0] = json.dumps(row, ensure_ascii=False)
                p.write_text(chr(10).join(lines) + chr(10), encoding="utf-8")
                before = ag.verify_audit()
                ag.repair_audit()
                after = ag.verify_audit()
            finally:
                ag.AUDIT_FILE = orig
            self.assertFalse(before.get("ok"))
            self.assertTrue(after.get("ok"), after)


if __name__ == "__main__":
    unittest.main()