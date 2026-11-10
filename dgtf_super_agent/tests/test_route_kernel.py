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
        self.assertTrue(any(e.get("type") == "fallback" for e in events))


if __name__ == "__main__":
    unittest.main()
