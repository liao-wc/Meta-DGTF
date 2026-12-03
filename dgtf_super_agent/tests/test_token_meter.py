# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.token_meter import (
    meter, meter_events, meter_history, meter_trace)


def _hist():
    return [{"task": "任务", "final": "结论"} for _ in range(10)]


class TestTokenMeter(unittest.TestCase):
    def test_history_estimate(self):
        out = meter_history(_hist())
        self.assertEqual(out["entries"], 10)
        self.assertGreater(out["chars"], 0)
        self.assertGreater(out["estimated_tokens"], 0)
        self.assertEqual(len(out["points"]), 10)
        self.assertTrue(all(x > 0 for x in out["points"]))

    def test_events(self):
        out = meter_events([
            {"type": "phase", "tokens": 100, "cache_hit_tokens": 30,
             "cache_miss_tokens": 70},
            {"type": "tool_call", "prompt_tokens": 20},
            {"type": "text"},
        ])
        self.assertEqual(out["tokens"], 100)
        self.assertEqual(out["prompt_tokens"], 20)
        self.assertEqual(out["cache_hit_tokens"], 30)
        self.assertEqual(out["cache_miss_tokens"], 70)
        self.assertEqual(out["tool_calls"], 1)

    def test_trace_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "trace.ndjson"
            p.write_text("\n".join([
                json.dumps({"type": "phase", "tokens": 50}),
                "not-json",
                json.dumps({"type": "tool_call"}),
            ]), encoding="utf-8")
            out = meter_trace(p)
            self.assertEqual(out["events"], 2)
            self.assertEqual(out["tokens"], 50)
            self.assertEqual(out["tool_calls"], 1)

    def test_combined(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "trace.ndjson"
            p.write_text(json.dumps({"type": "phase", "tokens": 10}),
                         encoding="utf-8")
            out = meter(_hist(), p)
            self.assertTrue(out["ok"])
            self.assertTrue(out["replay_available"])
            self.assertEqual(out["trace"]["tokens"], 10)
            self.assertGreater(out["total_estimated_tokens"], 10)


if __name__ == "__main__":
    unittest.main()
