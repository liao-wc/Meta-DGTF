# -*- coding: utf-8 -*-
"""SA V0.16.23 判据：小SA 全局 PAUSE/STOP 真正控制 Mission + tick 不覆盖人工控制态。

覆盖：
  A：PAUSE / STOP marker 存在时 `_tick_one` 不执行 step，状态转 paused +
     manual_pause / manual_stop；`_tick_once` 落盘同样生效；start 拒绝启动；
  B：resume 清除 marker 并恢复 running，随后 tick 正常执行；
  C：step 执行期间用户 pause，tick 结束后保存必须保留 paused（不被旧
     RUNNING/DONE 结果覆盖）；step 期间写入 marker 的非终态结果也转 paused；
  D：_atomic_json 唯一临时文件、并发 save_state 不丢任务；
  E：版本 ≥ 0.16.23。
"""
from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import autonomy_driver as drv
from dgtf_engine.sa import autonomy_loop as loop
from dgtf_engine.sa import xiaosa as xs


class _MissionCase(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self._orig = (drv.STATE_DIR, drv.STORE_PATH, drv.EVENTS_PATH,
                      drv.LEGACY_PATH, xs.AUTONOMY_DIR, drv._BOUNDARY,
                      drv._LATEST_ID)
        drv.STATE_DIR = self.td / "autonomy"
        drv.STATE_DIR.mkdir(parents=True, exist_ok=True)
        drv.STORE_PATH = drv.STATE_DIR / "missions.json"
        drv.EVENTS_PATH = drv.STATE_DIR / "events.jsonl"
        drv.LEGACY_PATH = drv.STATE_DIR / "none.json"
        xs.AUTONOMY_DIR = drv.STATE_DIR
        drv._BOUNDARY = {"done": True}
        drv._LATEST_ID = {"id": ""}

    def tearDown(self):
        (drv.STATE_DIR, drv.STORE_PATH, drv.EVENTS_PATH, drv.LEGACY_PATH,
         xs.AUTONOMY_DIR, drv._BOUNDARY, drv._LATEST_ID) = self._orig

    def _state(self, mid="m1"):
        st = loop.new_state("mission control", max_steps=3)
        st["mission_id"] = mid
        st["status"] = loop.STATUS_RUNNING
        st["updated_at"] = 1.0
        st["step_timeout_s"] = 5.0
        st["plan_budget_s"] = 5.0
        st["root"] = str(self.td)
        st["actions"] = [{"op": "status_probe"}]
        return st

    def _marker(self, name):
        (drv.STATE_DIR / name).write_text(name.lower(), encoding="utf-8")


class TestMarkersStopMission(_MissionCase):
    def test_pause_marker_blocks_step(self):
        drv.save_state(self._state())
        self._marker("PAUSE")
        called = []

        def step(_s):
            called.append(1)
            return {"ok": True, "progress": True}

        out = drv._tick_once(step, lambda: True, now=10.0)
        self.assertEqual(called, [], "PAUSE 时不得执行 step")
        self.assertEqual(out["status"], loop.STATUS_PAUSED)
        self.assertEqual(out["stop_reason"], "manual_pause")
        saved = drv.load_state("m1")
        self.assertEqual(saved["status"], loop.STATUS_PAUSED)

    def test_stop_marker_blocks_step(self):
        drv.save_state(self._state())
        self._marker("STOP")
        called = []
        out = drv._tick_once(lambda s: called.append(1) or {"ok": True},
                             lambda: True, now=10.0)
        self.assertEqual(called, [])
        self.assertEqual(out["status"], loop.STATUS_PAUSED)
        self.assertEqual(out["stop_reason"], "manual_stop")

    def test_start_refuses_while_marker_present(self):
        self._marker("PAUSE")
        r = drv.start("should not run", max_steps=1, dry_run=True)
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("error"), "global_paused")
        (drv.STATE_DIR / "PAUSE").unlink()
        self._marker("STOP")
        r2 = drv.start("should not run", max_steps=1, dry_run=True)
        self.assertFalse(r2.get("ok"))
        self.assertEqual(r2.get("error"), "global_stopped")
        self.assertEqual(drv.list_missions(), [])

    def test_xiaosa_pause_stop_markers_control_driver(self):
        drv.save_state(self._state())
        xs.pause()
        self.assertTrue((drv.STATE_DIR / "PAUSE").exists())
        out = drv._tick_once(lambda s: {"ok": True, "progress": True},
                             lambda: True, now=10.0)
        self.assertEqual(out["status"], loop.STATUS_PAUSED)
        xs.resume()
        self.assertFalse((drv.STATE_DIR / "PAUSE").exists())


