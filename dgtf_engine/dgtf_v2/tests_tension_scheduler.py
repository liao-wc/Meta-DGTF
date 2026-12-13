# -*- coding: utf-8 -*-
"""张力强度与调度记录的判据（纯函数 + LayerScheduler 记录，不调 LLM）。"""
import unittest

from dgtf_v2.layer_state_machine import LayerScheduler
from dgtf_v2.tension import (band_for, compute_tension, min_gain_for,
                             plan_actions, temperature_for)

HIGH_VIEW = {
    "argument_graph": {"defeated": ["a", "b", "c"],
                       "undecided": ["d", "e"]},
    "threads": ["t1", "t2", "t3", "t4", "t5"],
    "suspensions": ["s1", "s2", "s3", "s4"],
    "debt_count": 2,
    "answer_quality": "needs_evidence",
    "round_log": [{"new_amps": 0, "new_threads": 0}],
}

LOW_VIEW = {
    "argument_graph": {"defeated": [], "undecided": []},
    "threads": [],
    "suspensions": [],
    "debt_count": 0,
    "answer_quality": "verified",
    "round_log": [{"new_amps": 3, "new_threads": 2}],
}


class TensionScoreTests(unittest.TestCase):
    def test_high_tension(self):
        out = compute_tension({}, HIGH_VIEW)
        self.assertGreaterEqual(out["score"], 0.66)
        self.assertEqual(out["missing"], [])
        for key in ("c", "w", "u", "b", "e", "s"):
            self.assertIn(key, out["inputs"])

    def test_low_tension(self):
        out = compute_tension({}, LOW_VIEW)
        self.assertLess(out["score"], 0.33)

    def test_deterministic(self):
        a = compute_tension({}, HIGH_VIEW)
        b = compute_tension({}, HIGH_VIEW)
        self.assertEqual(a["score"], b["score"])
        self.assertEqual(a["inputs"], b["inputs"])

    def test_missing_signals_reported(self):
        out = compute_tension({}, {})
        self.assertIn("argument_graph", out["missing"])
        self.assertIn("answer_quality", out["missing"])
        self.assertIn("round_log", out["missing"])
        self.assertEqual(out["score"], 0.0)

    def test_state_counts_used(self):
        out = compute_tension({"threads_both": 5, "unknown_n": 4}, HIGH_VIEW)
        self.assertEqual(out["inputs"]["w"], 1.0)
        self.assertEqual(out["inputs"]["u"], 0.5)


class BandTests(unittest.TestCase):
    def test_enter_high(self):
        self.assertEqual(band_for(0.70, "mid"), "high")

    def test_hysteresis_high_stays(self):
        self.assertEqual(band_for(0.60, "high"), "high")

    def test_hysteresis_low_stays(self):
        self.assertEqual(band_for(0.40, "low"), "low")

    def test_low_to_mid(self):
        self.assertEqual(band_for(0.42, "low"), "mid")

    def test_mid_to_low(self):
        self.assertEqual(band_for(0.20, "mid"), "low")

    def test_unknown_previous_defaults_low(self):
        self.assertEqual(band_for(0.10, "bogus"), "low")


class ActionTests(unittest.TestCase):
    def test_high_actions(self):
        acts = plan_actions("high", rounds_locked=False, budget_ok=True,
                            has_both=False)
        names = [a["action"] for a in acts]
        self.assertIn("rounds_extra", names)
        self.assertIn("add_layer", names)
        self.assertIn("min_gain", names)
        self.assertEqual([a for a in acts
                          if a["action"] == "rounds_extra"][0]["n"], 1)

    def test_high_rounds_locked(self):
        acts = plan_actions("high", rounds_locked=True)
        extra = [a for a in acts if a["action"] == "rounds_extra"][0]
        self.assertEqual(extra["n"], 0)

    def test_high_budget_exhausted(self):
        acts = plan_actions("high", budget_ok=False)
        self.assertEqual(len(acts), 1)
        self.assertEqual(acts[0]["action"], "downgrade")

    def test_low_and_mid(self):
        self.assertEqual(plan_actions("low")[0]["action"], "stop")
        self.assertEqual(plan_actions("mid"), [])

    def test_temperature_rules(self):
        self.assertAlmostEqual(temperature_for("0", "high", 0.6), 0.7)
        self.assertAlmostEqual(temperature_for("both", "high", 0.6), 0.7)
        self.assertAlmostEqual(temperature_for("1", "high", 0.6), 0.6)
        self.assertAlmostEqual(temperature_for("all", "high", 0.6), 0.6)
        self.assertAlmostEqual(
            temperature_for("both", "high", 0.6, qtype="fact"), 0.6)
        self.assertAlmostEqual(temperature_for("0", "high", 0.80), 0.85)

    def test_min_gain(self):
        self.assertAlmostEqual(min_gain_for("high"), 0.05)
        self.assertAlmostEqual(min_gain_for("low"), 0.10)


class SchedulerRecordTests(unittest.TestCase):
    def _sched(self, enabled=True):
        return LayerScheduler("q", route=["0", "1", "both", "all"],
                              entry_policy="ascend", tension_v1=enabled)

    def test_records_tension_when_enabled(self):
        s = self._sched(True)
        s.after_layer("both", HIGH_VIEW)
        self.assertGreaterEqual(s.state["tension_score"], 0.66)
        self.assertEqual(s.state["tension_band"], "high")
        snap = s.snapshot()
        self.assertEqual(snap["state"]["tension_score"],
                         s.state["tension_score"])
        self.assertTrue(any(t.get("action") == "tension" for t in s.trace))

    def test_no_record_when_disabled(self):
        s = self._sched(False)
        s.after_layer("both", HIGH_VIEW)
        self.assertEqual(s.state["tension_score"], 0.0)
        self.assertFalse(any(t.get("action") == "tension" for t in s.trace))


if __name__ == "__main__":
    unittest.main()
