# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa import local_asr


class TestLocalASR(unittest.TestCase):
    def test_status_contract(self):
        st = local_asr.status()
        self.assertEqual(st["provider"], "sensevoice-local")
        self.assertTrue(st["model"].endswith("model.int8.onnx"))
        self.assertTrue(st["tokens"].endswith("tokens.txt"))
        self.assertIn("ready", st)

    def test_missing_file_is_clean_error(self):
        r = local_asr.transcribe_file("no-such-file.wav")
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("provider"), "sensevoice-local")


if __name__ == "__main__":
    unittest.main()
