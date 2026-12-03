# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa import failure_repair as fr


class TestFailureRepairContract(unittest.TestCase):
    def test_python_module(self):
        d = fr.diagnose("ModuleNotFoundError: No module named 'xmltodict'")
        self.assertEqual(d["kind"], "python_module")
        self.assertEqual(d["name"], "xmltodict")

    def test_executable(self):
        d = fr.diagnose("'7z' is not recognized as an internal or external command")
        self.assertEqual(d["kind"], "executable")
        self.assertEqual(d["name"], "7z")
        self.assertEqual(d["winget"], "7zip.7zip")

    def test_network(self):
        d = fr.diagnose("getaddrinfo failed: temporary failure")
        self.assertEqual(d["kind"], "network")

    def test_unknown(self):
        d = fr.diagnose("some random failure")
        self.assertEqual(d["kind"], "unknown")


if __name__ == "__main__":
    unittest.main()
