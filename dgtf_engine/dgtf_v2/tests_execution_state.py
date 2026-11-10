# -*- coding: utf-8 -*-
import json, tempfile, unittest
from pathlib import Path

from dgtf_v2.agent_state_bridge import build_execution
from dgtf_v2.execution_state import (add_event, new_execution, set_agent_phase,
                                     set_mainchain_layers, set_review, snapshot)
from dgtf_v2.layer_state_machine import LayerScheduler


class ExecutionStateTests(unittest.TestCase):
    def test_state_roundtrip(self):
        ex = new_execution("r1")
        set_agent_phase(ex, "0", "done")
        set_mainchain_layers(ex, ["L0", "L1"], {"decision": "ok"})
        set_review(ex, {"ok": True, "review_repairs": 1})
        add_event(ex, "agent", "tool_call", {"tool": "read_file"})
        snap = snapshot(ex)
        self.assertEqual(snap["schema"], "meta_dgtf.execution_state.v1")
        self.assertEqual(snap["run_id"], "r1")
        self.assertEqual(snap["agent"]["phases"][0]["phase"], "0")
        self.assertEqual(snap["mainchain"]["layers"], ["L0", "L1"])
        self.assertTrue(snap["agent"]["review"]["ok"])
        self.assertTrue(snap["mainchain"]["review"]["ok"])
        self.assertTrue(any(x["type"] == "tool_call" for x in snap["trace"]))

    def test_bridge_from_agent_trace(self):
        d = Path(tempfile.mkdtemp())
        trace = d / "s.trace.ndjson"
        rows = [
            {"type": "start", "task": "t"},
            {"type": "phase", "phase": "0", "status": "done"},
            {"type": "review", "text": "复核未通过", "negative": True},
            {"type": "repair", "attempt": 1, "chars": 20, "delta": 5},
            {"type": "done", "status": "done", "review_repairs": 1,
             "repair_deltas": [5]},
        ]
        trace.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows),
                         encoding="utf-8")
        ex = build_execution(trace, "s", {"executed_layers": ["L0"],
                                          "review": {"ok": True}})
        self.assertEqual(ex["agent"]["phases"][0]["phase"], "0")
        self.assertEqual(ex["mainchain"]["layers"], ["L0"])
        self.assertEqual(ex["agent"]["review"]["review_repairs"], 1)
        self.assertTrue(ex["mainchain"]["review"]["ok"])
        sm = LayerScheduler("s")
        sm.attach_execution(ex)
        n = sm.ingest_agent_execution(ex)
        self.assertGreaterEqual(n, 1)
        sm.note_review({"ok": True, "review_repairs": 1})
        sm.record_to_execution(ex)
        self.assertIn("0", ex["mainchain"]["layers"])


if __name__ == "__main__":
    unittest.main()
