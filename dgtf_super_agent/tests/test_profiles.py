# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.profiles import (
    DEFAULT_PROFILE, active, all_profiles, filter_tool_specs, get,
    normalize, recommendations)
from dgtf_super_agent.src.dsh_reuse import inventory

class TestSaProfiles(unittest.TestCase):
    def test_profiles_map_dsh_presets(self):
        self.assertEqual(DEFAULT_PROFILE, "standard")
        rows = all_profiles()
        self.assertEqual([x["id"] for x in rows], ["fast", "standard", "deep"])
        self.assertEqual([x["source_preset"] for x in rows],
                         ["minimal", "standard", "ptc"])
        inv = inventory()
        presets = set(inv["plugin_graph"]["session_preset_names"])
        for x in rows:
            self.assertIn(x["source_preset"], presets)

    def test_recommendations(self):
        fast = recommendations("fast")
        standard = recommendations("standard")
        deep = recommendations("deep")
        self.assertLess(fast["max_steps"], standard["max_steps"])
        self.assertLess(standard["max_steps"], deep["max_steps"])
        self.assertEqual(fast["permission"], "read-only")
        self.assertEqual(standard["permission"], "workspace-write")
        self.assertTrue(standard["self_review"])
        self.assertFalse(fast["self_review"])
        self.assertEqual(deep["rounds"], 2)
        self.assertLess(fast["max_tokens"], standard["max_tokens"])
        self.assertLess(standard["max_tokens"], deep["max_tokens"])
        self.assertEqual(fast["max_wall_seconds"], 120)
        self.assertEqual(standard["max_wall_seconds"], 300)
        self.assertEqual(deep["max_wall_seconds"], 600)
        self.assertEqual(fast["model"], "deepseek-flash")
        self.assertEqual(standard["model"], "deepseek-flash")
        self.assertEqual(deep["model"], "deepseek-reasoner")
        self.assertEqual(deep["thinking"], "on")

    def test_normalize(self):
        self.assertEqual(normalize("deep"), "deep")
        self.assertEqual(normalize("UNKNOWN"), "standard")
        self.assertEqual(normalize(None), "standard")
        self.assertEqual(get("fast")["label"], "快速")

    def test_fast_profile_filters_write_and_shell_tools(self):
        specs = [
            {"type": "function", "function": {"name": "read_file"}},
            {"type": "function", "function": {"name": "write_file"}},
            {"type": "function", "function": {"name": "run_shell"}},
            {"type": "function", "function": {"name": "run_python"}},
            {"type": "function", "function": {"name": "list_skills"}},
        ]
        fast = [x["function"]["name"] for x in filter_tool_specs(specs, "fast")]
        self.assertIn("read_file", fast)
        self.assertIn("list_skills", fast)
        self.assertNotIn("write_file", fast)
        self.assertNotIn("run_shell", fast)
        self.assertNotIn("run_python", fast)
        self.assertEqual(len(filter_tool_specs(specs, "standard")), len(specs))
        self.assertEqual(len(filter_tool_specs(specs, "deep")), len(specs))

    def test_active_profile_reads_agent_config(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dgtf_memory" / "agent_console" / "config.json"
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps({"profile": "deep"}), encoding="utf-8")
            self.assertEqual(active(td), "deep")
            p.write_text(json.dumps({"profile": "nope"}), encoding="utf-8")
            self.assertEqual(active(td), "standard")
        self.assertEqual(active("/nonexistent-root"), "standard")

    def test_executor_tool_list_uses_active_profile(self):
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor

        class T:
            root = "."
            permission = "read-only"
            def specs(self):
                return [
                    {"type": "function", "function": {"name": "read_file"}},
                    {"type": "function", "function": {"name": "run_shell"}},
                    {"type": "function", "function": {"name": "write_file"}},
                ]

        ex = AutonomousPhaseExecutor(None, T(), "x", lambda ev: None, profile="fast")
        names = [x["function"]["name"] for x in ex._tool_list("0")]
        self.assertIn("read_file", names)
        self.assertNotIn("run_shell", names)
        self.assertNotIn("write_file", names)

    def test_standard_profile_exposes_workflow_tool(self):
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor

        class T:
            root = "."
            permission = "workspace-write"
            def specs(self):
                return [{"type": "function", "function": {"name": "read_file"}}]

        std = AutonomousPhaseExecutor(None, T(), "x", lambda ev: None,
                                      profile="standard")
        names = [x["function"]["name"] for x in std._tool_list("1")]
        self.assertIn("workflow_delegate", names)
        self.assertIn("workflow_jobs", names)
        self.assertIn("delegate_task", names)
        self.assertIn("resume_delegate", names)
        fast = AutonomousPhaseExecutor(None, T(), "x", lambda ev: None,
                                       profile="fast")
        fnames = [x["function"]["name"] for x in fast._tool_list("1")]
        self.assertNotIn("workflow_delegate", fnames)
        self.assertNotIn("workflow_jobs", fnames)
        self.assertNotIn("delegate_task", fnames)
        self.assertNotIn("resume_delegate", fnames)

    def test_plan_only_never_exposes_write_tools(self):
        from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor

        class T:
            root = "."
            permission = "workspace-write"
            def specs(self):
                return [
                    {"type": "function", "function": {"name": "read_file"}},
                    {"type": "function", "function": {"name": "write_file"}},
                    {"type": "function", "function": {"name": "run_shell"}},
                    {"type": "function", "function": {"name": "update_plan"}},
                ]

        ex = AutonomousPhaseExecutor(None, T(), "x", lambda ev: None,
                                     profile="deep", plan_only=True)
        names = [x["function"]["name"] for x in ex._tool_list("1")]
        self.assertIn("read_file", names)
        self.assertIn("update_plan", names)
        self.assertNotIn("write_file", names)
        self.assertNotIn("run_shell", names)
        self.assertNotIn("workflow_delegate", names)
        self.assertNotIn("delegate_task", names)


if __name__ == "__main__":
    unittest.main()
