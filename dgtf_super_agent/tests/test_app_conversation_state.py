# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_app import app_conversation_state as acs


class TestAppConversationState(unittest.TestCase):
    def _state(self):
        st = acs.migrate("m", [
            {"session_id": "c1", "name": "子1"},
            {"session_id": "c2", "name": "子2"},
            {"session_id": "c3", "name": "子3"},
        ])
        st["current_session_id"] = "m"
        st["selected_kind"] = "main"
        return st

    def test_priority_order(self):
        st = self._state()
        self.assertEqual([c["name"] for c in acs.priority_children(st)],
                         ["子1", "子2", "子3"])

    def test_complete_priority(self):
        st = self._state()
        self.assertEqual(acs.pick_target(st, "complete", ["m"])["sid"], "c1")
        self.assertEqual(acs.pick_target(st, "complete", [])["sid"], "m")

    def test_main_new_chat_skips_child1(self):
        st = self._state()
        self.assertEqual(acs.pick_target(st, "newchat", ["m"])["sid"], "c2")
        self.assertEqual(acs.pick_target(st, "newchat", ["m", "c2"])["sid"], "c3")

    def test_child_new_chat(self):
        st = self._state()
        st["current_session_id"] = "c1"
        st["selected_kind"] = "child"
        self.assertEqual(acs.pick_target(st, "newchat", ["m"])["sid"], "c1")
        self.assertEqual(acs.pick_target(st, "newchat", [])["sid"], "m")

    def test_pending_roundtrip(self):
        d = Path(tempfile.mkdtemp()) / "state.json"
        st = self._state()
        st = acs.mark_new_chat(st, {"sid": "c1", "kind": "child", "name": "子1"})
        acs.save(st, d)
        loaded = acs.load(d)
        self.assertEqual(loaded["pending_mode"], "newchat")
        self.assertTrue(loaded["first_screen"])
        loaded = acs.mark_entered(loaded, loaded["pending_target"])
        self.assertEqual(loaded["pending_mode"], "")
        self.assertFalse(loaded["first_screen"])


if __name__ == "__main__":
    unittest.main()
