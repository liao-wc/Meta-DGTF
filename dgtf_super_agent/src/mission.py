"""Persistent autonomous missions for Super Agent."""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path


def _dir(root):
    p = Path(root) / "dgtf_memory" / "super_agent_missions"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _path(root, mid):
    return _dir(root) / (str(mid) + ".json")


def _load(root, mid):
    p = _path(root, mid)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _save(root, row):
    import os as _os
    import time as _time
    import uuid as _uuid
    p = _path(root, row["id"])
    tmp = p.with_name(p.name + "." + str(_os.getpid()) + "."
                      + _uuid.uuid4().hex[:8] + ".tmp")
    tmp.write_text(json.dumps(row, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    last = None
    for _i in range(60):
        try:
            _os.replace(str(tmp), str(p))
            return
        except Exception as exc:
            last = exc
            _time.sleep(0.1)
    # Concurrent reader/RAG index can briefly lock the target; fall back
    # to an in-place write so mission state is never lost.
    try:
        p.write_text(tmp.read_text(encoding="utf-8"), encoding="utf-8")
        try:
            tmp.unlink()
        except Exception:
            pass
        return
    except Exception:
        pass
    try:
        tmp.unlink()
    except Exception:
        pass
    if last:
        raise last


def _pid_alive(pid):
    """Windows 用 OpenProcess 判活；os.kill(pid,0) 对 detached pythonw 会抛
    WinError 87，把活着的 owner 误判为死，导致运行中的 mission 被重复认领。"""
    try:
        pid = int(pid or 0)
    except Exception:
        return False
    if pid <= 0:
        return False
    import os
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            code = wintypes.DWORD()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return bool(ok) and int(code.value) == 259
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def create(root, goal, max_attempts=3, permission="read-only",
           max_wall=180, config=None, priority=0):
    text = str(goal or "").strip()
    if not text:
        raise ValueError("goal_required")
    now = time.time()
    cfg = dict(config or {})
    # ★ 2026-11-19：自检 mission 连续失败熔断。
    #   App 启动自检（source=guard）在过去 6h 内失败 >=3 且没有成功记录时，
    #   不再重复入队（否则每次 App 启动/每 10min 都产生一条 audit_blocked 失败）。
    if (str(cfg.get("source") or "") == "guard" and "启动自检" in text):
        try:
            same = [m for m in list_missions(root, 300)
                    if str(m.get("goal") or "").strip() == text[:8000]]
            recent = [m for m in same
                      if now - float(m.get("updated") or 0) < 21600]
            circuits = [m for m in recent
                        if m.get("status") == "blocked"
                        and str(m.get("error") or "").startswith("circuit_open")]
            if circuits:
                return circuits[0]
            fails = [m for m in recent if m.get("status") == "failed"]
            oks = [m for m in recent if m.get("status") == "done"]
            if len(fails) >= 3 and not oks:
                row = {"id": "mission-" + uuid.uuid4().hex[:10],
                       "goal": text[:8000], "status": "blocked",
                       "created": now, "updated": now, "attempts": 0,
                       "max_attempts": 1,
                       "permission": str(permission or "read-only"),
                       "max_wall": float(max_wall or 180),
                       "priority": int(priority or 0), "config": cfg,
                       "steps": [{"title": "circuit_breaker",
                                  "status": "done",
                                  "detail": "recent_failed=%d" % len(fails),
                                  "at": now}],
                       "result": "",
                       "error": "circuit_open_repeat_failures"}
                _save(root, row)
                return row
        except Exception:
            pass
    row = {"id": "mission-" + uuid.uuid4().hex[:10], "goal": text[:8000],
           "status": "queued", "created": now, "updated": now,
           "attempts": 0, "max_attempts": max(1, int(max_attempts or 3)),
           "permission": str(permission or "read-only"),
           "max_wall": float(max_wall or 180),
           "priority": int(priority or 0),
           "config": cfg, "steps": [], "result": "",
           "error": ""}
    _save(root, row)
    return row


def list_missions(root, limit=50):
    rows = []
    for p in sorted(_dir(root).glob("*.json"),
                    key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            rows.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
        if len(rows) >= max(1, int(limit or 50)):
            break
    return rows


def get(root, mid):
    return _load(root, mid)


def update(root, mid, **kw):
    row = _load(root, mid)
    if not row:
        return None
    row.update(kw)
    row["updated"] = time.time()
    _save(root, row)
    return row


def _claim_lock_path(root):
    return _dir(root) / ".claim.lock"


def higher_priority_queued(root, priority):
    for row in list_missions(root, 200):
        if (row.get("status") == "queued"
                and int(row.get("priority") or 0) > int(priority or 0)):
            return row
    return None


def claim_next(root, stale_seconds=1200):
    """Claim one mission with an OS-level cross-process lock."""
    import os
    p = _claim_lock_path(root)
    fh = None
    try:
        fh = open(p, "a+", encoding="utf-8")
        if os.name == "nt":
            import msvcrt
            import time as _tl
            _deadline = _tl.time() + 5.0
            while True:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if _tl.time() >= _deadline:
                        fh.close()
                        return None
                    _tl.sleep(0.05)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        fh.seek(0)
        fh.truncate()
        fh.write(str(os.getpid()))
        fh.flush()
    except Exception:
        try:
            if fh:
                fh.close()
        except Exception:
            pass
        return None
    try:
        return _claim_next_unlocked(root, stale_seconds)
    finally:
        try:
            if os.name == "nt":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            fh.close()
        except Exception:
            pass


def _claim_next_unlocked(root, stale_seconds=1200):
    now = time.time()
    _rows = list_missions(root, 200)
    _rows.sort(key=lambda x: (-int(x.get("priority") or 0),
                              float(x.get("created") or 0)))
    for row in _rows:
        if row.get("status") == "running":
            _owner = row.get("owner_pid")
            _stale = now - float(row.get("updated") or 0) > stale_seconds
            if (_owner and not _pid_alive(_owner)) or _stale:
                row.update({"status": "queued",
                            "error": "owner_dead" if (_owner and not _pid_alive(_owner))
                                     else "stale_recovered",
                            "owner_pid": 0, "updated": now})
                _save(root, row)
            else:
                continue
        if row.get("status") != "queued":
            continue
        try:
            if float(row.get("next_retry_at") or 0) > now:
                continue
        except Exception:
            pass
        if int(row.get("attempts") or 0) >= int(row.get("max_attempts") or 3):
            row.update({"status": "failed", "error": "max_attempts",
                        "updated": now})
            _save(root, row)
            continue
        row["status"] = "running"
        # Set the owner atomically with the claim so a second worker can
        # never see "running with no owner" and claim the same mission.
        try:
            import os as _os_claim
            row["owner_pid"] = _os_claim.getpid()
        except Exception:
            row["owner_pid"] = 0
        row["heartbeat"] = now
        row["next_retry_at"] = 0
        row["attempts"] = int(row.get("attempts") or 0) + 1
        row["updated"] = now
        _save(root, row)
        return row
    return None


def add_step(root, mid, title, status="done", detail=""):
    row = _load(root, mid)
    if not row:
        return
    row.setdefault("steps", []).append({
        "title": str(title)[:200], "status": str(status),
        "detail": str(detail)[:2000], "at": time.time()})
    row["updated"] = time.time()
    _save(root, row)


def finish(root, mid, status, result="", error=""):
    row = _load(root, mid)
    if not row:
        return None
    row.update({"status": status, "result": str(result or "")[:12000],
                "error": str(error or "")[:4000], "updated": time.time()})
    _save(root, row)
    return row
