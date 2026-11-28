# -*- coding: utf-8 -*-
"""判据：混合链守护（掉线才拉起 / 加载中不重复 / 退避 / 健康不动作）。"""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def _load():
    p = ROOT / "scripts" / "hybrid_chain_watchdog.py"
    spec = importlib.util.spec_from_file_location("wb_watchdog_t", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    w = _load()
    td = tempfile.mkdtemp()
    old_state, old_targets, old_log = w.STATE, w.TARGETS, w.LOG
    spawned = []

    class P:
        pid = 4242

    def spawn(cmd, fh):
        spawned.append(list(cmd))
        return P()

    try:
        w.STATE = Path(td) / "state.json"
        w.LOG = Path(td) / "log.txt"
        w.TARGETS = [{"id": "fake", "url": "http://127.0.0.1:1/models",
                      "port": 1, "grace": 100,
                      "cmd": ["python", "fake.py"], "log": Path(td) / "x.log"}]
        w._port_open = lambda p: False

        # 健康：不动作
        out = w.tick(restart=True, probe_fn=lambda u: {"ok": True},
                     spawn_fn=spawn, now=1000.0)
        check(out["actions"] == [], "healthy_no_action")
        check(spawned == [], "healthy_no_spawn")

        # 掉线：第一次拉起
        down = lambda u: {"ok": False, "error": "refused"}
        out = w.tick(restart=True, probe_fn=down, spawn_fn=spawn, now=2000.0)
        check([a["action"] for a in out["actions"]] == ["spawned"],
              "down_spawn")
        check(len(spawned) == 1, "spawn_once")

        # grace 内：不重复拉起
        out = w.tick(restart=True, probe_fn=down, spawn_fn=spawn, now=2050.0)
        check(out["actions"] == [], "grace_no_duplicate")
        check(len(spawned) == 1, "spawn_still_one")

        # grace 后：允许再拉起
        out = w.tick(restart=True, probe_fn=down, spawn_fn=spawn, now=2200.0)
        check([a["action"] for a in out["actions"]] == ["spawned"],
              "after_grace_spawn")

        # 端口开着但未 ready：不重复拉起
        w._port_open = lambda p: True
        out = w.tick(restart=True, probe_fn=down, spawn_fn=spawn, now=9000.0)
        check(out["actions"] == [], "loading_no_duplicate")

        # dry-run 不拉起
        w._port_open = lambda p: False
        out = w.tick(restart=False, probe_fn=down, spawn_fn=spawn, now=20000.0)
        check([a["action"] for a in out["actions"]] == ["would_spawn"],
              "dry_run")
        check(len(spawned) == 2, "dry_run_no_spawn")

        # 目标里必须有 8080/8081/8774 三段
        w.TARGETS = old_targets
        ids = [t["id"] for t in w.TARGETS]
        for want in ("llama_8080", "forge_8081", "lodedb_8774"):
            check(want in ids, "target_" + want)
        check(any("lodedb_service.py" in " ".join(t["cmd"])
                  for t in w.TARGETS), "lodedb_cmd")
    finally:
        w.STATE, w.TARGETS, w.LOG = old_state, old_targets, old_log
        import shutil
        shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: 混合链守护（健康/拉起/grace/加载中/dry-run/目标）全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
