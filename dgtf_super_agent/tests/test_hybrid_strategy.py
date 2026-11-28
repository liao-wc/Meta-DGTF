# -*- coding: utf-8 -*-
import json
import os
import unittest
from unittest import mock
from dgtf_super_agent.src.dgtf_arch import hybrid_strategy as hs


class TestHybridStrategy(unittest.TestCase):
    def test_deterministic_first(self):
        p = hs.plan("运行命令：echo A")
        self.assertEqual(p["mode"], "deterministic_first")
        self.assertEqual(p["first_arm"], "deterministic")
        self.assertIn("evidence_sufficient", json.dumps(p["stop"], ensure_ascii=False))

    def test_evidence_first(self):
        p = hs.plan("写报告", {}, {"dnt": {"state": "undecided"},
                                     "evidence": []})
        self.assertEqual(p["mode"], "evidence_first")
        self.assertEqual(p["stop"]["rule"], "evidence_before_write")

    def test_local_first(self):
        p = hs.plan("研究这个机制")
        self.assertEqual(p["mode"], "local_first")
        self.assertIn("local", [x["arm"] for x in p["arms"]])

    def test_cloud_last(self):
        p = hs.plan("研究方案", {"local_ready": False, "cloud_ready": False})
        arms = [x["arm"] for x in p["arms"]]
        self.assertEqual(arms, ["engine", "deterministic"])

    def test_env_disables_local_and_cloud(self):
        with mock.patch.dict(os.environ, {
                "DGTF_HYBRID_LOCAL_READY": "0",
                "DGTF_HYBRID_CLOUD_READY": "0"}):
            p = hs.plan("运行命令：echo A")
        self.assertEqual([x["arm"] for x in p["arms"]],
                         ["deterministic", "engine"])

    def test_trace_hash(self):
        p = hs.plan("运行命令：echo A")
        self.assertEqual(len(p["task_hash"]), 16)
        self.assertTrue(hs.summary(p))


if __name__ == "__main__":
    unittest.main()
