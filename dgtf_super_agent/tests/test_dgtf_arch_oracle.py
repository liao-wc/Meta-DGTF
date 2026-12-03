# -*- coding: utf-8 -*-
import os
import unittest
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_super_agent.src.dgtf_arch import oracle


class Stub(bd.BackendPort):
    def __init__(self, name, kind=bd.KIND_CHAT, cost=bd.COST_FREE, quality=5,
                 caps=()):
        self.name = name
        self.kind = kind
        self.cost = cost
        self.quality = quality
        self.capabilities = tuple(caps)

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer=self.name, note="stub")


def reg(*rows):
    r = bd.BackendRegistry()
    for x in rows:
        r.register(x)
    return r


def req(task, **ctx):
    return {"task": task, "ctx": dict(ctx), "run_id": "sa-t",
            "root": ".", "permission": ctx.get("permission", "workspace-write")}


class TestOracle(unittest.TestCase):
    def test_chat_uses_backend_chain(self):
        r = reg(Stub("remote"))
        d = oracle.decide(req("你好"), r)
        self.assertEqual(d["engine"], "backend_chain")
        self.assertEqual(d["route"], ["1", "all"])
        self.assertEqual(d["engine"], "backend_chain")
        self.assertTrue(d["why"])

    def test_dry_uses_dry_engine(self):
        d = oracle.decide(req("你好", dry_run=True), reg(Stub("dry")))
        self.assertEqual(d["engine"], "dry")
        self.assertEqual(d["route"], ["1", "all"])

    def test_explicit_backend_is_exclusive(self):
        d = oracle.decide(req("你好", backend="b"), reg(Stub("a"), Stub("b")))
        self.assertEqual(d["engine"], "backend_chain")
        self.assertEqual(d["chain"], ["b"])

    def test_images_force_vision_chain(self):
        r = reg(Stub("vision", caps=("vision",)), Stub("plain"))
        d = oracle.decide(req("看图", images=[{"b64": "x"}]), r)
        self.assertEqual(d["chain"], ["vision"])
        self.assertEqual(d["engine"], "backend_chain")

    def test_tool_task_with_remote_key_uses_agent_loop(self):
        r = reg(Stub("remote", kind=bd.KIND_HYBRID, cost=bd.COST_PAID,
                     caps=("tools",)),
                Stub("mission", kind=bd.KIND_HYBRID, cost=bd.COST_LOCAL,
                     quality=2))
        with mock.patch.dict(os.environ, {"Super_Agent_API_KEY": "sk-test"}, clear=False):
            d = oracle.decide(req("修改文件并运行测试"), r)
        self.assertEqual(d["engine"], "agent_loop")
        self.assertEqual(d["route"], ["0", "1", "both", "all"])
        self.assertTrue(d["write_intent"])

    def test_readonly_tool_not_native_without_tools(self):
        d = oracle.decide(req("查看项目 README 和目录结构",
                              native_policy="auto",
                              permission="read-only"),
                          reg(Stub("remote", kind=bd.KIND_HYBRID,
                                   caps=("tools",))))
        self.assertNotEqual(d["engine"], "dgtf_native")

    def test_native_auto_for_readonly_research(self):
        d = oracle.decide(req("请做深度研究并给出完整报告",
                              native_policy="auto"),
                          reg(Stub("remote", kind=bd.KIND_HYBRID,
                                   caps=("tools",))))
        self.assertEqual(d["engine"], "dgtf_native")
        self.assertEqual(d["need"], "deep")

    def test_native_shadow_does_not_change_engine(self):
        d = oracle.decide(req("请做深度研究并给出完整报告",
                              native_policy="shadow"),
                          reg(Stub("remote", kind=bd.KIND_HYBRID,
                                   caps=("tools",))))
        self.assertEqual(d["engine"], "kernel_engine")
        self.assertTrue((d.get("native_shadow") or {}).get("eligible"))
        self.assertFalse((d.get("native_shadow") or {}).get("active"))

    def test_native_takeover_for_readonly_research(self):
        d = oracle.decide(req("请做深度研究并给出完整报告",
                              native_policy="takeover"),
                          reg(Stub("remote", kind=bd.KIND_HYBRID,
                                   caps=("tools",))))
        self.assertEqual(d["engine"], "dgtf_native")
        self.assertEqual(d["need"], "deep")

    def test_native_shadow_records_without_takeover(self):
        d = oracle.decide(req("请做深度研究并给出完整报告",
                              native_policy="shadow"),
                          reg(Stub("remote", kind=bd.KIND_HYBRID,
                                   caps=("tools",))))
        self.assertEqual(d["engine"], "kernel_engine")
        self.assertEqual((d.get("native_shadow") or {}).get("would_engine"),
                         "dgtf_native")
        self.assertFalse((d.get("native_shadow") or {}).get("active"))

    def test_native_takeover_does_not_hijack_write(self):
        d = oracle.decide(req("修改文件并运行测试",
                              native_policy="takeover"),
                          reg(Stub("remote", kind=bd.KIND_HYBRID,
                                   caps=("tools",))))
        self.assertNotEqual(d["engine"], "dgtf_native")

    def test_explicit_route_is_honored(self):
        d = oracle.decide(req("研究一下", route="0,1"), reg(Stub("remote")))
        self.assertEqual(d["route"], ["0", "1"])


if __name__ == "__main__":
    unittest.main()