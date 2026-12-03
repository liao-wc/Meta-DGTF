# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa import deepseek_official as ds
from dgtf_engine.sa import deepseek_sa as sa


class TestOfficialClientContract(unittest.TestCase):
    def test_clean_messages_keeps_tool_protocol(self):
        msgs = ds._clean_messages([
            {"role": "system", "content": "sys"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]},
            {"role": "tool", "content": "ok", "tool_call_id": "1"},
            {"role": "weird", "content": "u"},
        ])
        self.assertEqual([m["role"] for m in msgs], ["system", "assistant", "tool", "user"])
        self.assertIn("tool_calls", msgs[1])
        self.assertEqual(msgs[2]["tool_call_id"], "1")

    def test_tool_schema_unique_names(self):
        names = [t["function"]["name"] for t in ds.tools_schema()]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("dgtf_status", names)
        self.assertIn("deepseek_search", names)

    def test_local_tool_read_is_rooted(self):
        ok = ds.run_tool("read_text_file", {"path": "README.md", "max_chars": 100})
        self.assertTrue(ok.get("ok"))
        self.assertIn("path", ok)
        bad = ds.run_tool("read_text_file", {"path": "../outside.txt"})
        self.assertFalse(bad.get("ok"))

    def test_unknown_tool_is_error(self):
        r = ds.run_tool("no_such_tool", {})
        self.assertFalse(r.get("ok"))
        self.assertIn("unknown_tool", str(r.get("error")))

    def test_memory_context_contract(self):
        m = sa.memory_context()
        self.assertIn("text", m)
        self.assertIn("path", m)


if __name__ == "__main__":
    unittest.main()
