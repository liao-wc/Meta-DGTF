# -*- coding: utf-8 -*-
import json
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa.retention import (
    APPROVAL_REL, LIVE_REL, SPILL_REL, state, sweep)


class TestRetention(unittest.TestCase):
    def _spill(self, root, name, age_days=0):
        p = Path(root) / SPILL_REL / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")
        ts = time.time() - age_days * 86400
        import os
        os.utime(p, (ts, ts))
        return p

    def test_sweep_spill_by_count_and_age(self):
        with tempfile.TemporaryDirectory() as td:
            self._spill(td, "spill-old.txt", age_days=30)
            for i in range(5):
                self._spill(td, "spill-%d.txt" % i, age_days=0)
            out = sweep(td, spill_max_files=2, spill_max_age_days=7)
            self.assertGreaterEqual(out["removed"], 4)
            self.assertEqual(out["spill"]["files"], 2)
            self.assertGreater(out["freed_bytes"], 0)

    def test_sweep_approvals_keeps_pending(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / APPROVAL_REL
            p.parent.mkdir(parents=True, exist_ok=True)
            items = [{"approval_id": "p%d" % i, "status": "pending",
                      "created": i} for i in range(2)]
            items += [{"approval_id": "d%d" % i, "status": "approved",
                       "decided_at": i} for i in range(6)]
            p.write_text(json.dumps({"items": items}), encoding="utf-8")
            out = sweep(td, approval_max_items=2)
            self.assertEqual(out["approvals_removed"], 4)
            obj = json.loads(p.read_text(encoding="utf-8"))
            pending = [x for x in obj["items"] if x["status"] == "pending"]
            self.assertEqual(len(pending), 2)
            self.assertEqual(len(obj["items"]), 4)

    def test_state_empty(self):
        with tempfile.TemporaryDirectory() as td:
            out = state(td)
            self.assertEqual(out["spill"]["files"], 0)
            self.assertEqual(out["approvals"], 0)
            self.assertEqual(out["live"]["files"], 0)

    def test_sweep_stale_live_files(self):
        with tempfile.TemporaryDirectory() as td:
            live = Path(td) / LIVE_REL
            live.mkdir(parents=True, exist_ok=True)
            old = live / "wf-old.json"
            old.write_text("{}", encoding="utf-8")
            import os
            ts = time.time() - 3 * 86400
            os.utime(old, (ts, ts))
            live.joinpath("wf-new.json").write_text("{}", encoding="utf-8")
            self.assertEqual(state(td)["live"]["files"], 2)
            out = sweep(td, live_max_age_days=1)
            self.assertEqual(out["live_removed"], 1)
            self.assertEqual(state(td)["live"]["files"], 1)


if __name__ == "__main__":
    unittest.main()
