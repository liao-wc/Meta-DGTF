# -*- coding: utf-8 -*-
"""源码交付：worktree 写入 → 测试 → 提交 → 合并。"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.autonomy.worktree import (
    _cleanup_stale_worktrees)
from dgtf_super_agent.src.dgtf_arch.oracle import (
    _is_explain_question)
from dgtf_super_agent.src.source_delivery import (
    deliver, list_deliveries, merge_delivery)
from dgtf_super_agent.src.dgtf_arch.sa_core import (
    _long_progress_dir, _long_progress_get, _long_state_dir, _long_task_result,
    _validate_plan_steps,
    _parse_nl_long_steps,
    _run_cancellable,
    cancel_long_task,
    _source_deliver_result)


def _git(cwd, *args):
    return subprocess.run(["git"] + list(args), cwd=str(cwd),
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


class TestSourceDelivery(unittest.TestCase):
    def _repo(self):
        td = Path(tempfile.mkdtemp(prefix="sd_"))
        _git(td, "init", "-q")
        _git(td, "config", "user.email", "t@t.local")
        _git(td, "config", "user.name", "tester")
        _git(td, "config", "commit.gpgsign", "false")
        (td / ".gitignore").write_text(".autonomy_worktrees/\ndgtf_memory/\n", encoding="utf-8")
        (td / "README.md").write_text("x", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "init")
        return td

    def test_deliver_and_merge(self):
        td = self._repo()
        rel = "dgtf_super_agent/src/sd_demo.py"
        out = deliver(
            td, "demo delivery",
            [{"path": rel, "content": "VALUE = 42\n"}],
            test_commands=[[sys.executable, "-m", "py_compile", rel]],
            merge=True, confirm="DELIVER")
        self.assertTrue(out.get("ok"), out)
        self.assertTrue(out.get("merged"), out)
        self.assertEqual((td / rel).read_text(encoding="utf-8"), "VALUE = 42\n")
        self.assertTrue(out.get("commit_hash"))

    def test_reject_traversal_and_confirm(self):
        td = self._repo()
        out = deliver(td, "bad", [{"path": "../evil.py", "content": "x"}],
                      confirm="DELIVER")
        self.assertFalse(out.get("ok"))
        self.assertEqual(out.get("error"), "path_traversal")
        out2 = deliver(td, "bad", [{"path": "dgtf_super_agent/src/x.py",
                                    "content": "x"}], confirm="")
        self.assertFalse(out2.get("ok"))
        self.assertEqual(out2.get("error"), "confirm_required")


    def test_dialog_source_delivery_requires_confirm_and_delivers_branch(self):
        import json as _json
        td = self._repo()
        task = ("源码交付：" + _json.dumps({"files": [{
            "path": "dgtf_super_agent/src/chat_delivery.py",
            "content": "VALUE = 7\n"}]}) + " 确认交付")
        out = _source_deliver_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(out.get("meta", {}).get("native_control"),
                         "source_delivery")
        self.assertTrue(out.get("evidence"))
        self.assertFalse((td / "dgtf_super_agent/src/chat_delivery.py").exists())
        no_confirm = _source_deliver_result(
            "源码交付 dgtf_super_agent/src/x.py 确认交付".replace(" 确认交付", ""),
            {"root": str(td), "permission": "danger-full-access"})
        self.assertFalse(no_confirm.get("ok"))
        self.assertEqual(no_confirm.get("stop_reason"),
                         "source_delivery_confirm_required")


    def test_natural_language_fenced_block_delivery(self):
        _bt = chr(96) * 3
        td = self._repo()
        _nl = chr(10)
        task = ("源码交付 dgtf_super_agent/src/natural_smoke.py" + _nl
                + _bt + "python" + _nl + "VALUE = 9" + _nl + _bt + _nl
                + "确认交付")
        out = _source_deliver_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertTrue(out.get("evidence"))
        self.assertFalse((td / "dgtf_super_agent/src/natural_smoke.py").exists())


    def test_multi_file_fenced_blocks(self):
        from dgtf_super_agent.src.dgtf_arch.sa_core import (
            _extract_source_delivery_files)
        _bt = chr(96) * 3
        _nl = chr(10)
        task = ("源码交付" + _nl
                + "dgtf_super_agent/src/multi_a.py" + _nl
                + _bt + "python" + _nl + "A = 1" + _nl + _bt + _nl
                + "dgtf_super_agent/src/multi_b.py" + _nl
                + _bt + "python" + _nl + "B = 2" + _nl + _bt + _nl
                + "确认交付")
        rows = _extract_source_delivery_files(task)
        self.assertEqual([r["path"] for r in rows],
                         ["dgtf_super_agent/src/multi_a.py",
                          "dgtf_super_agent/src/multi_b.py"])
        td = self._repo()
        out = _source_deliver_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertFalse((td / "dgtf_super_agent/src/multi_a.py").exists())

    def test_failure_auto_rolls_back_worktree(self):
        td = self._repo()
        out = deliver(
            td, "bad syntax",
            [{"path": "dgtf_super_agent/src/broken.py",
              "content": "def broken(:"}],
            test_commands=[[sys.executable, "-m", "py_compile",
                            "dgtf_super_agent/src/broken.py"]],
            merge=False, confirm="DELIVER", cleanup_on_failure=True)
        self.assertFalse(out.get("ok"), out)
        self.assertTrue(out.get("cleaned_up"))
        wt = (out.get("worktree") or {}).get("path") or ""
        self.assertFalse(Path(wt).exists() if wt else False)


    def test_registry_list_and_merge_delivery(self):
        td = self._repo()
        rel = "dgtf_super_agent/src/registry_demo.py"
        out = deliver(td, "registry demo",
                      [{"path": rel, "content": "VALUE = 5\n"}],
                      test_commands=[[sys.executable, "-m", "py_compile", rel]],
                      merge=False, confirm="DELIVER")
        self.assertTrue(out.get("ok"), out)
        rows = list_deliveries(td)
        self.assertTrue(rows)
        rid = rows[0].get("id")
        self.assertTrue(rid)
        merged = merge_delivery(td, rid, confirm="MERGE")
        self.assertTrue(merged.get("ok"), merged)
        self.assertTrue((td / rel).is_file())
        rows2 = list_deliveries(td)
        self.assertTrue((rows2[0] or {}).get("merged"))


    def test_long_task_read_deliver_read(self):
        import json as _json
        td = self._repo()
        (td / "docs").mkdir(exist_ok=True)
        (td / "docs/base.md").write_text("readme-ok", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "docs")
        spec = {"steps": [
            {"op": "read", "path": "docs/base.md",
             "expect_contains": "readme-ok"},
            {"op": "source_delivery", "merge": True, "files": [{
                "path": "dgtf_super_agent/src/long_demo.py",
                "content": "VALUE = 1\n"}]},
            {"op": "read", "path": "dgtf_super_agent/src/long_demo.py",
             "expect_contains": "VALUE = 1"},
        ]}
        task = ("长任务：" + _json.dumps(spec)
                + " 确认执行 确认交付 确认合并")
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(out.get("meta", {}).get("native_control"), "long_task")
        self.assertTrue((td / "dgtf_super_agent/src/long_demo.py").is_file())


    def test_long_task_write_verify_compile(self):
        import json as _json
        td = self._repo()
        spec = {"steps": [
            {"op": "write", "path": "tmp/long_x.py", "content": "X = 1\n"},
            {"op": "verify", "path": "tmp/long_x.py",
             "expect_contains": "X = 1"},
            {"op": "py_compile", "path": "tmp/long_x.py"},
        ]}
        task = "长任务：" + _json.dumps(spec) + " 确认执行"
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertTrue((td / "tmp/long_x.py").is_file())

    def test_long_task_resume_after_failure(self):
        import json as _json
        td = self._repo()
        (td / "docs").mkdir(exist_ok=True)
        (td / "docs/base.md").write_text("base-ok", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "docs")
        spec = {"steps": [
            {"op": "read", "path": "docs/base.md",
             "expect_contains": "base-ok"},
            {"op": "read", "path": "docs/later.md",
             "expect_contains": "later-ok"},
        ]}
        task = "长任务：" + _json.dumps(spec) + " 确认执行"
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertFalse(out.get("ok"), out)
        rid = (out.get("meta") or {}).get("resume_id")
        self.assertTrue(rid)
        (td / "docs/later.md").write_text("later-ok", encoding="utf-8")
        out2 = _long_task_result("长任务续跑 " + rid + " 确认执行", {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out2.get("ok"), out2)


    def test_long_state_cleanup_expired(self):
        import os as _os
        import time as _t
        td = self._repo()
        d = td / "dgtf_memory" / "long_tasks"
        d.mkdir(parents=True, exist_ok=True)
        old = d / "old.json"
        new = d / "new.json"
        old.write_text("{}", encoding="utf-8")
        new.write_text("{}", encoding="utf-8")
        past = _t.time() - 8 * 86400
        _os.utime(old, (past, past))
        _long_state_dir(td)
        self.assertFalse(old.exists())
        self.assertTrue(new.exists())


    def test_long_task_progress_saved(self):
        import json as _json
        td = self._repo()
        spec = {"steps": [
            {"op": "write", "path": "tmp/prog.py", "content": "P = 1\n"},
            {"op": "verify", "path": "tmp/prog.py",
             "expect_contains": "P = 1"},
        ]}
        task = "长任务：" + _json.dumps(spec) + " 确认执行"
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        rid = (out.get("meta") or {}).get("resume_id")
        pg = _long_progress_get(td, rid)
        self.assertTrue(pg)
        self.assertEqual(pg.get("status"), "done")
        self.assertEqual(pg.get("step"), 2)
        self.assertEqual(pg.get("total"), 2)


    def test_progress_cleanup_expired(self):
        import os as _os
        import time as _t
        td = self._repo()
        d = _long_progress_dir(td)
        old = d / "old.json"
        new = d / "new.json"
        old.write_text("{}", encoding="utf-8")
        new.write_text("{}", encoding="utf-8")
        past = _t.time() - 8 * 86400
        _os.utime(old, (past, past))
        _long_progress_dir(td)
        self.assertFalse(old.exists())
        self.assertTrue(new.exists())


    def test_long_task_cancel_marker(self):
        from dgtf_super_agent.src.dgtf_arch.sa_core import (
            _long_cancel_path, clear_long_cancel)
        td = self._repo()
        rid = "lt-cancel-test"
        self.assertTrue(cancel_long_task(td, rid))
        self.assertTrue(_long_cancel_path(td, rid).exists())
        clear_long_cancel(td, rid)
        self.assertFalse(_long_cancel_path(td, rid).exists())


    def test_run_cancellable_kills_child(self):
        import sys as _sys
        import threading
        import time as _t
        td = self._repo()
        cancel = td / "cancel.flag"
        res = {}

        def _work():
            res.update(_run_cancellable(
                [_sys.executable, "-c", "import time;time.sleep(10)"],
                str(td), 30, cancel))

        th = threading.Thread(target=_work)
        start = _t.time()
        th.start()
        _t.sleep(0.5)
        cancel.write_text("1", encoding="utf-8")
        th.join(10)
        self.assertTrue(res.get("canceled"), res)
        self.assertLess(_t.time() - start, 5)


    def test_long_task_timeout_stops(self):
        import json as _json
        td = self._repo()
        spec = {"timeout_s": 0.000001, "steps": [
            {"op": "write", "path": "tmp/to1.txt", "content": "a"},
            {"op": "write", "path": "tmp/to2.txt", "content": "b"},
        ]}
        out = _long_task_result(
            "长任务：" + _json.dumps(spec) + " 确认执行",
            {"root": str(td), "permission": "danger-full-access"})
        self.assertFalse(out.get("ok"), out)
        self.assertIn("超时", out.get("answer") or "")
        rid = (out.get("meta") or {}).get("resume_id")
        pg = _long_progress_get(td, rid)
        self.assertEqual((pg or {}).get("status"), "canceled")


    def test_natural_language_long_task(self):
        td = self._repo()
        (td / "docs").mkdir(exist_ok=True)
        (td / "docs/base.md").write_text("base-ok", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "docs")
        task = ("自然语言长任务：读取 docs/base.md，"
                "然后写入 tmp/nl_out.txt 内容为 NL_OK，"
                "然后验证 tmp/nl_out.txt 包含 NL_OK。确认执行")
        steps = _parse_nl_long_steps(task)
        self.assertEqual([x.get("op") for x in steps],
                         ["read", "write", "verify"])
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(
            (td / "tmp/nl_out.txt").read_text(encoding="utf-8"), "NL_OK")


    def test_nl_source_delivery_step(self):
        td = self._repo()
        (td / "docs").mkdir(exist_ok=True)
        (td / "docs/base.md").write_text("base-ok", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "docs")
        task = ("自然语言长任务：读取 docs/base.md，"
                "然后源码交付 dgtf_super_agent/src/nl_demo.py "
                "内容为 NL = 1。确认交付 确认执行")
        steps = _parse_nl_long_steps(task)
        self.assertEqual(steps[-1].get("op"), "source_delivery")
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertFalse((td / "dgtf_super_agent/src/nl_demo.py").exists())


    def test_nl_fenced_source_delivery(self):
        td = self._repo()
        (td / "docs").mkdir(exist_ok=True)
        (td / "docs/base.md").write_text("base-ok", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "docs")
        bt = chr(96) * 3
        _nl = chr(10)
        task = ("自然语言长任务：源码交付 "
                "dgtf_super_agent/src/nl_fenced.py" + _nl
                + bt + "python" + _nl + "def hello():" + _nl
                + "    return \"hi\"" + _nl + bt + _nl
                + "然后读取 docs/base.md。确认交付 确认执行")
        steps = _parse_nl_long_steps(task)
        self.assertEqual(steps[0].get("op"), "source_delivery")
        self.assertIn("def hello():", steps[0]["files"][0]["content"])
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertFalse(
            (td / "dgtf_super_agent/src/nl_fenced.py").exists())


    def test_nl_multi_fenced_source_delivery(self):
        td = self._repo()
        (td / "docs").mkdir(exist_ok=True)
        (td / "docs/base.md").write_text("base-ok", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "docs")
        bt = chr(96) * 3
        _nl = chr(10)
        task = ("自然语言长任务：源码交付" + _nl
                + "dgtf_super_agent/src/a.py" + _nl + bt + "python" + _nl
                + "A = 1" + _nl + bt + _nl
                + "dgtf_super_agent/src/b.py" + _nl + bt + "python" + _nl
                + "B = 2" + _nl + bt + _nl
                + "然后读取 docs/base.md。确认交付 确认执行")
        steps = _parse_nl_long_steps(task)
        self.assertEqual(len(steps), 2)
        self.assertEqual(steps[0].get("op"), "source_delivery")
        self.assertEqual([f["path"] for f in steps[0]["files"]],
                         ["dgtf_super_agent/src/a.py",
                          "dgtf_super_agent/src/b.py"])
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertFalse((td / "dgtf_super_agent/src/a.py").exists())


    def test_nl_multi_fenced_merge(self):
        td = self._repo()
        (td / "docs").mkdir(exist_ok=True)
        (td / "docs/base.md").write_text("base-ok", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "docs")
        bt = chr(96) * 3
        _nl = chr(10)
        task = ("自然语言长任务：源码交付" + _nl
                + "dgtf_super_agent/src/ma.py" + _nl + bt + "python" + _nl
                + "A = 1" + _nl + bt + _nl
                + "dgtf_super_agent/src/mb.py" + _nl + bt + "python" + _nl
                + "B = 2" + _nl + bt + _nl
                + "然后读取 docs/base.md。确认交付 确认合并 确认执行")
        out = _long_task_result(task, {
            "root": str(td), "permission": "danger-full-access"})
        self.assertTrue(out.get("ok"), out)
        self.assertTrue((td / "dgtf_super_agent/src/ma.py").is_file())
        self.assertTrue((td / "dgtf_super_agent/src/mb.py").is_file())


    def test_source_delivery_cancel_test_command(self):
        import sys as _sys
        import threading
        import time as _t
        td = self._repo()
        cancel = td / "sd_cancel.flag"
        res = {}

        def _work():
            res.update(deliver(
                td, "cancel test command",
                [{"path": "dgtf_super_agent/src/cancel_demo.py",
                  "content": "X = 1\n"}],
                test_commands=[[_sys.executable, "-c",
                                "import time" + chr(10) + "time.sleep(10)"]],
                merge=False, confirm="DELIVER", cleanup_on_failure=True,
                cancel_path=cancel))

        th = threading.Thread(target=_work)
        th.start()
        _t.sleep(0.8)
        cancel.write_text("1", encoding="utf-8")
        th.join(15)
        self.assertFalse(res.get("ok"), res)
        self.assertTrue(res.get("canceled"), res)
        self.assertTrue(res.get("cleaned_up"), res)


    def test_merge_requires_approval_when_configured(self):
        from unittest import mock
        td = self._repo()
        rel = "dgtf_super_agent/src/approval_demo.py"
        out = deliver(td, "approval demo",
                      [{"path": rel, "content": "A = 1\n"}],
                      test_commands=[[sys.executable, "-m", "py_compile", rel]],
                      merge=False, confirm="DELIVER")
        self.assertTrue(out.get("ok"), out)
        rid = out.get("id")
        with mock.patch(
                "dgtf_super_agent.src.source_delivery._merge_approval_policy",
                return_value=(True, {"alice": "owner"})):
            bad = merge_delivery(td, rid, confirm="MERGE")
            self.assertEqual(bad.get("error"), "approval_required")
            wrong = merge_delivery(td, rid, confirm="MERGE",
                                   approver="alice", role="operator")
            self.assertEqual(wrong.get("error"), "role_mismatch")
            good = merge_delivery(td, rid, confirm="MERGE",
                                  approver="alice", role="owner")
            self.assertTrue(good.get("ok"), good)
        self.assertTrue((td / rel).is_file())


    def test_llm_plan_validator(self):
        bad = [
            {"op": "read", "path": "../secret.txt"},
            {"op": "shell", "cmd": "rm -rf ."},
            {"op": "write", "path": "dgtf_app/server.py", "content": "x"},
            {"op": "test", "target": "os"},
        ]
        self.assertTrue(_validate_plan_steps(bad))
        good = [
            {"op": "read", "path": "docs/acceptance_latest.json"},
            {"op": "write", "path": "tmp/x.txt", "content": "x"},
            {"op": "verify", "path": "tmp/x.txt", "expect_contains": "x"},
        ]
        self.assertEqual(_validate_plan_steps(good), [])
        self.assertTrue(_validate_plan_steps([{"op": "read",
                                               "path": "docs/a.md"}]))


    def test_explain_question_guard(self):
        self.assertTrue(_is_explain_question("介绍下你执行任务的流程"))
        self.assertTrue(_is_explain_question("解释什么是 DGTF"))
        self.assertFalse(_is_explain_question("介绍并修改 dgtf_app/server.py"))
        self.assertFalse(_is_explain_question("修改代码并测试"))
        self.assertFalse(_is_explain_question("介绍一下最近的项目"))

    def test_worktree_stale_cleanup(self):
        import os
        import tempfile as _tf
        import time as _tm
        temp = Path(_tf.gettempdir())
        tag = str(os.getpid())
        old = temp / ("sa_deliver_test_old_" + tag)
        fresh = temp / ("sa_deliver_test_fresh_" + tag)
        for d in (old, fresh):
            if d.exists():
                import shutil
                shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True, exist_ok=True)
            (d / "x.txt").write_text("x", encoding="utf-8")
        ts = _tm.time() - 10000
        os.utime(old, (ts, ts))
        try:
            _cleanup_stale_worktrees(".", ttl_s=60)
            self.assertFalse(old.exists())
            self.assertTrue(fresh.exists())
        finally:
            import shutil
            shutil.rmtree(old, ignore_errors=True)
            shutil.rmtree(fresh, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
