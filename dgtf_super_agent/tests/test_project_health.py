# -*- coding: utf-8 -*-
"""项目全域健康：worker/mission/证据/磁盘的快照判据。"""
from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from dgtf_engine.sa.autonomy import project_health as ph


class TestProjectHealth(unittest.TestCase):
    def setUp(self):
        self._http = ph._http_json
        self._port = ph._port_open
        ph._http_json = lambda *a, **k: {"ok": True, "status": 200, "data": {}}
        ph._port_open = lambda *a, **k: True

    def tearDown(self):
        ph._http_json = self._http
        ph._port_open = self._port

    def _mk(self, td):
        root = Path(td)
        m = root / "dgtf_memory"
        (m / "autonomy").mkdir(parents=True, exist_ok=True)
        (root / "docs").mkdir(parents=True, exist_ok=True)
        (root / "dgtf_memory" / "super_agent_missions").mkdir(parents=True,
                                                             exist_ok=True)
        pid = os.getpid()
        for rel in ("agent_daemon.app.pid", "app_supervisor.pid",
                    "rag_embed.pid", "tsa_lan.pid"):
            (m / rel).write_text(str(pid), encoding="utf-8")
        (m / "super_agent_mission_worker.lock").write_text(str(pid),
                                                           encoding="utf-8")
        (m / "autonomy" / "guardian_heartbeat.json").write_text(json.dumps(
            {"pid": pid, "ts": time.time(), "stopped": False}),
            encoding="utf-8")
        for rel in ("app_version_latest.json", "file_integrity_latest.json",
                    "app_audit_latest.json", "outputs_audit_latest.json",
                    "proposals_self_review_latest.json",
                    "proposals_reassess_latest.json",
                    "fast_gate_latest.json", "engine_header_latest.json",
                    "app_selftest_latest.json", "acceptance_latest.json",
                    "ui_all_views_latest.json", "ui_audit_latest.json",
                    "boot_readiness_latest.json"):
            (root / "docs" / rel).write_text(json.dumps({"ok": True}),
                                             encoding="utf-8")
        return root, m

    def _mission(self, m, mid, status, heartbeat):
        (m / "super_agent_missions" / ("mission-%s.json" % mid)).write_text(
            json.dumps({"id": "mission-" + mid, "status": status,
                        "goal": "x", "heartbeat": heartbeat,
                        "updated": heartbeat, "max_wall": 120}),
            encoding="utf-8")

    def test_healthy_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            self._mission(m, "aaa", "running", time.time())
            (m / "super_agent_missions" / ".claim.lock").write_text(
                str(os.getpid()), encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertTrue(d["ok"])
        self.assertEqual(d["anomalies"], [])
        self.assertTrue(all(w["ok"] for w in d["components"]["workers"]))

    def test_stale_mission_and_claim_lock_are_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            self._mission(m, "old", "running", time.time() - 3600)
            self._mission(m, "new", "queued", time.time())
            (m / "super_agent_missions" / ".claim.lock").write_text(
                "999999", encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        self.assertFalse(d["ok"])
        self.assertIn("mission_stale", kinds)
        # 常驻锁文件的旧 pid 不是异常
        self.assertNotIn("mission_claim_lock_stale", kinds)
        self.assertEqual(d["components"]["missions"]["stale_n"], 1)

    def test_rss_mb_current_process(self):
        if os.name == "nt":
            self.assertGreater(ph._rss_mb(os.getpid()), 0)

    def test_sa_subsystems_healthy(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            ac = m / "agent_console"
            ac.mkdir(parents=True, exist_ok=True)
            (ac / "team_tasks.json").write_text(json.dumps(
                {"schema": "x", "tasks": []}), encoding="utf-8")
            (ac / "config.json").write_text(json.dumps(
                {"mode": "super", "profile": "standard"}), encoding="utf-8")
            (ac / "sa_context_policy.json").write_text(json.dumps(
                {"schema": "x"}), encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        self.assertFalse(any(k.startswith(("workflow_", "team_tasks_",
                                          "jobs_", "subagents_",
                                          "context_policy_", "sa_config_",
                                          "approvals_", "spill_"))
                            for k in kinds))
        self.assertTrue(d["components"]["sa_subsystems"]["config"]["ok"])

    def test_sa_subsystems_stale(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            ac = m / "agent_console"
            ac.mkdir(parents=True, exist_ok=True)
            (ac / "workflow_live").mkdir()
            (ac / "workflow_live" / "j1.json").write_text(json.dumps(
                {"status": "running", "at": time.time() - 4000}),
                encoding="utf-8")
            (ac / "workflow_job_history.jsonl").write_text(
                json.dumps({"status": "failed", "at": time.time() - 4000}) + "\n",
                encoding="utf-8")
            (ac / "team_tasks.json").write_text(json.dumps(
                {"tasks": [{"status": "in_progress",
                            "updated": time.time() - 4000}]}),
                encoding="utf-8")
            (ac / "config.json").write_text("not-json", encoding="utf-8")
            (ac / "sa_context_policy.json").write_text(
                "not-json", encoding="utf-8")
            (m / "autonomy" / "approvals.json").write_text(json.dumps(
                {"items": [{"status": "pending"}]}), encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        for k in ("workflow_stale", "team_tasks_stale",
                  "approvals_pending", "sa_config_invalid",
                  "context_policy_invalid"):
            self.assertIn(k, kinds)

    def test_rag_worker_port_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "rag_embed.pid").write_text("999999", encoding="utf-8")
            old = ph._port_open
            ph._port_open = lambda *a, **k: True
            try:
                w = ph._worker(root, "rag_embed",
                               "dgtf_memory/rag_embed.pid")
            finally:
                ph._port_open = old
        self.assertTrue(w["ok"])
        self.assertEqual(w["note"], "port_open")

    def test_app_cpu_high_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "autonomy" / "guard.json").write_text(
                json.dumps({"app_pid": os.getpid()}), encoding="utf-8")
            old = ph._cpu_pct
            ph._cpu_pct = lambda pid: 95.0
            try:
                d = ph.snapshot(td, {"app": {"ok": True},
                                     "dsh": {"ok": True},
                                     "architecture": {"ok": True}}, force=True)
            finally:
                ph._cpu_pct = old
        self.assertIn("app_cpu_high",
                      {a.get("kind") for a in d["anomalies"]})
        self.assertEqual(d["components"]["app"]["cpu_pct"], 95.0)

    def test_app_flapping_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "autonomy").mkdir(parents=True, exist_ok=True)
            (m / "autonomy" / "guard.json").write_text(json.dumps({
                "app_pid_changes_1h": 4, "app_outages_1h": 1,
                "app_flapping": True, "external_app_pid_changes": 4,
                "app_pid_changes": 29, "app_outages": 11}),
                encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertIn("app_flapping",
                      {a.get("kind") for a in d["anomalies"]})
        self.assertTrue(d["components"]["restarts"]["flapping"])

    def test_app_restart_hot_is_high(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "autonomy").mkdir(parents=True, exist_ok=True)
            (m / "autonomy" / "guard.json").write_text(json.dumps({
                "app_pid_changes_1h": 9, "app_outages_1h": 2,
                "app_flapping": True, "external_app_pid_changes": 8,
                "app_pid_changes": 40, "app_outages": 12}),
                encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        self.assertIn("app_restart_hot", kinds)
        self.assertFalse(d["ok"])

    def test_headless_automation_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "autonomy").mkdir(parents=True, exist_ok=True)
            (m / "autonomy" / "guard.json").write_text(json.dumps({
                "headless_count": 2, "bge_procs": 4,
                "automation_scan_ts": time.time()}), encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        self.assertIn("headless_automation", kinds)
        self.assertIn("bge_duplicate", kinds)
        self.assertEqual(d["components"]["restarts"]["headless_count"], 2)
        self.assertEqual(d["components"]["restarts"]["bge_procs"], 4)

    def test_selenium_automation_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "autonomy").mkdir(parents=True, exist_ok=True)
            (m / "autonomy" / "guard.json").write_text(json.dumps({
                "selenium_procs": 2,
                "automation_scan_ts": time.time()}), encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        self.assertIn("selenium_automation", kinds)
        self.assertEqual(d["components"]["restarts"]["selenium_procs"], 2)

    def test_version_drift_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (root / "docs" / "app_version_latest.json").write_text(
                json.dumps({"ok": True, "version": "9.9.9"}),
                encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True, "version": "2.0.0"},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertIn("app_version_drift",
                      {a.get("kind") for a in d["anomalies"]})

    def test_stale_open_action_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "improvement_actions.jsonl").write_text(
                json.dumps({"id": "a1", "status": "open",
                            "action": "x",
                            "created": time.time() - 8 * 86400},
                           ensure_ascii=False) + "\n",
                encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertIn("actions_stale",
                      {a.get("kind") for a in d["anomalies"]})
        self.assertEqual(d["components"]["actions"]["open"], 1)

    def test_external_automation_action_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "improvement_actions.jsonl").write_text(
                json.dumps({"id": "g1", "status": "open",
                            "signature": "guardian:headless_automation",
                            "action": "x",
                            "at": time.time() - 4000}) + "\n",
                encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        self.assertIn("external_automation_unresolved", kinds)
        self.assertEqual(d["components"]["actions"]["open_external"], 1)

    def test_dsh_recovery_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "dsh_recovery_state.json").write_text(json.dumps(
                {"last": {"ok": False, "reason": "recover_timeout",
                          "at": time.time()}}), encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        self.assertIn("dsh_recovery_failed", kinds)

    def test_slow_local_service_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            ph._http_json = lambda *a, **k: {
                "ok": True, "status": 200, "latency_ms": 2500, "data": {}}
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertIn("service_slow",
                      {a.get("kind") for a in d["anomalies"]})

    def test_app_health_busy_is_not_degraded(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            d = ph.snapshot(td, {"app": {
                "ok": True, "version": "2.15.34", "health_ok": False,
                "health_busy": True, "local_chain_ok": True,
                "failed_checks": [], "busy_checks": ["dsh_web"],
                "warnings": 1, "stale": False},
                "dsh": {"ok": True},
                "architecture": {"ok": True}}, force=True)
        self.assertNotIn("app_health_degraded",
                         {a.get("kind") for a in d["anomalies"]})
        self.assertEqual(d["components"]["app"]["busy_checks"], ["dsh_web"])

    def test_app_health_fields_are_exposed(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            d = ph.snapshot(td, {"app": {
                "ok": True, "version": "2.15.32", "health_ok": False,
                "local_chain_ok": False, "failed_checks": ["outputs_dir"],
                "warnings": 2, "stale": True},
                "dsh": {"ok": True},
                "architecture": {"ok": True}}, force=True)
        kinds = {a.get("kind") for a in d["anomalies"]}
        self.assertIn("local_chain_degraded", kinds)
        self.assertIn("app_health_degraded", kinds)
        self.assertIn("app_health_stale", kinds)
        self.assertFalse(d["components"]["app"]["local_chain_ok"])
        self.assertEqual(d["components"]["app"]["failed_checks"],
                         ["outputs_dir"])

    def test_queue_stall_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            _fake = [{"id": "q-1", "status": "queued",
                      "created_at": time.time() - 1200}]
            with patch("dgtf_app.engine_runner.list_tasks",
                       return_value=_fake):
                d = ph.snapshot(td, {"app": {"ok": True},
                                     "dsh": {"ok": True},
                                     "architecture": {"ok": True}}, force=True)
        self.assertIn("queue_stalled",
                      {a.get("kind") for a in d["anomalies"]})
        self.assertEqual(d["components"]["queue"]["queued"], 1)

    def test_failed_audit_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (root / "docs" / "app_audit_latest.json").write_text(
                json.dumps({"ok": False, "fails": ["x"]}), encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertIn("evidence_failed",
                      {a.get("kind") for a in d["anomalies"]})

    def test_blocked_circuit_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            self._mission(m, "cb", "blocked", time.time())
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertIn("mission_circuit_open",
                      {a.get("kind") for a in d["anomalies"]})

    def test_queued_mission_without_worker_needs_worker(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "super_agent_mission_worker.lock").write_text(
                "999999", encoding="utf-8")
            self._mission(m, "q", "queued", time.time())
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertIn("mission_worker_needed",
                      {a.get("kind") for a in d["anomalies"]})

    def test_missing_worker_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root, m = self._mk(td)
            (m / "agent_daemon.app.pid").write_text("999999",
                                                    encoding="utf-8")
            d = ph.snapshot(td, {"app": {"ok": True},
                                 "dsh": {"ok": True},
                                 "architecture": {"ok": True}}, force=True)
        self.assertIn("worker_down",
                      {a.get("kind") for a in d["anomalies"]})


if __name__ == "__main__":
    unittest.main()
