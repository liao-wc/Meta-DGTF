#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Serialize App version bump + commit across concurrent sessions.

Usage:
  python scripts/version_arbitrate.py --check --version 2.11.221
  python scripts/version_arbitrate.py --version 2.11.221 \
      --cache-tag 2.11.221-foo -m "fix(app): ..." -- dgtf_app/server.py

Guarantees:
- only one arbiter at a time (exclusive lock);
- requested version must be > current, otherwise auto-bumps patch;
- release and commit happen under the same lock;
- commit uses git_commit_serialized.py retry logic.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "dgtf_memory" / "locks" / "release_arbiter.lock"
VERSION_JSON = ROOT / "docs" / "app_version_latest.json"


def _run(args):
    return subprocess.run(args, cwd=str(ROOT), capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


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


def _current_version():
    try:
        d = json.loads(VERSION_JSON.read_text(encoding="utf-8"))
        v = str(d.get("version") or "").strip()
        if v:
            return v
    except Exception:
        pass
    try:
        for line in (ROOT / "dgtf_app" / "server.py").read_text(
                encoding="utf-8").splitlines():
            if line.startswith("APP_VERSION ="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return "0.0.0"


def _bump(v):
    parts = [int(x) for x in (v.split(".") + ["0", "0"])[:3]]
    parts[2] += 1
    return ".".join(str(x) for x in parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="")
    ap.add_argument("--cache-tag", default="")
    ap.add_argument("--message", "-m", default="")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--lock-check", action="store_true",
                    help="acquire/release the arbiter lock, then exit")
    ap.add_argument("--hold", type=float, default=3.0)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("paths", nargs="*")
    args = ap.parse_args()
    cur = _current_version()
    want = str(args.version or "").strip() or _bump(cur)
    if args.check:
        ok = want > cur
        print(json.dumps({"ok": ok, "current": cur, "requested": want,
                          "would_bump_to": want if ok else _bump(cur)},
                         ensure_ascii=False))
        return 0 if ok else 1
    if args.lock_check:
        if not _acquire():
            print(json.dumps({"ok": False, "lock": "busy"}))
            return 3
        try:
            print(json.dumps({"ok": True, "lock": "acquired",
                              "pid": os.getpid(), "current": cur}))
            time.sleep(max(0.0, float(args.hold)))
        finally:
            _release()
        return 0
    if not _acquire():
        print("another release arbiter is running", file=sys.stderr)
        return 3
    try:
        cur = _current_version()
        if want <= cur:
            if args.strict:
                print("requested version %s <= current %s" % (want, cur),
                      file=sys.stderr)
                return 2
            want = _bump(cur)
        tag = args.cache_tag or (want + "-serialized")
        rel = _run([sys.executable, "scripts/app_release.py",
                    "--version", want, "--cache-tag", tag])
        if rel.returncode != 0:
            print((rel.stdout or "") + (rel.stderr or ""), file=sys.stderr)
            return 1
        msg = args.message or ("release: " + want)
        cmd = [sys.executable, "scripts/git_commit_serialized.py",
               "-m", msg]
        if args.paths:
            cmd += ["--"] + list(args.paths)
        com = _run(cmd)
        out = ((com.stdout or "") + (com.stderr or "")).strip()
        print(json.dumps({"ok": com.returncode == 0,
                          "current": cur, "released": want,
                          "cache_tag": tag,
                          "commit_rc": com.returncode,
                          "commit": out[-500:]},
                         ensure_ascii=False, indent=1))
        return 0 if com.returncode == 0 else 1
    finally:
        _release()


if __name__ == "__main__":
    sys.exit(main())
