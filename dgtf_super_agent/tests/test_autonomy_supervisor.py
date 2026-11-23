# -*- coding: utf-8 -*-
"""外围自主层对 11 层与 App 的守护职责。"""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_super_agent.src.autonomy.goal_store import GoalStore
from dgtf_super_agent.src.autonomy import guard as guard_mod
from dgtf_super_agent.src.autonomy.guard import ROLE, status, supervise
from dgtf_super_agent.src.autonomy.policy import Policy
from dgtf_super_agent.src.autonomy.sensors import collect


class TestArchitectureSensors(unittest.TestCase):
    def test_failed_11_layer_run_is_detected(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "dgtf_memory" / "super_agent_runs" / "sa-test"
            d.mkdir(parents=True)
            (d / "run.json").write_text(json.dumps({
                "run_id": "sa-test", "status": "fail",
                "layers": [{"layer": "7", "status": "error"}],
                "audit": {"status": "fail"},
                "publication": {"published": False},
                "acceptance": {"status": "fail"},
            }), encoding="utf-8")
            s = collect(td, check_app=False)
        arch = s.get("architecture") or {}
        self.assertFalse(arch.get("ok"))
        kinds = {a.get("kind") for a in arch.get("anomalies") or []}
        self.assertIn("arch_run_failed", kinds)
        self.assertIn("arch_layer_error", kinds)
        self.assertIn("arch_publish_blocked", kinds)


class TestOuterGuard(unittest.TestCase):
    def test_app_restart_is_cooldowned_and_arch_is_escalated(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {
                "app": {"ok": False, "error": "connection refused",
                        "port_open": False},
                "architecture": {"ok": False,
                                 "anomalies": [{"kind": "arch_run_failed",
                                                "detail": "latest"}]},
            }
            calls = []

            def launch(root):
                calls.append(str(root))
                return {"ok": True, "pid": 1234}

            g1 = supervise(td, sensors, launcher=launch, cooldown_s=300)
            g2 = supervise(td, sensors, launcher=launch, cooldown_s=300)
        self.assertEqual(len(calls), 1)
        acts1 = [a.get("action") for a in g1.get("actions") or []]
        acts2 = [a.get("action") for a in g2.get("actions") or []]
        self.assertIn("restart_app", acts1)
        self.assertIn("arch_repair_required", acts1)
        self.assertNotIn("restart_app", acts2)


class TestChiefGuardian(unittest.TestCase):
    def test_role_and_lease_are_written(self):
        with tempfile.TemporaryDirectory() as td:
            supervise(td, {"app": {"ok": True}, "architecture": {"ok": True}},
                      cooldown_s=300)
            snap = status(td)
            self.assertEqual(snap["role"], ROLE)
            self.assertTrue(snap["online"])
            self.assertGreater(snap["heartbeat_ts"], 0)
            self.assertGreater(snap["lease_until"], snap["heartbeat_ts"])
            self.assertFalse(snap["degraded"])

    def test_restart_storm_degrades_and_stops_restarting(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": False, "error": "down",
                               "port_open": False},
                       "architecture": {"ok": True, "anomalies": []}}
            calls = []

            def launch(root):
                calls.append(1)
                return {"ok": True, "pid": 4321}

            reports = []
            for _ in range(7):
                reports.append(supervise(td, sensors, launcher=launch,
                                         cooldown_s=0, repair_enabled=True))
            self.assertEqual(len(calls), 5)
            self.assertTrue(reports[-1]["degraded"])
            acts = [a.get("action") for a in reports[-1].get("actions") or []]
            self.assertNotIn("restart_app", acts)
            events = (Path(td) / "dgtf_memory" / "autonomy" /
                      "guard_events.jsonl").read_text(encoding="utf-8")
            self.assertIn("escalate", events)
            self.assertIn("restart_app", events)

    def test_outage_ledger_counts_down_and_up(self):
        with tempfile.TemporaryDirectory() as td:
            down = {"app": {"ok": False, "error": "down",
                            "port_open": False}}
            up = {"app": {"ok": True}}
            supervise(td, down, cooldown_s=9999, repair_enabled=False)
            supervise(td, up, cooldown_s=9999)
            snap = status(td)
            self.assertEqual(snap["app_outages"], 1)
            self.assertIsNotNone(snap["last_outage_s"])
            events = (Path(td) / "dgtf_memory" / "autonomy" /
                      "guard_events.jsonl").read_text(encoding="utf-8")
            self.assertIn("app_down", events)
            self.assertIn("app_up", events)

    def test_app_pid_change_is_tracked(self):
        def _fake(pid):
            if int(pid) == 222:
                return {"ProcessId": 222, "ParentProcessId": 999,
                        "Name": "pythonw.exe",
                        "CommandLine": "pythonw dgtf_app/server.py --port 8765",
                        "CreationDate": "/Date(2000)/"}
            if int(pid) == 999:
                return {"ProcessId": 999, "Name": "powershell.exe",
                        "CommandLine": "Stop-Process 8765; Start-Process pythonw server.py",
                        "CreationDate": "/Date(1000)/"}
            return {}

        with tempfile.TemporaryDirectory() as td:
            old = guard_mod._process_info
            guard_mod._process_info = _fake
            try:
                supervise(td, {"app": {"ok": True, "pid": 111}},
                          cooldown_s=9999)
                supervise(td, {"app": {"ok": True, "pid": 222}},
                          cooldown_s=9999)
            finally:
                guard_mod._process_info = old
            snap = status(td)
            self.assertEqual(snap["app_pid"], 222)
            self.assertEqual(snap["app_pid_changes"], 1)
            self.assertEqual(snap["external_app_pid_changes"], 1)
            self.assertEqual(snap["external_pid_changes_1h"], 1)
            events = (Path(td) / "dgtf_memory" / "autonomy" /
                      "guard_events.jsonl").read_text(encoding="utf-8")
            self.assertIn("app_pid_changed", events)
            self.assertIn('"external": true', events)
            self.assertEqual(snap["last_external_app_source"]["ppid"], 999)
            self.assertIn("Start-Process",
                          snap["last_external_app_source"]["parent_cmd"])

    def test_app_flapping_metric(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(4)]
            st["app_outage_history"] = [now - 60]
            guard_mod._save_state(root, st)
            supervise(td, {"app": {"ok": True, "pid": 123}},
                      cooldown_s=9999)
            snap = status(td)
            self.assertEqual(snap["app_pid_changes_1h"], 4)
            self.assertEqual(snap["app_outages_1h"], 1)
            self.assertTrue(snap["app_flapping"])
            events = (Path(td) / "dgtf_memory" / "autonomy" /
                      "guard_events.jsonl").read_text(encoding="utf-8")
            self.assertIn("app_flapping", events)
            alerts = (Path(td) / "dgtf_memory" / "autonomy" /
                      "alerts.jsonl").read_text(encoding="utf-8")
            self.assertIn("app_flapping", alerts)
            self.assertGreaterEqual(snap["alerts_total"], 1)

    def test_pid_reuse_parent_is_discarded(self):
        def _fake(pid):
            if int(pid) == 222:
                return {"ProcessId": 222, "ParentProcessId": 999,
                        "CreationDate": "/Date(2000)/"}
            if int(pid) == 999:
                return {"ProcessId": 999, "Name": "powershell.exe",
                        "CommandLine": "pytest ...",
                        "CreationDate": "/Date(3000)/"}
            return {}

        with tempfile.TemporaryDirectory() as td:
            old = guard_mod._process_info
            guard_mod._process_info = _fake
            try:
                supervise(td, {"app": {"ok": True, "pid": 111}},
                          cooldown_s=9999)
                supervise(td, {"app": {"ok": True, "pid": 222}},
                          cooldown_s=9999)
            finally:
                guard_mod._process_info = old
            src = status(td)["last_external_app_source"]
            self.assertEqual(src["ppid"], 999)
            self.assertEqual(src["parent_name"], "")
            self.assertEqual(src["parent_cmd"], "")

    def test_sustained_flapping_alert(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(4)]
            st["app_flapping"] = True
            st["last_flap_alert_ts"] = now - 2000
            guard_mod._save_state(root, st)
            supervise(td, {"app": {"ok": True, "pid": 123}},
                      cooldown_s=9999, automation_scanner=lambda: {})
            snap = status(td)
            alerts = (root / "dgtf_memory" / "autonomy" /
                      "alerts.jsonl").read_text(encoding="utf-8")
            self.assertIn("app_flapping_sustained", alerts)
            self.assertGreaterEqual(snap["flapping_alerts"], 1)

    def test_hot_churn_restart_grace(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(8)]
            st["app_down_since"] = now
            st["app_pid"] = 111
            st["app_flapping"] = True
            guard_mod._save_state(root, st)
            calls = []
            down = {"app": {"ok": False, "error": "down", "pid": 111,
                            "port_open": False}}
            supervise(td, down, cooldown_s=0, repair_enabled=True,
                      launcher=lambda r: calls.append(1) or {"ok": True},
                      automation_scanner=lambda: {})
            self.assertEqual(calls, [])
            st = guard_mod._load_state(root)
            st["app_down_since"] = now - 10
            guard_mod._save_state(root, st)
            supervise(td, down, cooldown_s=0, repair_enabled=True,
                      launcher=lambda r: calls.append(1) or {"ok": True},
                      automation_scanner=lambda: {})
            self.assertEqual(len(calls), 1)

    def test_automation_scan_alerts_headless_and_bge(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(4)]
            st["app_flapping"] = True
            guard_mod._save_state(root, st)
            scan = {"headless": [{"pid": 9, "parent": 1,
                                  "name": "msedge.exe",
                                  "cmd": "--headless"}],
                    "bge_procs": 4}
            g = supervise(td, {"app": {"ok": True, "pid": 123}},
                          cooldown_s=9999,
                          automation_scanner=lambda: scan)
            self.assertEqual(g["state"]["headless_count"], 1)
            self.assertEqual(g["state"]["bge_procs"], 4)
            text = (root / "dgtf_memory" / "autonomy" /
                    "alerts.jsonl").read_text(encoding="utf-8")
            self.assertIn("headless_automation", text)
            self.assertIn("bge_duplicate", text)
            acts = (root / "dgtf_memory" /
                    "improvement_actions.jsonl").read_text(encoding="utf-8")
            self.assertIn("guardian:headless_automation", acts)
            self.assertIn("guardian:bge_duplicate", acts)

    def test_headless_action_created_even_when_alert_cooldown(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(4)]
            st["app_flapping"] = True
            st["last_headless_alert"] = now  # 告警冷却中
            guard_mod._save_state(root, st)
            scan = {"headless": [{"pid": 9, "parent": 1,
                                  "name": "msedge.exe",
                                  "cmd": "--headless"}],
                    "bge_procs": 2}
            supervise(td, {"app": {"ok": True, "pid": 123}},
                      cooldown_s=9999,
                      automation_scanner=lambda: scan)
            acts = (root / "dgtf_memory" /
                    "improvement_actions.jsonl").read_text(encoding="utf-8")
            self.assertIn("guardian:headless_automation", acts)

    def test_scan_interval_adaptive_when_headless_seen(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(4)]
            st["app_flapping"] = True
            st["headless_count"] = 1
            st["automation_scan_ts"] = now - 120
            guard_mod._save_state(root, st)
            calls = []
            supervise(td, {"app": {"ok": True, "pid": 123}},
                      cooldown_s=9999,
                      automation_scanner=lambda: calls.append(1) or {})
            self.assertEqual(len(calls), 1)

    def test_headless_action_auto_resolved_after_quiet(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            (root / "dgtf_memory").mkdir(parents=True, exist_ok=True)
            (root / "dgtf_memory" / "improvement_actions.jsonl").write_text(
                json.dumps({"id": "g1",
                            "signature": "guardian:headless_automation",
                            "action": "x", "status": "open",
                            "at": now - 3600}) + "\n",
                encoding="utf-8")
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(4)]
            st["app_flapping"] = True
            st["last_headless_seen"] = now - 2000
            st["automation_scan_ts"] = 0
            guard_mod._save_state(root, st)
            supervise(td, {"app": {"ok": True, "pid": 123}},
                      cooldown_s=9999, automation_scanner=lambda: {})
            row = json.loads((root / "dgtf_memory" /
                              "improvement_actions.jsonl").read_text(
                                  encoding="utf-8").strip().splitlines()[-1])
            self.assertEqual(row["status"], "done")
            self.assertEqual(row.get("resolved_by"), "guardian_auto")

    def test_scan_runs_for_bge_duplicate_without_flapping(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_flapping"] = False
            st["bge_procs"] = 4
            st["automation_scan_ts"] = now - 400
            guard_mod._save_state(root, st)
            calls = []
            supervise(td, {"app": {"ok": True, "pid": 123}},
                      cooldown_s=9999,
                      automation_scanner=lambda: calls.append(1) or {})
            self.assertEqual(len(calls), 1)

    def test_scan_runs_for_open_action_without_flapping(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            (root / "dgtf_memory").mkdir(parents=True, exist_ok=True)
            (root / "dgtf_memory" / "improvement_actions.jsonl").write_text(
                json.dumps({"id": "g1",
                            "signature": "guardian:headless_automation",
                            "action": "x", "status": "open",
                            "at": now - 3600}) + "\n",
                encoding="utf-8")
            st = guard_mod._load_state(root)
            st["app_flapping"] = False
            st["last_headless_seen"] = now - 2000
            st["automation_scan_ts"] = 0
            guard_mod._save_state(root, st)
            supervise(td, {"app": {"ok": True, "pid": 123}},
                      cooldown_s=9999, automation_scanner=lambda: {})
            row = json.loads((root / "dgtf_memory" /
                              "improvement_actions.jsonl").read_text(
                                  encoding="utf-8").strip().splitlines()[-1])
            self.assertEqual(row["status"], "done")

    def test_auto_enter_new_version_restarts_once(self):
        with tempfile.TemporaryDirectory() as td:
            calls = []
            vc = lambda r: {"ok": True, "available": True,
                            "current": "1.0.0", "latest": "1.0.1"}
            rc = lambda r: calls.append(1) or {"ok": True, "status": 200,
                                               "data": {}}
            root = Path(td)
            st0 = guard_mod._load_state(root)
            st0["evidence_refresh_ts"] = {
                "docs/app_version_latest.json": time.time()}
            guard_mod._save_state(root, st0)
            g = supervise(td, {"app": {"ok": True, "pid": 1}},
                          cooldown_s=9999, version_client=vc,
                          restart_client=rc)
            self.assertEqual(len(calls), 1)
            self.assertIn("auto_enter_version",
                          [a.get("action") for a in g.get("actions") or []])
            _st = guard_mod._load_state(root)
            self.assertEqual(_st.get("version_enters") or 0, 0)
            self.assertEqual(_st["version_enter_pending"].get("to"), "1.0.1")
            # 模拟 App 已完成重启进入新版本：下一轮确认
            _st["last_version_check"] = 0
            guard_mod._save_state(root, _st)
            confirm = []
            vc2 = lambda r: {"ok": True, "available": False,
                             "current": "1.0.1", "latest": "1.0.1"}
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, version_client=vc2,
                      restart_client=lambda r: confirm.append(1) or {"ok": True})
            self.assertEqual(confirm, [])
            _st = guard_mod._load_state(root)
            self.assertEqual(_st.get("version_enters") or 0, 1)
            self.assertEqual(_st.get("version_enter_pending") or {}, {})
            self.assertEqual(_st["evidence_refresh_ts"][
                "docs/app_version_latest.json"], 0.0)

    def test_auto_enter_backend_change_same_version(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            calls = []
            vc = lambda r: {"ok": True, "available": True,
                            "current": "1.0.0", "latest": "1.0.0",
                            "backend_changed": True}
            rc = lambda r: calls.append(1) or {"ok": True, "status": 200,
                                               "data": {}}
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, version_client=vc,
                      restart_client=rc)
            self.assertEqual(len(calls), 1)
            st = guard_mod._load_state(root)
            self.assertEqual(st["version_enter_pending"].get("kind"),
                             "backend")
            st["last_version_check"] = 0
            guard_mod._save_state(root, st)
            vc2 = lambda r: {"ok": True, "available": True,
                             "current": "1.0.0", "latest": "1.0.0",
                             "backend_changed": False}
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, version_client=vc2,
                      restart_client=lambda r: calls.append(1) or {"ok": True})
            st = guard_mod._load_state(root)
            self.assertEqual(st.get("version_enters") or 0, 1)
            self.assertEqual(st.get("version_enter_pending") or {}, {})

    def test_auto_enter_busy_retries_short_cooldown(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            calls = []
            vc = lambda r: {"ok": True, "available": True,
                            "current": "1.0.0", "latest": "1.0.1"}
            rc = lambda r: calls.append(1) or {
                "ok": False, "status": 409,
                "data": {"busy": True, "active": 1}}
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, version_client=vc,
                      restart_client=rc)
            self.assertEqual(len(calls), 1)
            now = time.time()
            st = guard_mod._load_state(root)
            self.assertEqual(st.get("version_busy_retries"), 1)
            _remain = guard_mod.VERSION_ENTER_COOLDOWN_S - (
                now - float(st["last_version_enter"]))
            self.assertLessEqual(_remain, 40.0)
            st["last_version_check"] = 0
            st["last_version_enter"] = 0
            guard_mod._save_state(root, st)
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, version_client=vc,
                      restart_client=rc)
            self.assertEqual(len(calls), 2)

    def test_auto_enter_deferred_while_hot(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(9)]
            st["app_flapping"] = True
            guard_mod._save_state(root, st)
            calls = []
            vc = lambda r: {"ok": True, "available": True,
                            "current": "1.0.0", "latest": "1.0.1"}
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, version_client=vc,
                      restart_client=lambda r: calls.append(1) or {"ok": True},
                      automation_scanner=lambda: {})
            self.assertEqual(calls, [])
            st = guard_mod._load_state(root)
            self.assertEqual(st.get("version_deferred_to"), "1.0.1")

    def test_auto_enter_skips_current_latest(self):
        with tempfile.TemporaryDirectory() as td:
            calls = []
            vc = lambda r: {"ok": True, "available": False,
                            "current": "1.0.0", "latest": "1.0.0"}
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, version_client=vc,
                      restart_client=lambda r: calls.append(1) or {"ok": True})
            self.assertEqual(calls, [])

    def test_parse_automation_rows_detects_driver(self):
        old = guard_mod._process_info
        guard_mod._process_info = lambda pid: {}
        try:
            d = guard_mod._parse_automation_rows([
                {"ProcessId": 1, "ParentProcessId": 2,
                 "Name": "msedgedriver.exe",
                 "CommandLine": "msedgedriver.exe --port=1"},
                {"ProcessId": 3, "ParentProcessId": 4,
                 "Name": "msedge.exe",
                 "CommandLine": "msedge --headless"},
                {"ProcessId": 5, "ParentProcessId": 6,
                 "Name": "python.exe",
                 "CommandLine": "python rag_embed_service.py"},
                {"ProcessId": 7, "ParentProcessId": 8,
                 "Name": "powershell.exe",
                 "CommandLine": "powershell -Command msedgedriver scan"}])
        finally:
            guard_mod._process_info = old
        self.assertEqual(len(d["drivers"]), 1)
        self.assertEqual(len(d["headless"]), 1)
        self.assertEqual(d["bge_procs"], 1)

    def test_automation_scan_drivers_only_creates_action(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(4)]
            st["app_flapping"] = True
            guard_mod._save_state(root, st)
            scan = {"headless": [],
                    "drivers": [{"pid": 1, "parent": 2,
                                 "name": "msedgedriver.exe",
                                 "cmd": "msedgedriver.exe --port=1"}],
                    "bge_procs": 2}
            g = supervise(td, {"app": {"ok": True, "pid": 123}},
                          cooldown_s=9999,
                          automation_scanner=lambda: scan)
            self.assertEqual(g["state"]["selenium_procs"], 1)
            acts = (root / "dgtf_memory" /
                    "improvement_actions.jsonl").read_text(encoding="utf-8")
            self.assertIn("guardian:headless_automation", acts)

    def test_hot_churn_creates_rate_limit_action(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["app_pid_change_history"] = [now - 60 * i for i in range(9)]
            st["app_flapping"] = True
            guard_mod._save_state(root, st)
            supervise(td, {"app": {"ok": True, "pid": 123}},
                      cooldown_s=9999, automation_scanner=lambda: {})
            acts = (root / "dgtf_memory" /
                    "improvement_actions.jsonl").read_text(encoding="utf-8")
            self.assertIn("guardian:restart_rate_limit", acts)
            st = guard_mod._load_state(root)
            self.assertGreater(float(st.get("last_rate_limit_action") or 0), 0)

    def test_restart_rate_limit_action_auto_resolved(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "dgtf_memory").mkdir(parents=True, exist_ok=True)
            (root / "dgtf_app").mkdir(parents=True, exist_ok=True)
            (root / "dgtf_app" / "server.py").write_text(
                "# DGTF_RESTART_LIMIT marker\nprint('x')\n",
                encoding="utf-8")
            (root / "dgtf_memory" / "improvement_actions.jsonl").write_text(
                json.dumps({"id": "r1",
                            "signature": "guardian:restart_rate_limit",
                            "action": "x", "status": "open",
                            "at": time.time() - 600}) + "\n",
                encoding="utf-8")
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, automation_scanner=lambda: {})
            row = json.loads((root / "dgtf_memory" /
                              "improvement_actions.jsonl").read_text(
                                  encoding="utf-8").strip().splitlines()[-1])
            self.assertEqual(row["status"], "done")
            self.assertEqual(row.get("resolved_by"), "guardian_auto")

    def test_restart_rate_limit_action_quiet_resolved(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            (root / "dgtf_memory").mkdir(parents=True, exist_ok=True)
            (root / "dgtf_memory" / "improvement_actions.jsonl").write_text(
                json.dumps({"id": "r1",
                            "signature": "guardian:restart_rate_limit",
                            "action": "x", "status": "open",
                            "at": now - 5000}) + "\n",
                encoding="utf-8")
            st = guard_mod._load_state(root)
            st["last_restart_hot_seen"] = now - 4000
            guard_mod._save_state(root, st)
            supervise(td, {"app": {"ok": True, "pid": 1}},
                      cooldown_s=9999, automation_scanner=lambda: {})
            row = json.loads((root / "dgtf_memory" /
                              "improvement_actions.jsonl").read_text(
                                  encoding="utf-8").strip().splitlines()[-1])
            self.assertEqual(row["status"], "done")

    def test_autopilot_cycle_runs_in_patrol(self):
        with tempfile.TemporaryDirectory() as td:
            calls = []
            g = supervise(
                td, {"app": {"ok": True, "pid": 1}},
                cooldown_s=9999,
                autopilot_client=lambda r: calls.append(1) or {
                    "ok": True, "started": True})
            supervise(
                td, {"app": {"ok": True, "pid": 1}},
                cooldown_s=9999,
                autopilot_client=lambda r: calls.append(1) or {
                    "ok": True, "started": True})
            self.assertEqual(len(calls), 1)
            self.assertIn("autopilot_cycle",
                          [a.get("action") for a in g.get("actions") or []])
            self.assertEqual(g["state"]["autopilot_cycles"], 1)

    def test_chief_restart_pid_change_is_not_external(self):
        with tempfile.TemporaryDirectory() as td:
            down = {"app": {"ok": False, "error": "down", "pid": 111,
                            "port_open": False}}
            up = {"app": {"ok": True, "pid": 222}}
            supervise(td, down, cooldown_s=0, repair_enabled=True,
                      launcher=lambda r: {"ok": True})
            supervise(td, up, cooldown_s=9999)
            snap = status(td)
            self.assertEqual(snap["app_pid_changes"], 1)
            self.assertEqual(snap["external_app_pid_changes"], 0)

    def test_recovery_resets_degraded(self):
        with tempfile.TemporaryDirectory() as td:
            down = {"app": {"ok": False, "error": "down",
                            "port_open": False}}
            up = {"app": {"ok": True}}
            for _ in range(6):
                supervise(td, down, launcher=lambda r: {"ok": True},
                          cooldown_s=0, repair_enabled=True)
            self.assertTrue(status(td)["degraded"])
            supervise(td, up, cooldown_s=0)
            snap = status(td)
            self.assertFalse(snap["degraded"])
            self.assertEqual(snap["app_attempts"], 0)


class TestArchitecturePolicy(unittest.TestCase):
    def test_arch_failure_creates_repair_goal(self):
        with tempfile.TemporaryDirectory() as td:
            store = GoalStore(td)
            p = Policy(td)
            rows = p.propose(store, {
                "anomalies": [{"kind": "arch_run_failed",
                               "detail": "latest"}],
            })
        self.assertTrue(rows)
        self.assertIn("11 层", rows[0]["title"])


    def test_port_open_busy_does_not_restart_app(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": False, "error": "health timeout",
                               "port_open": True},
                       "architecture": {"ok": True, "anomalies": []}}
            calls = []
            g = supervise(td, sensors, cooldown_s=0, repair_enabled=True,
                          launcher=lambda r: calls.append(1) or {"ok": True})
            self.assertEqual(calls, [])
            self.assertEqual(g["state"]["app_busy_ticks"], 1)
            self.assertTrue(g["state"]["app_port_open"])

    def test_dsh_rpc_timeout_does_not_restart_gui(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "dsh": {"ok": False, "port_ok": True,
                               "state": "not_dsh"},
                       "architecture": {"ok": True, "anomalies": []}}
            calls = []
            supervise(td, sensors, cooldown_s=0, repair_enabled=True,
                      dsh_launcher=lambda r: calls.append(1) or {"ok": True})
            self.assertEqual(calls, [])

    def test_next_interval_adaptive(self):
        self.assertEqual(guard_mod.next_interval(15, {}), 15)
        self.assertEqual(guard_mod.next_interval(15, {"degraded": True}), 5)
        self.assertEqual(guard_mod.next_interval(
            15, {"state": {"app_flapping": True}}), 5)
        self.assertEqual(guard_mod.next_interval(
            15, {"state": {"app_down": True}}), 5)
        self.assertEqual(guard_mod.next_interval(
            15, {"project_ok": False}), 10)
        self.assertEqual(guard_mod.next_interval(
            15, {"project_ok": True,
                 "project_anomalies": ["mission_circuit_open"]}), 15)

    def test_local_llm_down_triggers_repair_once(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True, "anomalies": [
                           {"kind": "local_llm_down", "severity": "med"}]}}
            calls = []
            g = supervise(td, sensors, cooldown_s=9999,
                          local_llm_launcher=lambda r: calls.append(1) or {"ok": True, "pid": 1})
            supervise(td, sensors, cooldown_s=9999,
                      local_llm_launcher=lambda r: calls.append(1) or {"ok": True, "pid": 1})
            self.assertEqual(len(calls), 1)
            self.assertIn("repair_local_llm",
                          [a.get("action") for a in g.get("actions") or []])
            self.assertEqual(g["state"]["local_llm_repairs"], 1)

    def test_bge_down_triggers_repair_once(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True,
                                   "components": {"workers": []},
                                   "anomalies": [
                                       {"kind": "bge_down",
                                        "severity": "low"}]}}
            calls = []
            g = supervise(td, sensors, cooldown_s=9999,
                          bge_launcher=lambda r: calls.append(1) or {"ok": True, "pid": 1},
                          bge_probe=lambda: False)
            supervise(td, sensors, cooldown_s=9999,
                      bge_launcher=lambda r: calls.append(1) or {"ok": True, "pid": 1},
                      bge_probe=lambda: False)
            self.assertEqual(len(calls), 1)
            self.assertIn("repair_bge",
                          [a.get("action") for a in g.get("actions") or []])
            self.assertEqual(g["state"]["bge_repairs"], 1)

    def test_bge_repair_skipped_when_rag_worker_alive(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True,
                                   "components": {"workers": [
                                       {"name": "rag_embed", "ok": True}]},
                                   "anomalies": [
                                       {"kind": "bge_down",
                                        "severity": "low"}]}}
            calls = []
            supervise(td, sensors, cooldown_s=9999,
                      bge_launcher=lambda r: calls.append(1) or {"ok": True},
                      bge_probe=lambda: False)
            self.assertEqual(calls, [])

    def test_bge_repair_skipped_when_process_running(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True,
                                   "components": {"workers": []},
                                   "anomalies": [
                                       {"kind": "bge_down",
                                        "severity": "low"}]}}
            calls = []
            supervise(td, sensors, cooldown_s=9999,
                      bge_launcher=lambda r: calls.append(1) or {"ok": True},
                      bge_probe=lambda: True)
            self.assertEqual(calls, [])

    def test_bge_repair_retries_after_180s(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            now = time.time()
            st = guard_mod._load_state(root)
            st["last_bge_repair"] = now - 200
            guard_mod._save_state(root, st)
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True,
                                   "components": {"workers": []},
                                   "anomalies": [
                                       {"kind": "bge_down",
                                        "severity": "low"}]}}
            calls = []
            supervise(td, sensors, cooldown_s=9999,
                      bge_launcher=lambda r: calls.append(1) or {"ok": True},
                      bge_probe=lambda: False)
            self.assertEqual(calls, [1])

    def test_tsa_down_triggers_repair_once(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True,
                                   "components": {"workers": []},
                                   "anomalies": [
                                       {"kind": "tsa_down",
                                        "severity": "low"}]}}
            calls = []
            g = supervise(td, sensors, cooldown_s=9999,
                          tsa_launcher=lambda r: calls.append(1) or {"ok": True, "pid": 1})
            supervise(td, sensors, cooldown_s=9999,
                      tsa_launcher=lambda r: calls.append(1) or {"ok": True, "pid": 1})
            self.assertEqual(len(calls), 1)
            self.assertIn("repair_tsa",
                          [a.get("action") for a in g.get("actions") or []])
            self.assertEqual(g["state"]["tsa_repairs"], 1)

    def test_tsa_repair_skipped_when_worker_alive(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True,
                                   "components": {"workers": [
                                       {"name": "tsa_lan", "ok": True}]},
                                   "anomalies": [
                                       {"kind": "tsa_down",
                                        "severity": "low"}]}}
            calls = []
            supervise(td, sensors, cooldown_s=9999,
                      tsa_launcher=lambda r: calls.append(1) or {"ok": True})
            self.assertEqual(calls, [])

    def test_boot_readiness_stale_triggers_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True, "anomalies": [],
                                   "components": {"evidence": {
                                       "docs/boot_readiness_latest.json": {
                                           "fresh": False}}}}}
            calls = []
            g = supervise(td, sensors, cooldown_s=9999,
                          boot_check_launcher=lambda r: calls.append(1) or {"ok": True})
            supervise(td, sensors, cooldown_s=9999,
                      boot_check_launcher=lambda r: calls.append(1) or {"ok": True})
            self.assertEqual(len(calls), 1)
            self.assertIn("refresh_boot_readiness",
                          [a.get("action") for a in g.get("actions") or []])
            self.assertEqual(g["state"]["boot_checks"], 1)

    def test_boot_readiness_fresh_no_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True, "anomalies": [],
                                   "components": {"evidence": {
                                       "docs/boot_readiness_latest.json": {
                                           "fresh": True}}}}}
            calls = []
            supervise(td, sensors, cooldown_s=9999,
                      boot_check_launcher=lambda r: calls.append(1) or {"ok": True})
            self.assertEqual(calls, [])

    def test_stale_evidence_triggers_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True, "anomalies": [],
                                   "components": {"evidence": {
                                       "docs/outputs_audit_latest.json": {
                                           "fresh": False}}}}}
            calls = []
            g = supervise(td, sensors, cooldown_s=9999,
                          evidence_launcher=lambda r, rel: calls.append(rel) or {"ok": True})
            supervise(td, sensors, cooldown_s=9999,
                      evidence_launcher=lambda r, rel: calls.append(rel) or {"ok": True})
            self.assertEqual(calls, ["docs/outputs_audit_latest.json"])
            self.assertIn("refresh_evidence",
                          [a.get("action") for a in g.get("actions") or []])
            self.assertEqual(g["state"]["evidence_refreshes"], 1)

    def test_failed_evidence_triggers_fast_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True, "anomalies": [],
                                   "components": {"evidence": {
                                       "docs/outputs_audit_latest.json": {
                                           "fresh": True, "ok": False}}}}}
            calls = []
            supervise(td, sensors, cooldown_s=9999,
                      evidence_launcher=lambda r, rel: calls.append(rel) or {"ok": True})
            self.assertEqual(calls, ["docs/outputs_audit_latest.json"])

    def test_version_drift_triggers_version_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True,
                                   "anomalies": [{"kind": "app_version_drift"}],
                                   "components": {"evidence": {
                                       "docs/app_version_latest.json": {
                                           "fresh": True}}}}}
            calls = []
            supervise(td, sensors, cooldown_s=9999,
                      evidence_launcher=lambda r, rel: calls.append(rel) or {"ok": True})
            # 10min 冷却内再次 drift 不重复触发
            supervise(td, sensors, cooldown_s=9999,
                      evidence_launcher=lambda r, rel: calls.append(rel) or {"ok": True})
            self.assertEqual(calls, ["docs/app_version_latest.json"])

    def test_stale_app_audit_triggers_heavy_refresh(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "architecture": {"ok": True},
                       "project": {"ok": True, "anomalies": [],
                                   "components": {"evidence": {
                                       "docs/app_audit_latest.json": {
                                           "fresh": False}}}}}
            calls = []
            supervise(td, sensors, cooldown_s=9999,
                      evidence_launcher=lambda r, rel: calls.append(rel) or {"ok": True})
            self.assertEqual(calls, ["docs/app_audit_latest.json"])

    def test_mission_worker_needed_triggers_start_once(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True}, "architecture": {"ok": True},
                       "project": {"ok": True,
                                   "anomalies": [{"kind": "mission_worker_needed"}]}}
            calls = []
            g = supervise(td, sensors, cooldown_s=9999,
                          mission_launcher=lambda r: calls.append(1) or {"ok": True, "pid": 1})
            supervise(td, sensors, cooldown_s=9999,
                      mission_launcher=lambda r: calls.append(1) or {"ok": True, "pid": 1})
            self.assertEqual(len(calls), 1)
            acts = [a.get("action") for a in g.get("actions") or []]
            self.assertIn("start_mission_worker", acts)
            self.assertEqual(g["state"]["mission_worker_starts"], 1)

    def test_dsh_gui_running_is_never_restarted(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {"app": {"ok": True},
                       "dsh": {"ok": False, "state": "not_dsh"},
                       "architecture": {"ok": True, "anomalies": []}}
            calls = []
            old = guard_mod._dsh_process_running
            guard_mod._dsh_process_running = lambda: True
            try:
                g = supervise(td, sensors, cooldown_s=0, repair_enabled=True,
                              dsh_launcher=lambda r: calls.append(1) or {"ok": True})
            finally:
                guard_mod._dsh_process_running = old
            self.assertEqual(calls, [])
            self.assertTrue(g["state"]["dsh_gui_running"])

    def test_dsh_restart_is_cooldowned(self):
        with tempfile.TemporaryDirectory() as td:
            sensors = {
                "app": {"ok": True},
                "dsh": {"ok": False, "state": "unreachable"},
                "architecture": {"ok": True, "anomalies": []},
            }
            calls = []

            def launch_dsh(root):
                calls.append(str(root))
                return {"ok": True, "pid": 2345}

            old = guard_mod._dsh_process_running
            guard_mod._dsh_process_running = lambda: False
            try:
                g1 = supervise(td, sensors, dsh_launcher=launch_dsh,
                               cooldown_s=300, repair_enabled=True)
                g2 = supervise(td, sensors, dsh_launcher=launch_dsh,
                               cooldown_s=300, repair_enabled=True)
            finally:
                guard_mod._dsh_process_running = old
        self.assertEqual(len(calls), 1)
        self.assertIn("restart_dsh",
                      [a.get("action") for a in g1.get("actions") or []])
        self.assertNotIn("restart_dsh",
                         [a.get("action") for a in g2.get("actions") or []])


class TestDSHGuardPatrol(unittest.TestCase):
    def test_stalled_dsh_patrol_is_detected(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "dgtf_memory"
            d.mkdir(parents=True)
            (d / "dsh_guard.json").write_text(json.dumps({
                "enabled": True, "interval": 600,
                "last_tick": 1, "last_error": "",
            }), encoding="utf-8")
            s = collect(td, check_app=False)
        guard = s.get("dsh_guard") or {}
        self.assertTrue(guard.get("stalled"))
        kinds = {a.get("kind") for a in s.get("anomalies") or []}
        self.assertIn("dsh_guard_stalled", kinds)

    def test_dsh_guard_failure_creates_goal(self):
        with tempfile.TemporaryDirectory() as td:
            store = GoalStore(td)
            rows = Policy(td).propose(store, {
                "anomalies": [{"kind": "dsh_guard_stalled",
                               "detail": "stalled"}],
            })
        self.assertTrue(rows)
        self.assertIn("DSH", rows[0]["title"])


if __name__ == "__main__":
    unittest.main()
