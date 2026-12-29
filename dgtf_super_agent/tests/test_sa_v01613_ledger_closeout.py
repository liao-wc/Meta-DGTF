# -*- coding: utf-8 -*-
"""SA V0.16.13 判据：L6 收尾（App 短直调 legacy 包装去重 + 配置单源 + 反馈类别对齐）。

覆盖：
  A：App 短对话直调 dispatch 后 owner=backend_dispatch 的 run 经
     wrap_terminal_run 补 legacy 信封，不再重复写 backend 行（n=1）；
  B：sa_config 生产路径读取 factory + dgtf_config.user.yaml 合并（用户 sa.*
     真正生效），显式 path/测试钩子仍只读指定文件；
  C：dispatch 未带 capability_class 时按 task_cls 映射 answer/tools，
     episode/backend Q 与 arch/sa_core.prefer_backend 同口径；
  D：版本 ≥ 0.16.13。
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa.feedback_memory import FeedbackMemory, _task_class


class _B:
    def __init__(self, name, ok=True, answer="ok"):
        self.name = name
        self.kind = bd.KIND_CHAT
        self.cost = bd.COST_LOCAL
        self.quality = 4
        self.ok = ok
        self.answer = answer

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        return bd.BackendResult(self.ok, answer=self.answer if self.ok else "",
                                note="stub" if self.ok else "boom")


def _rows(root):
    p = Path(root) / "dgtf_memory" / "sa_feedback" / "action_stats.json"
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("rows") or {}


class TestShortRunLegacyDedupe(unittest.TestCase):
    def test_wrap_terminal_run_does_not_double_dispatch_stats(self):
        from dgtf_engine.sa.arch.pipeline import wrap_terminal_run
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            ctx = {"root": td, "task_class": "chat",
                   "ignore_dispatch_cache": True}
            out = bd.dispatch("你好", ctx, reg)
            self.assertTrue(out["ok"])
            run = {"id": "sa-wrap-1", "task": "你好", "final": "ok",
                   "status": "done", "created": 1700000000.0,
                   "backend": "local_llm", "stop_reason": "ok",
                   "owner": "backend_dispatch",
                   "attempts": out["attempts"], "plan": out["plan"],
                   "session_id": "current"}
            arch = wrap_terminal_run(run, root=td)
            self.assertTrue(arch.get("legacy"))
            rows = _rows(td)
            self.assertEqual(rows["backend|local_llm"]["n"], 1,
                             "短直调经 legacy 包装不应二次记 backend 行")
            self.assertEqual(rows["backend|local_llm"]["ok"], 1)
            self.assertEqual(rows["arch|local_llm"]["n"], 1,
                             "运行级 arch 行仍应保留")
            # legacy arch 的 record_arch 提前返回；dispatch 的 episode 只留一条
            eps = FeedbackMemory(td).episodes()
            self.assertEqual([e["backend"] for e in eps], ["local_llm"])

    def test_other_legacy_owner_still_records_backend(self):
        from dgtf_engine.sa.arch.pipeline import wrap_terminal_run
        with tempfile.TemporaryDirectory() as td:
            run = {"id": "sa-legacy-other", "task": "旧任务", "final": "旧答案",
                   "status": "done", "created": 1700000000.0,
                   "backend": "remote", "stop_reason": "ok",
                   "attempts": [], "plan": {}, "mode": "local",
                   "kind": "local", "session_id": "s"}
            arch = wrap_terminal_run(run, root=td)
            self.assertTrue(arch.get("legacy"))
            rows = _rows(td)
            self.assertEqual(rows["backend|remote"]["n"], 1)
            self.assertEqual(rows["backend|remote"]["ok"], 1)


class TestSaConfigUserMerge(unittest.TestCase):
    def setUp(self):
        self._old_hook = bd._SA_CFG_FILE
        bd._SA_CFG_FILE = None
        bd.reset_sa_config_cache()

    def tearDown(self):
        bd._SA_CFG_FILE = self._old_hook
        bd.reset_sa_config_cache()

    def test_user_yaml_overrides_factory_for_sa(self):
        from dgtf_engine.sa import params as sp
        with tempfile.TemporaryDirectory() as td:
            user = Path(td) / "dgtf_config.user.yaml"
            user.write_text(
                "sa:\n  hedge_after_ms: 123\n  dispatch_cache: true\n",
                encoding="utf-8")
            cache_clear = getattr(sp._flat_cached, "cache_clear", None)
            if cache_clear:
                cache_clear()
            try:
                with mock.patch.object(sp, "USER_CFG", user):
                    # _stamp() 读取补丁后的 USER_CFG；清缓存避免旧 key
                    if cache_clear:
                        cache_clear()
                    cfg = bd.sa_config()
                    self.assertEqual(cfg.get("hedge_after_ms"), 123)
                    self.assertIs(cfg.get("dispatch_cache"), True)
                    # 其余键仍来自 factory yaml
                    self.assertIn("record_stats", cfg)
            finally:
                if cache_clear:
                    cache_clear()

    def test_explicit_path_stays_file_only(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "cfg.yaml"
            p.write_text("sa:\n  hedge_after_ms: 77\n", encoding="utf-8")
            self.assertEqual(bd.sa_config(path=str(p)),
                             {"hedge_after_ms": 77})


class TestFeedbackCapabilityAlignment(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()

    def tearDown(self):
        bd.reset_negative_cache()

    def test_default_capability_maps_by_task_class(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            ctx = {"root": td, "ignore_dispatch_cache": True}
            for _ in range(2):
                out = bd.dispatch("你好", ctx, reg)
                self.assertTrue(out["ok"])
            fm = FeedbackMemory(td)
            eps = fm.episodes()
            self.assertEqual(len(eps), 2)
            cap = "answer"
            self.assertEqual(eps[0]["capability"], cap)
            self.assertEqual(eps[0]["task_class"], _task_class("你好", cap))
            pref = fm.prefer_backend("你好", cap)
            self.assertEqual(pref.get("backend"), "local_llm")
            self.assertGreaterEqual(int(pref.get("n") or 0), 2)

    def test_explicit_capability_is_respected(self):
        with tempfile.TemporaryDirectory() as td:
            reg = bd.BackendRegistry()
            reg.register(_B("local_llm"))
            ctx = {"root": td, "task_class": "tool",
                   "capability_class": "tools",
                   "ignore_dispatch_cache": True}
            bd.dispatch("读取 README 第一行", ctx, reg)
            ep = FeedbackMemory(td).episodes()[0]
            self.assertEqual(ep["capability"], "tools")
            self.assertEqual(ep["task_class"],
                             _task_class("读取 README 第一行", "tools"))


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 13))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
