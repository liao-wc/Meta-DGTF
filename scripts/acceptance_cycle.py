#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Production acceptance cycle: FAST GATE + single-writer silent14.

Single-writer lock; writes one combined evidence file so a periodic patrol can
verify both gates without re-reading scattered artifacts.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "dgtf_memory" / "locks" / "acceptance_cycle.lock"
OUT = ROOT / "docs" / "acceptance_cycle_latest.json"


def _pid_alive(pid):
    try:
        pid = int(pid)
    except Exception:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            try:
                code = ctypes.c_ulong()
                return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259
            finally:
                k.CloseHandle(h)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _acquire():
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(30):
        try:
            fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                pid = int(LOCK.read_text().strip())
            except Exception:
                pid = 0
            if pid and not _pid_alive(pid):
                try:
                    LOCK.unlink()
                except OSError:
                    pass
                continue
            return False
        except OSError:
            return False
    return False


def _run(args, timeout):
    t = time.time()
    try:
        p = subprocess.run(args, cwd=str(ROOT), capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
        return {"rc": p.returncode, "elapsed_s": round(time.time() - t, 1),
                "tail": ((p.stdout or "") + (p.stderr or ""))[-1200:]}
    except subprocess.TimeoutExpired:
        return {"rc": -1, "timeout": True,
                "elapsed_s": round(time.time() - t, 1), "tail": ""}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-gate", action="store_true")
    ap.add_argument("--skip-silent14", action="store_true")
    ap.add_argument("--skip-regression", action="store_true")
    ap.add_argument("--skip-secret-scan", action="store_true")
    ap.add_argument("--skip-human-confirm-ui", action="store_true")
    ap.add_argument("--gate-max-age", type=float, default=600.0)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    if not _acquire():
        print("another acceptance cycle is running")
        return 3
    try:
        _cycle_t0 = time.time()
        result = {"schema": "dgtf.acceptance_cycle.v1", "ts": _cycle_t0,
                  "steps": {}}
        try:
            _free_gb = shutil.disk_usage(ROOT).free / 1024 ** 3
            _disk = {"free_gb_before": round(_free_gb, 1), "reclaimed": False}
            if _free_gb < 15.0:
                _cl = _run([sys.executable,
                            "scripts/cleanup_old_worktrees.py", "--apply",
                            "--target-free-gb", "30"], 300)
                _disk["cleanup"] = _cl
                _disk["reclaimed"] = _cl.get("rc") == 0
            result["steps"]["disk_guard"] = _disk
        except Exception as _dg_exc:  # noqa: BLE001
            result["steps"]["disk_guard"] = {"error": str(_dg_exc)[:200]}
        ok = True
        if not args.skip_gate:
            _cached = None
            try:
                _fg = json.loads((ROOT / "docs" / "fast_gate_latest.json")
                                 .read_text(encoding="utf-8"))
                _age = time.time() - float(_fg.get("ts") or 0)
                if (_fg.get("ok") and int(_fg.get("passed") or 0) ==
                        int(_fg.get("total") or 0) and _age <= args.gate_max_age):
                    _cached = {"rc": 0, "cached": True,
                               "age_s": round(_age, 1),
                               "passed": _fg.get("passed"),
                               "total": _fg.get("total"),
                               "elapsed_s": 0.0}
            except Exception:
                _cached = None
            if _cached:
                result["steps"]["fast_gate"] = _cached
            else:
                # 先同步 README/snapshot 数字，避免把文档漂移浪费成一次失败 gate；
                # 若 gate 仍失败，再同步重试一次兜底。
                _run([sys.executable, "scripts/sync_readme_numbers.py",
                      "--write"], 120)
                _run([sys.executable, "scripts/sync_snapshot_numbers.py",
                      "--write"], 120)
                g = _run([sys.executable, "fast_gate.py"], 900)
                if g["rc"] != 0:
                    result["steps"]["fast_gate_initial"] = g
                    _run([sys.executable, "scripts/sync_readme_numbers.py",
                          "--write"], 120)
                    _run([sys.executable, "scripts/sync_snapshot_numbers.py",
                          "--write"], 120)
                    g = _run([sys.executable, "fast_gate.py"], 900)
                result["steps"]["fast_gate"] = g
            ok = ok and result["steps"]["fast_gate"]["rc"] == 0
        if not args.skip_silent14:
            s = _run([sys.executable, "scripts/super_agent_sharded_check.py",
                      "--wait-idle", "--budget", "300"], 1800)
            result["steps"]["silent14"] = s
            ok = ok and s["rc"] == 0
        if not args.skip_regression:
            reg = _run([sys.executable,
                        "scripts/test_answer_gates_early_solve.py"], 180)
            result["steps"]["answer_gates_ordering_regression"] = reg
            ok = ok and reg["rc"] == 0
        if not args.skip_secret_scan:
            sec = _run([sys.executable, "scripts/secret_scan.py"], 60)
            result["steps"]["secret_scan"] = sec
            ok = ok and sec["rc"] == 0
        if not args.skip_human_confirm_ui:
            hc = _run([sys.executable,
                       "scripts/super_agent_human_confirm_ui_check.py"], 180)
            result["steps"]["human_confirm_ui"] = hc
            ok = ok and hc["rc"] == 0
        try:
            sh = json.loads((ROOT / "docs" / "acceptance_shards" /
                             "latest.json").read_text(encoding="utf-8"))
            result["silent14_summary"] = {k: sh.get(k) for k in (
                "ok", "passed", "total", "stamp", "suite_set")}
        except Exception:
            result["silent14_summary"] = {}
        try:
            fg = json.loads((ROOT / "docs" / "fast_gate_latest.json")
                            .read_text(encoding="utf-8"))
            result["fast_gate_summary"] = {k: fg.get(k) for k in (
                "ok", "passed", "total", "app", "engine")}
        except Exception:
            result["fast_gate_summary"] = {}
        result["wall_s"] = round(time.time() - _cycle_t0, 1)
        try:
            _slow = []
            _sh = json.loads((ROOT / "docs" / "acceptance_shards" /
                              "latest.json").read_text(encoding="utf-8"))
            for _s in _sh.get("shards") or []:
                for _r in _s.get("rows") or []:
                    _slow.append((float(_r.get("elapsed_s") or 0),
                                  _r.get("name")))
            result["slowest_suites"] = [
                {"name": n, "elapsed_s": e}
                for e, n in sorted(_slow, reverse=True)[:3]]
        except Exception:
            result["slowest_suites"] = []
        result["ok"] = bool(ok)
        _out = Path(args.out)
        _out.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                        encoding="utf-8")
        print(json.dumps({k: result[k] for k in (
            "ok", "fast_gate_summary", "silent14_summary")},
            ensure_ascii=False, indent=1))
        return 0 if ok else 1
    finally:
        try:
            LOCK.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
