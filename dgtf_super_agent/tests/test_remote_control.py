# -*- coding: utf-8 -*-
import unittest
from dgtf_super_agent.src import remote_control as rc


class TestRemoteControl(unittest.TestCase):
    def test_session_lifecycle(self):
        s = rc.create_session(ttl=60, label="unit")
        self.assertTrue(s.get("ok"))
        tok = s["control_token"]
        self.assertTrue(rc.status(tok).get("valid"))
        self.assertEqual(len(rc.input_actions(tok, [])), 2)  # ok/executed keys
        self.assertTrue(rc.close(tok).get("closed"))
        self.assertFalse(rc.status(tok).get("ok"))

    def test_invalid(self):
        self.assertFalse(rc.status("nope").get("ok"))
        self.assertFalse(rc.input_actions("nope", []).get("ok"))
        self.assertFalse(rc.screenshot("nope").get("ok"))

    def test_status_contract(self):
        st = rc.status()
        self.assertTrue(st.get("ok"))
        self.assertIn("active", st)

    def test_rate_limit(self):
        rec = {}
        self.assertTrue(rc._rate_check(rec, 30).get("ok"))
        r = rc._rate_check(rec, 1)
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("error"), "rate_limited")


if __name__ == "__main__":
    unittest.main()
