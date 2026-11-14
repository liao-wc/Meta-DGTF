#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single-writer sharded acceptance for the 14 core suites.

- exclusive shard lock (one writer at a time);
- optional idle wait for App local jobs/queue;
- batches capped by --budget seconds (default 300s);
- per-batch evidence JSON + aggregate latest.json.
"""
import argparse
import json
import os
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import super_agent_full_check as fc  # noqa: E402

SILENT14 = [
    "ui_contract", "router", "coordinator", "session_permissions",
    "llm_key", "runtime", "browser", "gui_auth",
    "local_run", "no_queue", "main_no_queue", "send_idempotency",
    "goal_scope", "worktree",
]
LOCK = ROOT / "dgtf_memory" / "locks" / "super_agent_sharded_check.lock"
OUTDIR = ROOT / "docs" / "acceptance_shards"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def _pid_alive(pid):
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            _k32 = ctypes.windll.kernel32
            _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            _STILL_ACTIVE = 259
            h = _k32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION,
                                 False, pid)
            if not h:
                return False
            try:
                code = ctypes.c_ulong()
                if not _k32.GetExitCodeProcess(h, ctypes.byref(code)):
                    return False
                return code.value == _STILL_ACTIVE
            finally:
                _k32.CloseHandle(h)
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
            os.write(fd, str(os.getpid()).encode("ascii"))
            os.close(fd)
            return True
        except FileExistsError:
            try:
                pid = int(LOCK.read_text(encoding="utf-8").strip())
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


def _release():
    try:
        LOCK.unlink()
    except OSError:
        pass


def _app_idle():
    url = ("https://127.0.0.1:8765/api/agent/local/config?t=" + TOKEN)
    try:
        with urllib.request.urlopen(url, context=CTX, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8"))
        return (int(d.get("active_jobs") or 0) == 0
                and int(d.get("queued") or 0) == 0)
    except Exception:
        return False


def _wait_idle(limit=120):
    end = time.time() + limit
    while time.time() < end:
        if _app_idle():
            return True
        time.sleep(3)
    return _app_idle()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=300.0,
                    help="max seconds per shard (default 300)")
    ap.add_argument("--wait-idle", action="store_true",
                    help="wait until App local jobs/queue are idle")
    ap.add_argument("--idle-limit", type=float, default=120.0)
    ap.add_argument("--retries", type=int, default=1,
                    help="retry a failed suite once (transient races)")
    args = ap.parse_args()
    if not _acquire():
        print("another sharded/full check owns the lock")
        return 3
    try:
        if args.wait_idle:
            print("wait_idle", _wait_idle(args.idle_limit))
        meta = {name: (script, timeout) for name, script, timeout in fc.SCRIPTS}
        pending = [n for n in SILENT14 if n in meta]
        missing = [n for n in SILENT14 if n not in meta]
        OUTDIR.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        shards = []
        all_rows = []
        idx = 0
        while pending:
            idx += 1
            started = time.time()
            rows = []
            while pending:
                # 片内只做“检查点”切分：套件永远拿完整 timeout，跑完后再
                # 判断是否已到预算；绝不把套件截断成超时失败。
                if rows and (time.time() - started) >= args.budget:
                    break
                name = pending.pop(0)
                script, timeout = meta[name]
                path = ROOT / "scripts" / script
                t0 = time.time()
                attempts = 0
                while True:
                    attempts += 1
                    try:
                        proc, tail, ok = fc._run_script(path, float(timeout))
                        rc = int(getattr(proc, "returncode", -1))
                        err = "" if ok else ("rc=%s" % rc)
                    except Exception as exc:  # noqa: BLE001
                        ok, err, tail = False, type(exc).__name__ + ": " + str(exc)[:200], ""
                    if ok or attempts > max(0, args.retries):
                        break
                    try:
                        _logdir = ROOT / "dgtf_memory" / "full_check_logs"
                        _logdir.mkdir(parents=True, exist_ok=True)
                        (_logdir / ("retry_%s_%d.out" % (name, attempts))
                         ).write_text(tail or "", encoding="utf-8")
                    except Exception:
                        pass
                    print("RETRY " + name + " after: " + (err or "failed"))
                row = {"name": name, "ok": bool(ok),
                       "attempts": attempts,
                       "elapsed_s": round(time.time() - t0, 1),
                       "error": err, "tail": (tail or "")[-500:]}
                rows.append(row)
                all_rows.append(row)
                print(("PASS " if ok else "FAIL ") + name
                      + " " + str(row["elapsed_s"]) + "s")
            shard = {"schema": "dgtf.acceptance_shard.v1",
                     "stamp": stamp, "shard": idx,
                     "budget_s": args.budget,
                     "elapsed_s": round(time.time() - started, 1),
                     "rows": rows,
                     "ok": all(r["ok"] for r in rows) and bool(rows)}
            (OUTDIR / ("shard_%02d_%s.json" % (idx, stamp))).write_text(
                json.dumps(shard, ensure_ascii=False, indent=2),
                encoding="utf-8")
            shards.append(shard)
        summary = {"schema": "dgtf.acceptance_sharded.v1",
                   "stamp": stamp, "suite_set": "silent14",
                   "missing": missing, "shards": shards,
                   "passed": sum(1 for r in all_rows if r["ok"]),
                   "total": len(all_rows),
                   "ok": bool(all_rows) and all(r["ok"] for r in all_rows)}
        (OUTDIR / "latest.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8")
        print(json.dumps({k: summary[k] for k in (
            "ok", "passed", "total", "stamp", "missing")},
            ensure_ascii=False))
        return 0 if summary["ok"] else 1
    finally:
        _release()


if __name__ == "__main__":
    sys.exit(main())
