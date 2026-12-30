# -*- coding: utf-8 -*-
"""SA V0.16.27 判据：Mission store 跨进程一致性。

覆盖：
  A：3 个独立进程各 save_state 4 个任务（共 12）→ missions.json 12 条不丢；
  B：两个独立进程同时对同一 mission 调 _tick_once：tick 锁串行，step 的
     start/end 不重叠（最多 1 个在跑），且两次 tick 共推进 2 步到 done；
  C：pause/stop API 仍能在 step 执行期间写入（不占 tick 锁）；tick 不覆盖；
  D：版本 ≥ 0.16.27。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa import autonomy_driver as drv
from dgtf_engine.sa import autonomy_loop as loop

ROOT = Path(__file__).resolve().parents[2]

_SAVE_CHILD = r'''
import sys
from pathlib import Path
from dgtf_engine.sa import autonomy_driver as drv
from dgtf_engine.sa import autonomy_loop as loop
p = Path(sys.argv[1]); tag = sys.argv[2]
drv.STATE_DIR = p / "autonomy"; drv.STORE_PATH = drv.STATE_DIR / "missions.json"
drv.EVENTS_PATH = drv.STATE_DIR / "events.jsonl"
drv.LEGACY_PATH = drv.STATE_DIR / "none.json"
drv._BOUNDARY = {"done": True}; drv._LATEST_ID = {"id": ""}
for i in range(4):
    st = loop.new_state("cross " + tag, max_steps=2)
    st["mission_id"] = tag + "-" + str(i)
    st["status"] = loop.STATUS_PAUSED
    drv.save_state(st)
'''

_TICK_CHILD = r'''
import sys, time
from pathlib import Path
from dgtf_engine.sa import autonomy_driver as drv
p = Path(sys.argv[1]); logp = Path(sys.argv[2])
drv.STATE_DIR = p / "autonomy"; drv.STORE_PATH = drv.STATE_DIR / "missions.json"
drv.EVENTS_PATH = drv.STATE_DIR / "events.jsonl"
drv.LEGACY_PATH = drv.STATE_DIR / "none.json"
drv._BOUNDARY = {"done": True}; drv._LATEST_ID = {"id": ""}
def step(s):
    with open(logp, "a", encoding="utf-8") as f:
        f.write("start\n")
    time.sleep(0.7)
    with open(logp, "a", encoding="utf-8") as f:
        f.write("end\n")
    return {"ok": True, "progress": True, "note": "step"}
st = drv._tick_once(step, lambda: True, mid="m1")
print(st.get("step"), st.get("status"))
'''


def _launch(code, args_list):
    procs = []
    for args in args_list:
        procs.append(subprocess.Popen(
            [sys.executable, "-c", code] + [str(a) for a in args],
            cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE))
    out = []
    for p in procs:
        so, se = p.communicate(timeout=90)
        out.append((p.returncode, (so or b"").decode("utf-8", "replace"),
                    (se or b"").decode("utf-8", "replace")))
    return out


class TestMissionStoreCrossProcess(unittest.TestCase):
    def test_three_processes_save_all_missions(self):
        td = Path(tempfile.mkdtemp())
        out = _launch(_SAVE_CHILD, [(td, "a"), (td, "b"), (td, "c")])
        for rc, so, se in out:
            self.assertEqual(rc, 0, "%s %s" % (so, se))
        store = json.loads((td / "autonomy" / "missions.json").read_text(
            encoding="utf-8"))
        self.assertEqual(len(store.get("missions") or {}), 12)
        self.assertEqual(len(store.get("order") or []), 12)

    def test_two_processes_tick_serialized_no_overlap(self):
        td = Path(tempfile.mkdtemp())
        aut = td / "autonomy"
        aut.mkdir(parents=True, exist_ok=True)
        st = loop.new_state("tick race", max_steps=2)
        st["mission_id"] = "m1"
        st["status"] = loop.STATUS_RUNNING
        st["plan_used"] = True
        st["actions"] = [{"op": "status_probe"}]
        st["step_timeout_s"] = 10.0
        st["plan_budget_s"] = 5.0
        st["root"] = str(td)
        (aut / "missions.json").write_text(json.dumps(
            {"missions": {"m1": st}, "order": ["m1"]},
            ensure_ascii=False), encoding="utf-8")
        logp = td / "tick.log"
        out = _launch(_TICK_CHILD, [(td, logp), (td, logp)])
        for rc, so, se in out:
            self.assertEqual(rc, 0, "%s %s" % (so, se))
        lines = [x.strip() for x in logp.read_text(
            encoding="utf-8").splitlines() if x.strip()]
        # 串行 tick：start,end,start,end；不得两个 start 相邻（重叠执行）
        self.assertEqual(lines, ["start", "end", "start", "end"],
                         "tick 锁应避免跨进程 step 重叠执行")
        final = json.loads((aut / "missions.json").read_text(
            encoding="utf-8"))["missions"]["m1"]
        self.assertEqual(final.get("step"), 2)
        self.assertEqual(final.get("status"), loop.STATUS_DONE)


class TestPauseDuringStepStillWorks(unittest.TestCase):
    def test_store_tx_not_blocked_by_tick_lock(self):
        td = Path(tempfile.mkdtemp())
        old = (drv.STATE_DIR, drv.STORE_PATH, drv.EVENTS_PATH,
               drv.LEGACY_PATH, drv._BOUNDARY, drv._LATEST_ID)
        try:
            drv.STATE_DIR = td / "autonomy"
            drv.STATE_DIR.mkdir(parents=True, exist_ok=True)
            drv.STORE_PATH = drv.STATE_DIR / "missions.json"
            drv.EVENTS_PATH = drv.STATE_DIR / "events.jsonl"
            drv.LEGACY_PATH = drv.STATE_DIR / "none.json"
            drv._BOUNDARY = {"done": True}
            drv._LATEST_ID = {"id": ""}
            st = loop.new_state("pause probe", max_steps=2)
            st["mission_id"] = "m1"
            st["status"] = loop.STATUS_RUNNING
            st["plan_used"] = True
            st["actions"] = [{"op": "status_probe"}]
            st["step_timeout_s"] = 10.0
            st["plan_budget_s"] = 5.0
            drv.save_state(st)

            def step(_s):
                time.sleep(0.2)
                drv.pause("m1")  # step 期间 API 写入，应能取得 store 锁
                return {"ok": True, "progress": True, "note": "late"}

            out = drv._tick_once(step, lambda: True, now=time.time())
            self.assertEqual(out.get("status"), loop.STATUS_PAUSED)
            self.assertEqual(out.get("stop_reason"), "manual")
        finally:
            (drv.STATE_DIR, drv.STORE_PATH, drv.EVENTS_PATH,
             drv.LEGACY_PATH, drv._BOUNDARY, drv._LATEST_ID) = old


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 27))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
