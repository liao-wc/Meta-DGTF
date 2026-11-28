# -*- coding: utf-8 -*-
import unittest
from dgtf_super_agent.src.dgtf_arch import action_governor as ag


class TestMCPFailureSemantics(unittest.TestCase):
    def test_mcp_inner_failure_is_not_success(self):
        ok, text, ev, _a, _r = ag._exec(
            "mcp_call",
            {"server": "sa-desktop", "tool": "desktop_shell", "arguments": {}},
            {"permission": "danger-full-access", "session_id": "mcp-fail",
             "root": "."})
        self.assertFalse(ok, text[:300])
        self.assertTrue(any(e.get("type") == "mcp" and e.get("ok") is False
                            for e in ev), ev)


if __name__ == "__main__":
    unittest.main()