import unittest
from unittest import mock

from dgtf_super_agent.src import route_kernel as rk


class TestRouteKernel(unittest.TestCase):
    def test_needs_fallback(self):
        self.assertTrue(rk._needs_fallback({}))
        self.assertTrue(rk._needs_fallback({"status": "blocked", "answer": "x"}))
        self.assertTrue(rk._needs_fallback({"status": "done", "answer": ""}))
        self.assertFalse(rk._needs_fallback({
            "status": "done", "answer": "ok",
            "review": {"negative": False}}))

    def test_fixed_is_state_driven_subroute(self):
        def fake_state(self):
            return {"status": "done", "answer": "state answer",
                    "review": {"negative": False}, "skipped": []}

        def fake_fixed(self):
            return {"status": "done", "answer": "fixed answer",
                    "policy": "fixed", "route_name": "fixed",
                    "route_path": ["fixed"]}

        events = []
        with mock.patch.object(rk.StatePolicy, "run", fake_state), \
                mock.patch.object(rk.FixedPolicy, "run", fake_fixed):
            snap = rk.run_route_kernel("固定四层", root=".", out_dir=".",
                                       mode="state", emit=events.append,
                                       fallback=False)
        self.assertEqual(snap["answer"], "fixed answer")
        self.assertEqual(snap["subroute"], "fixed")
        self.assertEqual(snap["subroute_reason"], "explicit_fixed_route")
        self.assertEqual(snap["route_path"], ["state", "fixed"])
        self.assertTrue(any(e.get("type") == "subroute" for e in events))

    def test_state_falls_back_to_fixed(self):
        def fake_state(self):
            self.emit({"type": "phase", "phase": "0", "status": "done"})
            return {"status": "blocked", "answer": "",
                    "review": {"negative": True}}

        def fake_fixed(self):
            return {"status": "done", "answer": "fixed answer",
                    "policy": "fixed", "mode": "fixed", "review": {}}

        events = []
        with mock.patch.object(rk.StatePolicy, "run", fake_state), \
                mock.patch.object(rk.FixedPolicy, "run", fake_fixed):
            snap = rk.run_route_kernel("task", root=".", out_dir=".",
                                       mode="state", emit=events.append,
                                       fallback=True)
        self.assertEqual(snap["policy"], "fixed")
        self.assertEqual(snap["fallback_from"], "state")
        self.assertEqual(snap["primary_status"], "blocked")
        self.assertTrue(any(e.get("type") in ("subroute", "fallback")
                            for e in events))
        self.assertEqual(snap["route_path"], ["state", "fixed"])


if __name__ == "__main__":
    unittest.main()
