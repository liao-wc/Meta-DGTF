# -*- coding: utf-8 -*-
import re
import unittest

from meta_dgtf_agent.version import SEMVER, VERSION, bump, parse


class TestVersion(unittest.TestCase):
    def test_format(self):
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")
        self.assertEqual(VERSION, "V" + SEMVER)
        self.assertEqual(parse(VERSION), (0, 10, 57))

    def test_bump(self):
        self.assertEqual(bump("patch"), "V0.10.57")
        self.assertEqual(bump("minor"), "V0.11.0")
        self.assertEqual(bump("major"), "V1.0.0")


if __name__ == "__main__":
    unittest.main()
