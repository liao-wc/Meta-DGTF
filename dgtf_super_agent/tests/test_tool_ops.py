# -*- coding: utf-8 -*-
import unittest
from unittest import mock

from dgtf_super_agent.src.dgtf_native import tool_ops


class Base:
    def execute(self, entry, context):
        return {"entry": entry, "evidence": list(context.get("evidence") or [])}


class TestLayerToolMap(unittest.TestCase):
    def test_layers_map_to_capabilities(self):
        self.assertIn("read_file", tool_ops.LAYER_TOOLS["0"])
        self.assertIn("web_search", tool_ops.LAYER_TOOLS["1"])
        self.assertIn("run_python", tool_ops.LAYER_TOOLS["both"])
        self.assertIn("write_file", tool_ops.LAYER_TOOLS["all"])
        self.assertIn("run_shell", tool_ops.LAYER_TOOLS["all"])
        self.assertIn("remote", tool_ops.LAYER_BACKENDS["1"])
        self.assertIn("kernel_engine", tool_ops.LAYER_BACKENDS["all"])
        self.assertEqual(tool_ops.layer_backends("0")[0], "local")

    def test_executor_runs_tools_per_layer(self):
        calls = []

        def fake(task, llm, root, permission, allow_web=True,
                 max_tool_steps=6, emit=None, allowed_names=None):
            calls.append((set(allowed_names or []), max_tool_steps))
            return "tool answer", [{"title": "tool:read_file"}]

        ex = tool_ops.NativeToolExecutor(Base(), object(), ".", "workspace-write",
                                         tool_layers=("0", "1", "all"))
        with mock.patch.object(tool_ops, "run_tool_operations", side_effect=fake):
            out0 = ex.execute("0", {"question": "q"})
            out1 = ex.execute("1", {"question": "q"})
            outall = ex.execute("all", {"question": "q"})
        self.assertEqual(len(calls), 3)
        self.assertIn("read_file", calls[0][0])
        self.assertIn("web_search", calls[1][0])
        self.assertIn("write_file", calls[2][0])
        self.assertIn("tool:read_file", [x.get("title") for x in outall["evidence"]])

    def test_jumps_from_tool_to_backend(self):
        def fake_tool(*a, **kw):
            return "", []

        def fake_backend(name, task, ctx=None, emit=None):
            return {"ok": True, "answer": "backend answer",
                    "note": "fake"}

        ex = tool_ops.NativeToolExecutor(Base(), object(), ".", "workspace-write",
                                         tool_layers=("0", "1", "all"))
        with mock.patch.object(tool_ops, "run_tool_operations", side_effect=fake_tool),              mock.patch.object(tool_ops, "run_backend_capability", side_effect=fake_backend):
            out = ex.execute("1", {"question": "q"})
        caps = [x["capability"] for x in ex.jumps]
        self.assertIn("backend:remote", caps)
        self.assertTrue(any(x.get("title", "").startswith("backend:")
                            for x in out["evidence"]))


if __name__ == "__main__":
    unittest.main()
