# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path

from dgtf_super_agent.src.dsh_reuse import (
    REUSE_MATRIX, ROOT, SNAPSHOT, inventory, status)


class TestDshReuse(unittest.TestCase):
    def test_snapshot_exists_and_has_packages(self):
        self.assertTrue(SNAPSHOT.is_file(), str(SNAPSHOT))
        snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        self.assertEqual(snap.get("schema"),
                         "meta_dgtf.dsh_capability_snapshot.v1")
        self.assertGreaterEqual(int(snap.get("package_count") or 0), 300)
        self.assertTrue((snap.get("dsh") or {}).get("version"))

    def test_imported_office_skills_are_adapted(self):
        inv = inventory(ROOT)
        self.assertTrue(inv["ok"])
        names = {x["name"] for x in inv["imported_skills"]}
        for n in ("office", "office-docx", "office-pptx", "office-xlsx"):
            self.assertIn(n, names)
        for x in inv["imported_skills"]:
            p = ROOT / "dgtf_memory" / "agent_skills" / x["name"] / "SKILL.md"
            self.assertTrue(p.is_file(), str(p))
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("they appear next step", text)
            self.assertNotIn("Call `office_render`", text)
            self.assertNotIn("selected Python executable", text)
            self.assertNotIn("selected Python environment", text)
            self.assertIn("DSH 复用来源", text)
            self.assertTrue((p.parent / "_dsh_meta.json").is_file())

    def test_reuse_matrix_has_phases_and_implemented_skill_bridge(self):
        phases = {x["phase"] for x in REUSE_MATRIX}
        self.assertTrue({"P0", "P1", "P2"}.issubset(phases))
        impl = {x["id"] for x in REUSE_MATRIX if x.get("status") == "implemented"}
        self.assertIn("skills", impl)
        self.assertIn("agent_presets", {x["id"] for x in REUSE_MATRIX})
        for x in REUSE_MATRIX:
            self.assertTrue(x.get("dsh_packages"))
            self.assertTrue(x.get("sa_target"))
            self.assertTrue(x.get("reuse"))

    def test_global_and_session_plugin_graph(self):
        inv = inventory(ROOT)
        pg = inv["plugin_graph"]
        self.assertGreaterEqual(pg["global_plugin_rows"], 200)
        self.assertIn("global_sources", pg)
        names = set(pg["session_preset_names"])
        self.assertTrue({"standard", "ptc", "minimal"}.issubset(names))
        self.assertTrue(any(x["kind"] == "web-host" for x in pg["global_sources"]))
        preset = next(x for x in pg["session_presets"] if x["name"] == "standard")
        self.assertGreater(preset["rows"], 5)
        self.assertTrue(any("skill" in (p.get("name") or "") or "tool" in (p.get("name") or "")
                            for p in preset["plugins"]))

    def test_runtime_policies_are_decomposed(self):
        inv = inventory(ROOT)
        rp = inv["runtime_policies"]
        self.assertEqual(rp["tool_result_pruner"]["threshold_chars"], 8192)
        self.assertEqual(rp["tool_result_pruner"]["head_chars"], 4096)
        self.assertEqual(rp["tool_result_pruner"]["tail_chars"], 1024)
        self.assertIn("workspace-write",
                      {x["name"] for x in rp["permission_presets"]})
        self.assertEqual(rp["goal"]["max_goal_rounds"], 256)
        self.assertEqual(rp["agent_preset_registry"]["selectedDefault"], "ptc")
        self.assertEqual(rp["default_model"].get("model"), "deepseek-flash")
        self.assertEqual(inv["sa_context_policy"]["max_tool_result_chars"], 2400)
        self.assertIn("dsh_baseline", inv["sa_context_policy"])

    def test_status_is_concise(self):
        st = status()
        self.assertTrue(st["ok"])
        self.assertIn("skills", st["implemented"])
        self.assertIn("compaction", st["partial"])
        self.assertIn("agent_presets", st["partial"])
        self.assertIn("goal_rounds", st["partial"])
        self.assertIn("permission", st["partial"])
        self.assertIn("token_meter", st["partial"])
        self.assertIn("workflow", st["partial"])
        self.assertIn("session", st["partial"])
        self.assertIn("plan_mode", st["partial"])
        self.assertIn("jobs", st["planned"])
        self.assertTrue(st["next_actions"])


if __name__ == "__main__":
    unittest.main()
