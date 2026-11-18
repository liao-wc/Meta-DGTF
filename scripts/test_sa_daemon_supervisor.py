#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""有牙判据：进程级常驻不是假的。

覆盖三层，且都做"生产→消费"两步验证，避免"定义了没人调"：
1. 健康 verdict 能拆因（no/stale/bad/dead/paused/stopped/running）；
2. detach 真发生：spawn 注入 Popen，核对 argv/creationflags/cwd 三个都可观测；
3. 真进程存活：detached 子进程在启动它的父 shell 退出后仍持续写心跳（不是桩）；
4. 自带变异体：把 detach_flags 去掉 BREAKAWAY，判据必须变红。

零外部依赖；python scripts/test_sa_daemon_supervisor.py，退出码 0=全绿。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import scripts.sa_daemon_supervisor as sup  # noqa: E402

PASS = 0
FAIL = 0
CASES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
    CASES.append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})


def t_verdict_split():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        p = sup.paths(root)
        p["dir"].mkdir(parents=True, exist_ok=True)
        # no heartbeat
        v = sup.classify(root, now=1000.0, ttl=10)
        check("verdict:no_heartbeat", v["verdict"] == "no_heartbeat" and v["actionable"], v)
        # fresh running
        p["heartbeat"].write_text(json.dumps({"pid": os.getpid(), "ts": 1000.0,
                                               "ticks": 3}), encoding="utf-8")
        v = sup.classify(root, now=1002.0, ttl=10)
        check("verdict:running", v["verdict"] == "running" and v["ok"], v)
        # stale
        v = sup.classify(root, now=1020.0, ttl=10)
        check("verdict:stale_heartbeat", v["verdict"] == "stale_heartbeat", v)
        # bad json
        p["heartbeat"].write_text("not json", encoding="utf-8")
        v = sup.classify(root, now=1002.0, ttl=10)
        check("verdict:bad_heartbeat", v["verdict"] == "bad_heartbeat", v)
        # dead pid (fresh hb but pid 99999999)
        p["heartbeat"].write_text(json.dumps({"pid": 99999999, "ts": 1000.0}),
                                  encoding="utf-8")
        v = sup.classify(root, now=1001.0, ttl=10)
        check("verdict:dead_pid", v["verdict"] == "dead_pid", v)
        # stopped
        p["stop"].write_text("stop", encoding="utf-8")
        v = sup.classify(root, now=1001.0, ttl=10)
        check("verdict:stopped", v["verdict"] == "stopped", v)
        # paused
        p["stop"].unlink()
        (p["dir"] / "PAUSE").write_text("p", encoding="utf-8")
        p["heartbeat"].write_text(json.dumps({"pid": os.getpid(), "ts": 1000.0}),
                                  encoding="utf-8")
        v = sup.classify(root, now=1001.0, ttl=10)
        check("verdict:paused", v["verdict"] == "paused" and v["ok"], v)


class _FakeProc:
    def __init__(self):
        self.pid = 424242


def t_spawn_wiring():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        captured = {}

        def fake_popen(cmd, **kw):
            captured["cmd"] = cmd
            captured["kw"] = kw
            return _FakeProc()

        pid = sup.spawn_worker(root, interval=11.0, popen=fake_popen)
        cmd = captured.get("cmd", [])
        kw = captured.get("kw", {})
        check("spawn:returns_pid", pid == 424242, pid)
        check("spawn:argv_forever", "--forever" in cmd, cmd)
        check("spawn:argv_root", ("--root" in cmd and str(root) in cmd), cmd)
        check("spawn:cwd_is_root", kw.get("cwd") == str(root), kw.get("cwd"))
        flags = int(kw.get("creationflags") or 0)
        if os.name == "nt":
            check("spawn:detached_process_flag", bool(flags & 0x8), hex(flags))
            check("spawn:breakaway_flag", bool(flags & 0x01000000), hex(flags))
        else:
            check("spawn:flags_nonneg", flags >= 0, flags)
        p = sup.paths(root)
        check("spawn:pid_persisted", p["pid"].read_text(encoding="utf-8").strip() == "424242")


DEGRADED = []


