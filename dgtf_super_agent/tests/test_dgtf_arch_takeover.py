# -*- coding: utf-8 -*-
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_super_agent.src import dgtf_arch
from dgtf_super_agent.src.dgtf_arch import audit, oracle


class FakeBackend(bd.BackendPort):
    kind = bd.KIND_TOOLS

    def __init__(self, answer="正常答案", name="remote"):
        self.name = name
        self._answer = answer

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer=self._answer, note="fake")


def reg(answer="正常答案"):
    r = bd.BackendRegistry()
    r.register(FakeBackend(answer=answer))
    return r


class TestTakeover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="sa_takeover_"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_process_answer_blocks_publication(self):
        out = dgtf_arch.run("你好", ctx={"run_id": "sa-takeover-proc"},
                            registry=reg("我先读取文件，然后给出答案"),
                            root=self.root)
        arch = out["arch"]
        self.assertTrue((arch.get("review") or {}).get("negative"))
        self.assertEqual(arch["audit"]["status"], "fail")
        self.assertFalse((arch.get("publication") or {}).get("published"))
        self.assertEqual(arch["stop_reason"], "audit_blocked")

    def test_plain_chat_not_flagged(self):
        out = dgtf_arch.run("你好", ctx={"run_id": "sa-takeover-plain"},
                            registry=reg("你好，这是正常回答。"), root=self.root)
        arch = out["arch"]
        self.assertFalse((arch.get("review") or {}).get("negative"))
        self.assertEqual(arch["audit"]["status"], "pass")
        self.assertTrue((arch.get("publication") or {}).get("published"))

    def test_oracle_prefers_agent_loop_for_tool_task(self):
        req = {"task": "读取 README 文件并总结", "root": ".",
               "permission": "workspace-write", "ctx": {}}
        with mock.patch.object(oracle, "_remote_key", return_value=True):
            d = oracle.decide(req, reg("ok"))
        self.assertEqual(d["engine"], "agent_loop")
        self.assertEqual(d["need"], "execute")

    def test_runtime_four_layer_check(self):
        plan = {"route": ["1"], "engine": "agent_loop",
                "decision": {"engine": "agent_loop"}}
        er = {"name": "agent_loop", "ok": True, "lanes": {"1": {"status": "done"}},
              "attempts": [{"backend": "agent_loop"}], "stop_reason": "ok"}
        rep = audit.runtime(er, plan)
        self.assertEqual(rep["status"], "pass")
        ids = [c["id"] for c in rep["checks"]]
        self.assertIn("runtime.four_layer", ids)
        bad = dict(er, lanes={})
        self.assertEqual(audit.runtime(bad, plan)["status"], "fail")

    def test_workspace_evidence_flows_into_arch(self):
        out = dgtf_arch.run("查看项目 README 和目录结构",
                            ctx={"run_id": "sa-takeover-ws",
                                 "permission": "read-only"},
                            registry=reg("这是目录说明。"), root=Path("."))
        arch = out["arch"]
        self.assertGreater(int((arch.get("retrieval") or {}).get("workspace_chars") or 0), 0)


if __name__ == "__main__":
    unittest.main()