class TestResumeClearsMarkers(_MissionCase):
    def test_resume_clears_marker_and_runs(self):
        drv.save_state(self._state())
        self._marker("STOP")
        out = drv._tick_once(lambda s: {"ok": True, "progress": True},
                             lambda: True, now=10.0)
        self.assertEqual(out["status"], loop.STATUS_PAUSED)
        r = drv.resume("m1")
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(r["state"]["status"], loop.STATUS_RUNNING)
        self.assertFalse((drv.STATE_DIR / "STOP").exists())
        called = []

        def step(_s):
            called.append(1)
            return {"ok": True, "progress": True, "note": "ran"}

        out2 = drv._tick_once(step, lambda: True, now=11.0)
        self.assertEqual(called, [1])
        self.assertNotEqual(out2["status"], loop.STATUS_PAUSED)


class TestCommitPreservesManualPause(_MissionCase):
    def test_pause_during_step_is_not_overwritten(self):
        drv.save_state(self._state())

        def step(_s):
            # 模拟 API 在 step 执行期间 pause
            drv.pause("m1")
            return {"ok": True, "progress": True, "note": "late result"}

        out = drv._tick_once(step, lambda: True, now=10.0)
        self.assertEqual(out["status"], loop.STATUS_PAUSED,
                         "step 完成后不得用 RUNNING 覆盖人工 pause")
        self.assertEqual(out["stop_reason"], "manual")
        saved = drv.load_state("m1")
        self.assertEqual(saved["status"], loop.STATUS_PAUSED)

    def test_marker_written_during_step_pauses_nonterminal(self):
        drv.save_state(self._state())

        def step(_s):
            self._marker("PAUSE")
            return {"ok": True, "progress": True, "note": "still running"}

        out = drv._tick_once(step, lambda: True, now=10.0)
        self.assertEqual(out["status"], loop.STATUS_PAUSED)
        self.assertEqual(out["stop_reason"], "manual_pause")


class TestStepTimeoutBlocksRetry(_MissionCase):
    def test_nonplan_step_timeout_does_not_allow_immediate_retry(self):
        st = self._state()
        st["plan_used"] = True
        st["actions"] = [{"op": "status_probe"}]
        st["step_timeout_s"] = 1.0

        def slow(_s):
            time.sleep(2.5)
            return {"ok": True, "progress": True, "note": "late"}

        out = drv._tick_one(st, slow, lambda: True, now=10.0)
        self.assertEqual(out["status"], loop.STATUS_BLOCKED)
        self.assertEqual(out["stop_reason"], "step_timeout")
        self.assertTrue(out.get("history"))


class TestStoreConcurrencyAndAtomic(_MissionCase):
    def test_concurrent_save_state_keeps_all_missions(self):
        def _make(i):
            st = self._state("m-%d" % i)
            drv.save_state(st)

        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(_make, range(12)))
        store = json.loads(drv.STORE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(store.get("missions") or {}), 12)
        self.assertEqual(len(store.get("order") or []), 12)
        # 无残留 .tmp-* 文件
        self.assertEqual(list(drv.STATE_DIR.glob("missions.json.tmp-*")), [])


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 23))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
