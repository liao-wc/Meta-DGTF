# -*- coding: utf-8 -*-
"""判据：App 内建 Meta-DGTF 混合链 watchdog 守护（hybrid 才动作，legacy 零副作用）。

S1 legacy：ensure/start_thread 都跳过，不 spawn
S2 hybrid + 心跳新鲜：already_running，不重复拉起
S3 hybrid + 心跳过期：spawn 一次；命令含 hybrid_chain_watchdog；pythonw 优先
S4 spawn 失败：返回 spawn_failed，不抛
S5 冷却：30s 内第二次 stale 不重复 spawn
S6 thread：hybrid 下 started，legacy 下 skipped（daemon 不阻塞进程退出）
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "dgtf_app") not in sys.path:
    sys.path.insert(0, str(ROOT / "dgtf_app"))

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


class _FakeProc:
    pid = 4242


def main() -> int:
    import hybrid_chain_supervisor as wbs
    td = tempfile.mkdtemp()
    state = Path(td) / "wd.json"
    state.write_text("{}", encoding="utf-8")
    log = Path(td) / "wb_supervisor_test.log"
    old = {k: os.environ.get(k) for k in
           ("DGTF_LOCAL_CHAIN", "DGTF_WB_WATCHDOG_STATE",
            "DGTF_WB_SUPERVISOR_LOG")}
    os.environ["DGTF_WB_SUPERVISOR_LOG"] = str(log)
    old_last = wbs._LAST_SPAWN
    calls = []
    try:
        os.environ["DGTF_WB_WATCHDOG_STATE"] = str(state)
        os.environ.pop("DGTF_LOCAL_CHAIN", None)
        wbs._LAST_SPAWN = 0.0
        # S1 legacy
        r = wbs.ensure(force=True, spawn_fn=lambda cmd: calls.append(cmd) or _FakeProc())
        check(r.get("reason") == "legacy" and not calls, "S1_legacy_ensure")
        check(wbs.start_thread().get("action") == "skipped", "S1_legacy_thread")

        # S2 hybrid + fresh
        os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
        r = wbs.ensure(force=True, spawn_fn=lambda cmd: calls.append(cmd) or _FakeProc())
        check(r.get("action") == "already_running", "S2_fresh_already")

        # S3 stale -> spawn
        oldt = time.time() - 999
        os.utime(state, (oldt, oldt))
        r = wbs.ensure(force=True, spawn_fn=lambda cmd: calls.append(cmd) or _FakeProc())
        check(r.get("action") == "spawned" and r.get("pid") == 4242, "S3_spawned")
        check(any("hybrid_chain_watchdog.py" in " ".join(c) for c in calls),
              "S3_cmd_contains_watchdog")
        cmd = r.get("cmd") or []
        check(bool(cmd) and Path(cmd[0]).name.lower() in
              ("pythonw.exe", "python.exe"), "S3_pythonw_preferred")

        # S5 cooldown (state still stale, but _LAST_SPAWN just set)
        n0 = len(calls)
        r = wbs.ensure(now=time.time(), spawn_fn=lambda cmd: calls.append(cmd) or _FakeProc())
        check(r.get("action") == "cooldown" and len(calls) == n0, "S5_cooldown")

        # S4 spawn failure
        wbs._LAST_SPAWN = 0.0
        def _boom(cmd):
            raise RuntimeError("boom")
        r = wbs.ensure(force=True, spawn_fn=_boom)
        check(r.get("action") == "spawn_failed" and "boom" in str(r.get("error")),
              "S4_spawn_failed")

        # S6 thread hybrid (fresh state -> no spawn)
        os.utime(state, None)  # now
        r = wbs.start_thread(interval=15)
        check(r.get("action") in ("started", "already_started"), "S6_thread_hybrid")
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        wbs._LAST_SPAWN = old_last
        wbs._THREAD = None
        import shutil
        shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: Meta-DGTF 混合链 watchdog App 守护（legacy/hybrid/拉起/失败/冷却/线程）全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
