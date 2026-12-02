# -*- coding: utf-8 -*-
"""SA self-release guardian.

Request queue -> release -> restart -> health verify -> rollback on failure.
Never touches cloud/external deployment. Local App only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.request
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEM = ROOT / "dgtf_memory"
AUTO = MEM / "autonomy"
REQUEST = AUTO / "self_release_request.json"
STATE = AUTO / "self_release_state.json"
HEARTBEAT = AUTO / "release_guard_heartbeat.json"
LOCK = AUTO / "release_guard.lock"
AUDIT = AUTO / "self_release_audit.jsonl"
LOG = MEM / "self_release.log"
SNAP_DIR = AUTO / "release_snapshots"
TARGET_PATHS = [
    "dgtf_app/server.py", "README.md", "CHANGELOG.md",
    "docs/app_version_latest.json", "docs/file_integrity_latest.json",
    "docs/PENDING_RELEASE.md", "docs/app_selftest_latest.json",
    "docs/fast_gate_latest.json", "docs/app_audit_latest.json",
    "docs/ui_audit_latest.json",
]


def _read_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default if default is not None else {}


def _write_json(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")


def _release_policy():
    try:
        p = AUTO.parent / "autonomy_policy.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _notify(kind, data=None):
    try:
        AUTO.mkdir(parents=True, exist_ok=True)
        row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "kind": kind, "data": data or {},
               "unread": True}
        with (AUTO / "notifications.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _audit(event, data=None):
    try:
        AUTO.mkdir(parents=True, exist_ok=True)
        row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "event": event, "data": data or {}}
        with AUDIT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _token():
    try:
        return (MEM / ".access_token").read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _health(timeout=20):
    t = _token()
    ctx = ssl._create_unverified_context()
    try:
        u = ("https://127.0.0.1:8765/api/health?full=1&t=" +
             urllib.parse.quote(t))
        with urllib.request.urlopen(u, context=ctx, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])}


def _health_info(h):
    a = (h or {}).get("app")
    if isinstance(a, dict):
        return a
    return {}


def _current_version():
    try:
        s = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
        m = re.search(r'APP_VERSION\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', s)
        return m.group(1) if m else ""
    except Exception:
        return ""


def _next_version(v):
    try:
        a = [int(x) for x in str(v).split(".")]
        while len(a) < 3:
            a.append(0)
        a[2] += 1
        return ".".join(str(x) for x in a[:3])
    except Exception:
        return ""


def _snapshot(tag):
    d = SNAP_DIR / tag
    d.mkdir(parents=True, exist_ok=True)
    copied = []
    for rel in TARGET_PATHS:
        src = ROOT / rel
        if not src.is_file():
            continue
        dst = d / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(rel)
    _write_json(d / "MANIFEST.json", {"ts": tag, "files": copied})
    return d, copied


def _restore(d):
    for rel in TARGET_PATHS:
        src = d / rel
        if not src.is_file():
            continue
        dst = ROOT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _stop_app():
    cmd = ("Get-CimInstance Win32_Process | Where-Object {$_.Name -match "
           "'pythonw.exe|python.exe' -and $_.CommandLine -match "
           "'dgtf_app[\\\\/]server.py'} | ForEach-Object { Stop-Process -Id "
           "$_.ProcessId -Force -ErrorAction SilentlyContinue }")
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                       cwd=str(ROOT), timeout=40)
        time.sleep(2)
        return True
    except Exception as exc:
        _audit("stop_app_error", {"error": str(exc)[:200]})
        return False


def _start_app():
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    runner = str(pyw) if pyw.is_file() else str(exe)
    flags = 0
    if os.name == "nt":
        flags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                 | getattr(subprocess, "DETACHED_PROCESS", 0x8)
                 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
                 | 0x01000000)
    logf = MEM / "app_stdout.log"
    try:
        fh = logf.open("ab")
    except Exception:
        fh = subprocess.DEVNULL
    try:
        try:
            p = subprocess.Popen(
                [runner, str(ROOT / "dgtf_app" / "server.py"),
                 "--port", "8765"],
                cwd=str(ROOT), stdout=fh, stderr=fh,
                stdin=subprocess.DEVNULL, creationflags=flags)
        except OSError:
            p = subprocess.Popen(
                [runner, str(ROOT / "dgtf_app" / "server.py"),
                 "--port", "8765"],
                cwd=str(ROOT), stdout=fh, stderr=fh,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return int(getattr(p, "pid", 0) or 0)
    finally:
        try:
            if fh is not subprocess.DEVNULL:
                fh.close()
        except Exception:
            pass


def _wait_health(target="", timeout=90):
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        h = _health(timeout=10)
        last = h
        ai = _health_info(h)
        if ai.get("version") and not h.get("warnings"):
            if not target or str(ai.get("version") or "") == target:
                return h
        time.sleep(3)
    return last or {"ok": False, "error": "health_timeout"}


def _ensure_release_note(target):
    try:
        p = ROOT / "docs" / "releases" / ("app-V" + target + ".md")
        if not p.is_file():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(
                "# Meta-DGTF App V" + target + "\n\n"
                "## 自发布\n\n"
                "- 由 SA self-release guardian 自动发布；\n"
                "- 预检/快照/重启/健康验证/失败回滚。\n",
                encoding="utf-8")
        return True
    except Exception as exc:
        _audit("release_note_error", {"error": str(exc)[:200]})
        return False


def _run_release(target):
    py = sys.executable
    cmd = [py, str(ROOT / "scripts" / "app_release.py"),
           "--version", target, "--cache-tag", target + "-self"]
    try:
        cp = subprocess.run(cmd, cwd=str(ROOT), capture_output=True,
                            text=True, encoding="utf-8", errors="replace",
                            timeout=900)
        out = (cp.stdout or "") + (cp.stderr or "")
        return {"ok": cp.returncode == 0 and "RELEASE READY" in out,
                "code": cp.returncode, "tail": out[-4000:]}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:300])}


def _state_load():
    d = _read_json(STATE, {})
    return d if isinstance(d, dict) else {}


def _in_cooldown(st, req):
    if req.get("force"):
        return False
    try:
        last = float(st.get("last_attempt_ts") or 0)
        cd = float(st.get("cooldown_s") or 1800)
    except Exception:
        return False
    return bool(last) and (time.time() - last) < cd


def _lock():
    AUTO.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except FileExistsError:
        try:
            pid = int(LOCK.read_text(encoding="utf-8").strip() or 0)
            if pid and not _pid_alive(pid):
                LOCK.unlink()
                return _lock()
        except Exception:
            pass
        return False
    except Exception:
        return False


def _unlock():
    try:
        LOCK.unlink()
    except Exception:
        pass


def _pid_alive(pid):
    try:
        out = subprocess.run(["tasklist", "/FI", "PID eq %d" % int(pid),
                              "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, timeout=10)
        return str(pid) in (out.stdout or "")
    except Exception:
        return False


def _version_from_server(path):
    try:
        s = Path(path).read_text(encoding="utf-8")
        m = re.search(r'APP_VERSION\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', s)
        return m.group(1) if m else ""
    except Exception:
        return ""


def _snapshots():
    out = []
    try:
        for p in sorted(SNAP_DIR.glob("*")):
            if p.is_dir() and (p / "MANIFEST.json").is_file():
                out.append(p.name)
    except Exception:
        pass
    return out


def _execute_rollback(req):
    tag = str(req.get("snapshot") or "").strip()
    snaps = _snapshots()
    if not tag:
        tag = snaps[-1] if snaps else ""
    if not tag or tag not in snaps:
        return {"ok": False, "error": "snapshot_not_found",
                "snapshot": tag, "available": snaps[-10:]}
    snap = SNAP_DIR / tag
    h = _health()
    if not _health_info(h).get("version"):
        return {"ok": False, "error": "app_unhealthy_before_rollback"}
    if h.get("warnings"):
        return {"ok": False, "error": "app_has_warnings_before_rollback",
                "warnings": h.get("warnings")}
    old = _current_version()
    target = _version_from_server(snap / "dgtf_app" / "server.py")
    _audit("rollback_start", {"snapshot": tag, "from": old, "to": target})
    _stop_app()
    _restore(snap)
    _start_app()
    hh = _wait_health(target=target, timeout=120)
    if _health_info(hh).get("version") and not hh.get("warnings") and \
            (not target or str(_health_info(hh).get("version")) == target):
        _audit("rollback_success", {"snapshot": tag,
                                    "version": _health_info(hh).get("version")})
        return {"ok": True, "action": "rollback", "snapshot": tag,
                "from": old, "target": target, "health": hh}
    _audit("rollback_health_failed", {"snapshot": tag, "health": hh})
    return {"ok": False, "error": "rollback_health_failed",
            "snapshot": tag, "target": target, "health": hh}


def _execute(req):
    pol = _release_policy()
    mode = str(pol.get("self_release_mode") or "auto").lower()
    if mode == "disabled":
        return {"ok": False, "error": "self_release_disabled_by_policy"}
    if mode == "approval" and not req.get("approved"):
        return {"ok": False, "error": "self_release_approval_required"}
    if str(req.get("action") or "") == "rollback":
        return _execute_rollback(req)
    target = str(req.get("version") or "")
    current = _current_version()
    if not target:
        target = _next_version(current)
    if not target:
        return {"ok": False, "error": "version_missing"}
    if target == current:
        return {"ok": False, "error": "version_same"}
    h = _health()
    if not _health_info(h).get("version"):
        return {"ok": False, "error": "app_unhealthy_before_release",
                "health": h}
    if h.get("warnings"):
        return {"ok": False, "error": "app_has_warnings_before_release",
                "warnings": h.get("warnings")}
    try:
        bal = (h.get("balance_guard") or {}).get("amount_cny")
        if bal is not None and float(bal) <= float(
                (h.get("balance_guard") or {}).get("threshold_cny") or 1):
            return {"ok": False, "error": "balance_guard_low", "balance": bal}
    except Exception:
        pass
    tag = time.strftime("%Y%m%d_%H%M%S")
    snap, copied = _snapshot(tag)
    _audit("snapshot", {"snapshot": str(snap.relative_to(ROOT)),
                        "files": copied, "from": current, "to": target})
    _ensure_release_note(target)
    _stop_app()
    rel = _run_release(target)
    _audit("release", {"target": target, "ok": rel.get("ok"),
                       "code": rel.get("code"),
                       "tail": str(rel.get("tail") or "")[-1200:]})
    if not rel.get("ok"):
        try:
            _restore(snap)
        except Exception:
            pass
        _start_app()
        return {"ok": False, "error": "release_failed",
                "detail": rel.get("tail") or rel.get("error"),
                "snapshot": str(snap.relative_to(ROOT))}
    _start_app()
    hh = _wait_health(target=target, timeout=120)
    if _health_info(hh).get("version") and not hh.get("warnings") and \
            str(_health_info(hh).get("version")) == target:
        _audit("release_success", {"target": target,
                                   "health": hh.get("version")})
        return {"ok": True, "target": target, "health": hh,
                "snapshot": str(snap.relative_to(ROOT))}
    # rollback
    _audit("health_failed_rollback", {"target": target,
                                      "health": hh})
    _stop_app()
    _restore(snap)
    _start_app()
    hb = _wait_health(timeout=120)
    return {"ok": False, "error": "health_failed_rolled_back",
            "target": target, "health": hh, "rollback_health": hb,
            "snapshot": str(snap.relative_to(ROOT))}


def run_once(root=None):
    global ROOT, MEM, AUTO, REQUEST, STATE, HEARTBEAT, LOCK, AUDIT, LOG, SNAP_DIR
    if root:
        ROOT = Path(root).resolve()
        MEM = ROOT / "dgtf_memory"
        AUTO = MEM / "autonomy"
        REQUEST = AUTO / "self_release_request.json"
        STATE = AUTO / "self_release_state.json"
        HEARTBEAT = AUTO / "release_guard_heartbeat.json"
        LOCK = AUTO / "release_guard.lock"
        AUDIT = AUTO / "self_release_audit.jsonl"
        LOG = MEM / "self_release.log"
        SNAP_DIR = AUTO / "release_snapshots"
    st = _state_load()
    AUTO.mkdir(parents=True, exist_ok=True)
    _write_json(HEARTBEAT, {"ts": time.time(), "pid": os.getpid(),
                            "role": "self_release_guard"})
    if not _lock():
        return {"ok": True, "action": "locked"}
    try:
        if not REQUEST.is_file():
            return {"ok": True, "action": "no_request"}
        req = _read_json(REQUEST, {})
        if _in_cooldown(st, req):
            return {"ok": True, "action": "cooldown",
                    "last_attempt_ts": st.get("last_attempt_ts"),
                    "cooldown_s": st.get("cooldown_s", 1800)}
        st["last_attempt_ts"] = time.time()
        st["attempts"] = int(st.get("attempts") or 0) + 1
        _write_json(STATE, st)
        out = _execute(req)
        st["last_result"] = "success" if out.get("ok") else "failed"
        st["last_target"] = out.get("target") or req.get("version") or ""
        st["last_error"] = out.get("error") or ""
        st["last_finished_ts"] = time.time()
        _write_json(STATE, st)
        _notify("self_release_success" if out.get("ok") else
                "self_release_failed",
                {"action": req.get("action") or "release",
                 "target": out.get("target") or req.get("version") or "",
                 "snapshot": out.get("snapshot") or req.get("snapshot") or "",
                 "error": out.get("error") or "",
                 "detail": str(out.get("detail") or "")[:600]})
        if out.get("ok"):
            _act = str(req.get("action") or "release")
            req["status"] = ("rolled_back" if _act == "rollback"
                             else "released")
            req["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            rec = AUTO / "self_release_receipts"
            rec.mkdir(parents=True, exist_ok=True)
            _write_json(rec / (time.strftime("%Y%m%d_%H%M%S") + ".json"),
                        {"request": req, "result": out})
            REQUEST.unlink()
        else:
            req["status"] = "failed"
            req["failed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            req["error"] = str(out.get("error") or "")[:500]
            _write_json(REQUEST.with_suffix(".failed.json"), req)
            try:
                REQUEST.unlink()
            except Exception:
                pass
        return out
    finally:
        _unlock()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval", type=float, default=60.0)
    ap.add_argument("--root", default="")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if a.once:
        out = run_once(a.root or None)
        print(json.dumps(out, ensure_ascii=True), flush=True)
        return 0 if out.get("ok") else 1
    while True:
        try:
            out = run_once(a.root or None)
            if out.get("action") not in ("no_request", "cooldown", None):
                print(json.dumps(out, ensure_ascii=True), flush=True)
        except Exception as exc:
            print(json.dumps({"ok": False, "error": str(exc)[:300]}),
                  flush=True)
        time.sleep(max(10.0, float(a.interval)))


if __name__ == "__main__":
    raise SystemExit(main())
