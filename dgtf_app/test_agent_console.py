# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))

from agent_console import (build_history_payload, cancel_autonomous, health,
                           list_sessions, load_session, load_trace, rollback_backups,
                           run_team, stream_autonomous)  # noqa: E402


class TestAgentConsole(unittest.TestCase):
    def test_local_result_weak(self):
        import agent_console as ac
        self.assertTrue(ac._local_result_weak({"status": "error"}))
        self.assertTrue(ac._local_result_weak({"status": "done", "answer": ""}))
        self.assertFalse(ac._local_result_weak({"status": "done", "answer": "这是一个足够长的正常答案，用于测试质量重试判定。"}))

    def test_v2main_remote_route(self):
        import agent_console as ac
        self.assertFalse(ac._needs_remote_llm("只回答 ok"))
        self.assertTrue(ac._needs_remote_llm("请深度研究并给出论证报告"))
        self.assertTrue(ac._needs_remote_llm("长" * 400))
    def test_health(self):
        h = health()
        self.assertTrue(h["ok"])
        self.assertTrue(str(h["version"]).startswith("V"))
        self.assertTrue(h["backends"]["dry"])

    def test_dry_team(self):
        out = run_team("App Agent 控制台单元测试", backend="dry", rounds=1)
        self.assertTrue(out["ok"])
        self.assertEqual(out["schema"], "meta_dgtf_app.agent_console.v1")
        self.assertEqual(out["team"]["total"]["status"], "done")
        self.assertEqual(out["team"]["chain_order"], ["0", "1"])

    def test_dry_autonomous_stream(self):
        cfg = {"backend": "dry", "permission": "workspace-write",
               "max_steps": 8, "max_tokens": 80000, "max_wall_seconds": 120}
        events = list(stream_autonomous("检查工作区", cfg))
        types = [e.get("type") for e in events]
        self.assertIn("start", types)
        self.assertIn("tool_call", types)
        self.assertIn("final", types)
        self.assertIn("done", types)
        done = [e for e in events if e.get("type") == "done"][-1]
        self.assertTrue(done.get("ok"))

    def test_session_and_cancel_surface(self):
        import uuid
        sid = "pytest-" + uuid.uuid4().hex[:8]
        cfg = {"backend": "dry", "permission": "read-only",
               "max_steps": 8, "max_tokens": 80000, "max_wall_seconds": 120}
        events = list(stream_autonomous("检查工作区", cfg, sid))
        self.assertTrue(any(e.get("type") == "done" for e in events))
        hist = load_session(sid)
        self.assertTrue(hist)
        trace = load_trace(sid)
        self.assertTrue(trace)
        self.assertTrue(any(x.get("type") == "final" for x in trace))
        self.assertTrue(any(x.get("id") == sid for x in list_sessions()))
        self.assertEqual(hist[-1].get("task"), "检查工作区")
        self.assertIn("dry Super Agent", hist[-1].get("final", ""))
        self.assertFalse(cancel_autonomous("no-such-session"))

    def test_agent_stats_cache_by_tool(self):
        import json
        import tempfile
        from unittest.mock import patch
        import agent_console as ac
        root = Path(tempfile.mkdtemp())
        rows = [
            {"type": "start", "task": "缓存测试"},
            {"type": "tool_result", "tool": "mcp__fs__read_file", "cached": True},
            {"type": "done", "status": "done", "tokens": 10, "calls": 1, "cache_hits": 1},
        ]
        (root / "s1.trace.ndjson").write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")
        with patch.object(ac, "SESSION_DIR", root):
            out = ac.agent_stats(5)
        self.assertTrue(out["ok"])
        self.assertEqual(out["cache_hits"], 1)
        self.assertEqual(out["cache_by_tool"].get("mcp__fs__read_file"), 1)

    def test_rollback_backups(self):
        import json as _json
        from agent_console import BACKUP_DIR, ROOT
        target = ROOT / "_audit_tmp" / "rollback_test.txt"
        target.write_text("new", encoding="utf-8")
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        bak = BACKUP_DIR / "unit-test-backup.json"
        bak.write_text(_json.dumps({"path": str(target.relative_to(ROOT)),
                                    "existed": True, "content": "old"}),
                       encoding="utf-8")
        out = rollback_backups([str(bak)])
        self.assertTrue(out["ok"])
        self.assertEqual(target.read_text(encoding="utf-8"), "old")
        target.unlink(missing_ok=True)

    def test_thinking_guard(self):
        from agent_console import save_config
        cfg = save_config({"model": "deepseek-flash", "thinking": "on"})
        self.assertEqual(cfg["thinking"], "off")
        cfg = save_config({"model": "deepseek-reasoner", "thinking": "on"})
        self.assertEqual(cfg["thinking"], "on")
        save_config({"model": "deepseek-flash", "thinking": "off"})

    def test_history_payload(self):
        hist = [{"task": "t%d" % i, "final": "f%d" % i} for i in range(12)]
        payload = build_history_payload(hist)
        self.assertEqual(len(payload["history"]), 8)
        self.assertIn("t0", payload["memory"])
        self.assertIn("f0", payload["memory"])

    def test_empty_question(self):
        with self.assertRaises(ValueError):
            run_team("", backend="dry")


if __name__ == "__main__":
    unittest.main()
