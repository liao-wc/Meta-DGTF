#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI for the Super Agent autonomy loop."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.autonomy.goal_store import GoalStore, seed_phases
from dgtf_super_agent.src.autonomy.loop import AutonomyLoop

_LOCK_FH = None


def _acquire_singleton(base: Path) -> bool:
    """总守护进程单例：同一时刻只允许一个 guard-only daemon。"""
    global _LOCK_FH
    lock = base / "dgtf_memory" / "autonomy" / "guardian.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        fh = lock.open("a+")
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _LOCK_FH = fh
        return True
    except Exception:
        return False


def _write_json(path: Path, data: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(str(tmp), str(path))
    except Exception:
        pass


def _write_heartbeat(base: Path, **kw) -> None:
    """总守护心跳：app_service_supervisor 以它判断是否让出 App 重启权。"""
    rec = {"pid": os.getpid(), "role": "app_chief_guardian",
           "ts": time.time(), "iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "mode": "guard_only"}
    rec.update(kw)
    _write_json(base / "dgtf_memory" / "autonomy" /
                "guardian_heartbeat.json", rec)


def _pid_alive(pid: int) -> bool:
    if not int(pid or 0):
        return False
    try:
        import psutil  # type: ignore
        return bool(psutil.pid_exists(int(pid)))
    except Exception:  # noqa: BLE001
        pass
    try:
        if os.name == "nt":
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if not h:
                return False
            ctypes.windll.kernel32.CloseHandle(h)
            return True
        os.kill(int(pid), 0)
        return True
    except Exception:  # noqa: BLE001
        return False


def _ensure_forever_daemon(base: Path, interval: float) -> dict:
    """guard-only 看护真实自主 daemon：掉线时自动拉起。"""
    auto = base / "dgtf_memory" / "autonomy"
    hb = auto / "daemon_heartbeat.json"
    if (auto / "STOP").exists():
        return {"spawned": False, "reason": "stopped"}
    try:
        rec = json.loads(hb.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        rec = {}
    pid = int(rec.get("pid") or 0)
    age = time.time() - float(rec.get("ts") or 0)
    limit = max(90.0, float(interval) * 4.0)
    if pid and _pid_alive(pid):
        # 进程活着但心跳旧：可能卡住，但不要起第二个 daemon 抢锁。
        return {"spawned": False, "pid": pid, "age_s": round(age, 1),
                "stale": bool(age > limit)}
    try:
        cmd = [sys.executable, str(Path(__file__).resolve()),
               "--forever", "--interval", str(max(10.0, float(interval))),
               "--root", str(base)]
        flags = 0x08000000 if os.name == "nt" else 0
        pr = subprocess.Popen(cmd, cwd=str(base), creationflags=flags,
                              stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,
                              stdin=subprocess.DEVNULL)
        return {"spawned": True, "pid": pr.pid,
                "reason": "heartbeat_stale_or_dead", "age_s": round(age, 1)}
    except Exception as exc:  # noqa: BLE001
        return {"spawned": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--goals", action="store_true")
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--guard-only", action="store_true",
                    help="只做 App/DSH 健康总守护，不跑目标循环")
    ap.add_argument("--once", action="store_true",
                    help="guard-only 模式只跑一轮（测试/启动自检用）")
    ap.add_argument("--forever", action="store_true",
                    help="run the loop until STOP marker appears (process-level daemon)")
    ap.add_argument("--steps", type=int, default=1)
    ap.add_argument("--interval", type=float, default=0.0)
    ap.add_argument("--tests", default="")
    ap.add_argument("--allow-rollback", action="store_true")
    ap.add_argument("--stop", action="store_true")
    ap.add_argument("--pause", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--add", default="")
    ap.add_argument("--priority", type=int, default=5)
    ap.add_argument("--questions", action="store_true",
                    help="list pending human questions")
    ap.add_argument("--ask", default="",
                    help="ask the human a question (for an autonomous goal)")
    ap.add_argument("--answer", default="", help="question id to answer")
    ap.add_argument("--reply", default="", help="answer text (with --answer)")
    a = ap.parse_args()
    base = Path(a.root).resolve()
    auto = base / "dgtf_memory" / "autonomy"
    auto.mkdir(parents=True, exist_ok=True)
    # ★ 2026-11-19：App 总守护常驻模式（不依赖目标循环是否还有 pending）。
    if a.guard_only:
        if not _acquire_singleton(base):
            print(json.dumps({"ok": True, "started": False,
                              "reason": "already_running"},
                             ensure_ascii=True))
            return 0
        from dgtf_super_agent.src.autonomy.guard import (
            next_interval as _next_interval, supervise as _sup)
        from dgtf_super_agent.src.autonomy.sensors import collect as _collect
        from dgtf_super_agent.src import mutual_watch as _mw
        n = 0
        interval = max(3.0, float(a.interval or 15.0))
        while True:
            n += 1
            if (auto / "STOP").exists():
                _write_heartbeat(base, ticks=n, stopped=True,
                                 interval=interval)
            else:
                # 先写一次当前 pid 的心跳：project_health 检查 autonomy_chief 时
                # 不会把“刚重启、旧心跳还没覆盖”的瞬间误判成 worker_down。
                _write_heartbeat(base, ticks=n, stopped=False,
                                 interval=interval)
                try:
                    s = _collect(str(base), check_app=True)
                    g = _sup(str(base), s)
                    _auto_daemon = _ensure_forever_daemon(base, interval)
                    # ★ 双向监督：后端写签名回执，并验证 agent 回执。
                    _agent_sup = _mw.verify_agent_checkin(max_age=900.0)
                    try:
                        _mw.backend_checkin(
                            {"ok": bool((s.get("app") or {}).get("ok"))
                                   and not bool(g.get("degraded")),
                             "warnings": [],
                             "checks": {"app_ok": (s.get("app") or {}).get("ok"),
                                        "degraded": g.get("degraded")}},
                            extra={"guard_ticks": n,
                                   "agent_supervision": _agent_sup})
                    except Exception:  # noqa: BLE001
                        pass
                    _sleep_s = _next_interval(interval, g)
                    _write_heartbeat(
                        base, ticks=n, stopped=False, interval=interval,
                        next_interval=_sleep_s,
                        app_ok=(s.get("app") or {}).get("ok"),
                        degraded=g.get("degraded"),
                        actions=g.get("actions") or [],
                        app_attempts=(g.get("state") or {}).get("app_attempts"),
                        app_outages=(g.get("state") or {}).get("app_outages"),
                        last_outage_s=(g.get("state") or {}).get("last_outage_s"),
                        app_pid=(g.get("state") or {}).get("app_pid"),
                        app_pid_changes=(g.get("state") or {}).get("app_pid_changes"),
                        external_app_pid_changes=(g.get("state") or {}).get(
                            "external_app_pid_changes"),
                        bge_repairs=(g.get("state") or {}).get("bge_repairs"),
                        tsa_repairs=(g.get("state") or {}).get("tsa_repairs"),
                        local_llm_repairs=(g.get("state") or {}).get(
                            "local_llm_repairs"),
                        app_pid_changes_1h=(g.get("state") or {}).get(
                            "app_pid_changes_1h"),
                        app_outages_1h=(g.get("state") or {}).get(
                            "app_outages_1h"),
                        app_flapping=(g.get("state") or {}).get("app_flapping"),
                        app_uptime_s=(g.get("state") or {}).get("app_uptime_s"),
                        project_ok=(g.get("state") or {}).get("project_ok"),
                        project_anomalies=(g.get("state")
                                           or {}).get("project_anomalies"),
                        lease_until=g.get("lease_until"),
                        auto_daemon=_auto_daemon,
                        agent_supervision=_agent_sup)
                except Exception as exc:  # noqa: BLE001
                    _write_heartbeat(base, ticks=n, interval=interval,
                                     error="%s: %s" % (
                                         type(exc).__name__, str(exc)[:200]))
            if a.once:
                return 0
            try:
                time.sleep(_sleep_s)
            except (NameError, UnboundLocalError):
                time.sleep(interval)
    if a.stop:
        (auto / "STOP").write_text("stop", encoding="utf-8")
        print("STOP requested")
        return 0
    if a.pause:
        (auto / "PAUSE").write_text("pause", encoding="utf-8")
        print("PAUSED")
        return 0
    if a.resume:
        for name in ("STOP", "PAUSE"):
            try:
                (auto / name).unlink()
            except Exception:
                pass
        print("RESUMED")
        return 0
    from dgtf_super_agent.src.autonomy.human_channel import HumanChannel
    hc = HumanChannel(base)
    if a.questions:
        print(json.dumps({"pending": hc.pending()}, ensure_ascii=True, indent=1))
        return 0
    if a.ask:
        q = hc.ask(a.ask, goal_id="cli")
        print(json.dumps(q, ensure_ascii=True, indent=1))
        return 0
    if a.answer:
        ans = hc.answer(a.answer, a.reply)
        print(json.dumps(ans or {"error": "question_not_pending"},
                         ensure_ascii=True, indent=1))
        return 0 if ans else 1
    store = GoalStore(base)
    if a.seed:
        rows = seed_phases(store)
        print(json.dumps({"seeded": [x["title"] for x in rows],
                          "stats": store.stats()}, ensure_ascii=True, indent=1))
    if a.add:
        g = store.add(a.add, a.add, priority=a.priority, source="cli")
        print(json.dumps(g, ensure_ascii=True, indent=1))
    if a.goals or a.status:
        print(json.dumps({"stats": store.stats(),
                          "goals": store.goals()}, ensure_ascii=True, indent=1))
    if a.run:
        loop = AutonomyLoop(base, interval=a.interval, tests=a.tests,
                            allow_rollback=a.allow_rollback)
        reports = loop.run(steps=max(1, a.steps), interval=a.interval)
        print(json.dumps(reports, ensure_ascii=True, indent=1))
    if a.forever:
        # 进程级守护循环：每轮 tick 写 status.json 心跳（供外部 supervisor 探测），
        # 只在 STOP 标记出现时退出；PAUSE 只跳过、不退出（可用 --resume 恢复）。
        loop = AutonomyLoop(base, interval=a.interval, tests=a.tests,
                            allow_rollback=a.allow_rollback)
        beat = auto / "daemon_heartbeat.json"
        n = 0
        while not loop.stopped():
            if not loop.paused():
                try:
                    report = loop.tick()
                except Exception as exc:  # noqa: BLE001
                    report = {"state": "error",
                              "error": "%s: %s" % (type(exc).__name__,
                                                   str(exc)[:300])}
                n += 1
                try:
                    beat.write_text(json.dumps(
                        {"pid": os.getpid(), "ticks": n, "ts": time.time(),
                         "state": str(report.get("state") or "")},
                        ensure_ascii=False), encoding="utf-8")
                except Exception:
                    pass
            time.sleep(max(1.0, a.interval or 10.0))
        try:
            beat.unlink()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