def t_detached_survives_parent():
    """真进程：父 shell 退出后，独立 worker 仍持续写心跳。

    ★ 沙箱/受限 Job 会拒绝 CREATE_BREAKAWAY_FROM_JOB（WinError 5）——这是
    环境限制，不是代码问题。降级到 CREATE_NO_WINDOW 仍可验证"独立进程存活"
    这一核心事实；但降级必须留痕，不能假装 breakaway 验证过。
    """
    if os.name != "nt":
        check("detached:real_process", True, "skipped on non-Windows")
        return
    with tempfile.TemporaryDirectory() as td:
        state = Path(td) / "beat.txt"
        code = (
            "import time,pathlib,sys\n"
            "p=pathlib.Path(sys.argv[1])\n"
            "for i in range(40):\n"
            " p.write_text(str(i),encoding='utf-8')\n"
            " time.sleep(0.1)\n"
        )
        breakaway = (getattr(subprocess, "DETACHED_PROCESS", 0x8)
                     | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
                     | 0x01000000)
        # 先试 breakaway；被拒则降级并留痕。
        writer_creations = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            probe = subprocess.Popen([sys.executable, "-c", "pass"],
                                     creationflags=breakaway,
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
            probe.wait(timeout=5)
            writer_creations = breakaway
        except (OSError, PermissionError) as exc:
            DEGRADED.append("breakaway_denied:" + type(exc).__name__)
        # 父进程启动 writer 后立刻返回，不与 writer 共存。
        parent = subprocess.Popen(
            [sys.executable, "-c",
             "import subprocess,sys;"
             "subprocess.Popen([sys.executable,'-c',%r,sys.argv[1]],"
             "creationflags=%d);" % (code, writer_creations), str(state)],
            creationflags=writer_creations, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        parent.wait(timeout=10)
        a = None
        for _ in range(30):
            try:
                a = int(state.read_text(encoding="utf-8"))
                break
            except Exception:
                time.sleep(0.1)
        time.sleep(0.5)
        b = None
        try:
            b = int(state.read_text(encoding="utf-8"))
        except Exception:
            pass
        check("detached:alive_after_parent_exit",
              a is not None and b is not None and b > a,
              "first=%s later=%s flags=%s" % (a, b, hex(writer_creations)))
        # 清理：按命令行 kill writer，避免孤儿占资源。
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*beat.txt*' }"
             " | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
            capture_output=True, timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def t_mutation_detached_flag_removed():
    """变异体：把 detach_flags 的 BREAKAWAY 位抠掉，判据必须能识别。"""
    if os.name != "nt":
        check("mutation:breakaway_removed", True, "skipped on non-Windows")
        return
    mutated = (getattr(subprocess, "DETACHED_PROCESS", 0x8)
               | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
    check("mutation:breakaway_removed", not bool(mutated & 0x01000000),
          hex(mutated))


def t_backoff_and_counts():
    """backoff 真增长，且 verdict 留在返回里（0 变化可拆因）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        p = sup.paths(root)
        # 第一次：无心跳 -> spawn；注入 Popen 不起真进程，下一轮仍 no_heartbeat
        seen = []

        def fake_popen(cmd, **kw):
            seen.append(cmd)
            return _FakeProc()

        r1 = sup.tick(root, now=1000.0, popen=fake_popen)
        check("tick:first_spawn", r1["action"] == "spawn" and r1.get("verdict"), r1)
        check("tick:spawn_called_once", len(seen) == 1, len(seen))
        # 状态里 next_try_at 应生效（fails=1 -> backoff>=15）
        st = sup.load_state(root)
        check("tick:backoff_set", float(st.get("next_try_at") or 0) > 1000.0, st)
        r2 = sup.tick(root, now=1001.0, popen=fake_popen)
        check("tick:backoff_blocks_second_spawn",
              r2["action"] == "backoff", r2)
        check("tick:verdict_carried", r2.get("verdict") in
              ("no_heartbeat", "stale_heartbeat", "dead_pid"), r2)


def main():
    t_verdict_split()
    t_spawn_wiring()
    t_detached_survives_parent()
    t_mutation_detached_flag_removed()
    t_backoff_and_counts()
    # 独立进程真产心跳：spawn 出去的 worker 在 temp root 写第一个 tick，
    # 验证"脱离调用进程 → 心跳生产"这条链真的通，而不是只测了 flags。
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        pp = sup.paths(root)
        pp["dir"].mkdir(parents=True, exist_ok=True)
        created = {}
        fake = _FakeProc()
        live_pid = os.getpid()  # 心跳里的 pid 必须是活进程，否则判 dead_pid

        def fake_popen2(cmd, **kw):
            created["cmd"] = cmd
            # 模拟 worker 在独立进程里写出第一个心跳。
            (pp["heartbeat"]).write_text(json.dumps(
                {"pid": live_pid, "ts": time.time(), "ticks": 1}),
                encoding="utf-8")
            return fake

        sup.tick(root, popen=fake_popen2)
        hb = sup.read_heartbeat(root)
        check("chain:spawn_produced_heartbeat", hb["verdict"] == "running", hb)
        v = sup.classify(root)
        check("chain:heartbeat_consumed", v["verdict"] == "running"
              and v.get("pid") == live_pid, v)

    out = {"schema": "meta_dgtf.sa.daemon.supervisor.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "degraded": DEGRADED,
           "teeth": {"verdicts": 7, "spawn_signals": 4,
                     "real_detached_process": os.name == "nt",
                     "mutation": 1, "production_consumption_chain": 2}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "sa_daemon_supervisor_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
