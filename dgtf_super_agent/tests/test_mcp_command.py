# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa.mcp_client import command_of


class TestMCPCommand(unittest.TestCase):
    def test_string_command_with_args(self):
        self.assertEqual(
            command_of({"command": "python", "args": ["-m", "x"]}),
            ["python", "-m", "x"])

    def test_list_command_with_args(self):
        self.assertEqual(
            command_of({"command": ["a", "b"], "args": ["c"]}),
            ["a", "b", "c"])

    def test_empty(self):
        self.assertEqual(command_of({}), [])


if __name__ == "__main__":
    unittest.main()
