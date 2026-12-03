# -*- coding: utf-8 -*-
import json
import os
import unittest
from unittest import mock
from dgtf_engine.sa.arch import hybrid_strategy as hs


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
        self.assertEqual(arms, ["engine", "mcp", "deterministic"])

    def test_env_disables_local_and_cloud(self):
        with mock.patch.dict(os.environ, {
                "DGTF_HYBRID_LOCAL_READY": "0",
                "DGTF_HYBRID_CLOUD_READY": "0"}):
            p = hs.plan("运行命令：echo A")
        self.assertEqual([x["arm"] for x in p["arms"]],
                         ["deterministic", "engine", "mcp"])

    def test_auto_policy_mcp_task(self):
        with mock.patch.dict(os.environ, {
                "DGTF_CLOUD_BASE_URL": "http://x/v1",
                "DGTF_HYBRID_COST_POLICY": "auto",
                "DGTF_HYBRID_MAX_LATENCY_MS": "5000"}):
            p = hs.plan("调用 MCP 工具 sa-desktop.desktop_windows")
        self.assertEqual(p["mode"], "mcp_first")
        self.assertEqual(p["resolved_policy"], "mcp_local")
        self.assertEqual(p["auto_reason"], "mcp_local_fast")

    def test_auto_policy_latency_prefers_cloud(self):
        with mock.patch.dict(os.environ, {
                "DGTF_CLOUD_BASE_URL": "http://x/v1",
                "DGTF_HYBRID_COST_POLICY": "auto",
                "DGTF_HYBRID_MAX_LATENCY_MS": "5000"}):
            p = hs.plan("运行命令：echo A")
        self.assertEqual(p["resolved_policy"], "speed")
        self.assertEqual(p["auto_reason"], "latency_target_needs_cloud")

    def test_auto_policy_token_budget_cheap(self):
        with mock.patch.dict(os.environ, {
                "DGTF_CLOUD_BASE_URL": "http://x/v1",
                "DGTF_HYBRID_COST_POLICY": "auto",
                "DGTF_HYBRID_MAX_TOKENS": "500"}):
            p = hs.plan("运行命令：echo A")
        self.assertEqual(p["resolved_policy"], "cheap")
        self.assertEqual(p["auto_reason"], "token_budget_exceeded")

    def test_mcp_arm_available(self):
        p = hs.plan("调用 MCP 工具 sa-desktop.desktop_windows")
        self.assertEqual(p["mode"], "mcp_first")
        self.assertEqual(p["first_arm"], "mcp")
        self.assertIn("mcp", [x["arm"] for x in p["arms"]])

    def test_cost_policy_cheap(self):
        with mock.patch.dict(os.environ, {
                "DGTF_CLOUD_BASE_URL": "http://x/v1",
                "DGTF_HYBRID_COST_POLICY": "cheap"}):
            p = hs.plan("运行命令：echo A")
        self.assertEqual(p["cost_policy"], "cheap")
        self.assertTrue(p["budget"]["prefer_cheap"])
        self.assertNotIn("cloud", [x["arm"] for x in p["arms"]])

    def test_cost_policy_speed(self):
        with mock.patch.dict(os.environ, {
                "DGTF_CLOUD_BASE_URL": "http://x/v1",
                "DGTF_HYBRID_COST_POLICY": "speed"}):
            p = hs.plan("运行命令：echo A")
        self.assertEqual(p["cost_policy"], "speed")
        self.assertIn("cloud", [x["arm"] for x in p["arms"]])

    def test_mcp_cost_in_budget_estimate(self):
        e = hs.estimate("调用 MCP 工具 sa-desktop.desktop_windows",
                        {"hybrid_costs": {"mcp_avg_ms": 600}})
        self.assertEqual(e["mcp_avg_ms"], 600)
        self.assertEqual(e["mcp_est_ms"], 600)

    def test_dynamic_cloud_cost(self):
        e = hs.estimate("运行命令：echo A",
                        {"hybrid_costs": {"cloud_avg_tokens": 2400}})
        self.assertEqual(e["cloud_avg_tokens"], 2400)
        self.assertGreaterEqual(e["est_tokens"], 2400)

    def test_budget_estimate(self):
        e = hs.estimate("运行命令：echo A")
        self.assertGreaterEqual(e["est_tokens"], 900)
        self.assertGreaterEqual(e["est_latency_ms"], 1)
        with mock.patch.dict(os.environ,
                             {"DGTF_CLOUD_BASE_URL": "http://x/v1"}):
            p = hs.plan("运行命令：echo A",
                        {"budget": {"max_tokens": 500}})
        self.assertEqual(p["budget"]["cloud_blocked"],
                         "token_budget_too_low")
        self.assertGreater(p["budget"]["estimate"]["est_tokens"], 500)

    def test_cheap_mode_blocks_cloud(self):
        with mock.patch.dict(os.environ,
                             {"DGTF_CLOUD_BASE_URL": "http://x/v1"}):
            p = hs.plan("运行命令：echo A", {"prefer_cheap": True})
        self.assertNotIn("cloud", [x["arm"] for x in p["arms"]])
        self.assertEqual(p["budget"]["cloud_blocked"], "prefer_cheap")

    def test_low_token_budget_blocks_cloud(self):
        with mock.patch.dict(os.environ,
                             {"DGTF_CLOUD_BASE_URL": "http://x/v1"}):
            p = hs.plan("运行命令：echo A", {"budget": {"max_tokens": 50}})
        self.assertEqual(p["budget"]["cloud_blocked"],
                         "token_budget_too_low")

    def test_cloud_unconfigured_is_not_available(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            p = hs.plan("运行命令：echo A")
        self.assertNotIn("cloud", [x["arm"] for x in p["arms"]])

    def test_cloud_configured_is_available(self):
        with mock.patch.dict(os.environ,
                             {"DGTF_CLOUD_BASE_URL": "http://x/v1"}):
            p = hs.plan("运行命令：echo A")
        self.assertIn("cloud", [x["arm"] for x in p["arms"]])

    def test_trace_hash(self):
        p = hs.plan("运行命令：echo A")
        self.assertEqual(len(p["task_hash"]), 16)
        self.assertTrue(hs.summary(p))


if __name__ == "__main__":
    unittest.main()
