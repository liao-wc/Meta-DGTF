# -*- coding: utf-8 -*-
import unittest
from dgtf_super_agent.src import recorder


class TestRecorder(unittest.TestCase):
    def test_list_contract(self):
        r = recorder.list_recordings()
        self.assertTrue(r.get("ok"))
        self.assertIn("recordings", r)

    def test_replay_missing(self):
        r = recorder.replay("no_such_recording_xyz")
        self.assertFalse(r.get("ok"))

    def test_start_stop(self):
        self.assertTrue(recorder.start("unit_test_rec").get("ok"))
        self.assertFalse(recorder.start("again").get("ok"))
        r = recorder.stop()
        self.assertTrue(r.get("ok"))
        self.assertIn("path", r)


if __name__ == "__main__":
    unittest.main()
