"""Persistent Super Agent task queue with priority/retry/cancel."""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path




_THREAD_LOCKS = {}
_THREAD_LOCKS_GUARD = threading.Lock()


def _thread_lock(path):
    key = str(path)
    with _THREAD_LOCKS_GUARD:
        lock = _THREAD_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _THREAD_LOCKS[key] = lock
    return lock


class _FileLock:
    """Small cross-process lock (Windows/POSIX) for queue read-modify-write."""

    def __init__(self, path, timeout: float = 10.0):
        self.path = Path(path)
        self.timeout = max(0.1, float(timeout))
        self.fd = None
        self.thread_lock = None

    def __enter__(self):
        self.thread_lock = _thread_lock(self.path)
        self.thread_lock.acquire()
        deadline = time.time() + self.timeout
        while True:
            try:
                self.fd = os.open(str(self.path),
                                  os.O_CREAT | os.O_EXCL | os.O_RDWR)
                return self
            except (FileExistsError, PermissionError):
                if time.time() >= deadline:
                    self.thread_lock.release()
                    self.thread_lock = None
                    raise TimeoutError("task_queue_lock_timeout")
                time.sleep(0.01)

    def __exit__(self, exc_type, exc, tb):
        try:
            if self.fd is not None:
                os.close(self.fd)
        finally:
            self.fd = None
            try:
                self.path.unlink()
            except OSError:
                pass
            if self.thread_lock is not None:
                self.thread_lock.release()
                self.thread_lock = None
        return False

class TaskQueue:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.path.with_suffix(".lock")

    def _locked(self):
        return _FileLock(self.lock_path)

    def _load(self):
        try:
            if self.path.is_file():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return list(data.get("tasks") or [])
        except Exception:
            pass
        return []

    def _save(self, tasks):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"tasks": tasks[-500:]},
                                  ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.path)

    def enqueue(self, task, priority=0, max_attempts=2, config=None):
        text = str(task or "").strip()
        if not text:
            raise ValueError("task_required")
        tasks = self._load()
        row = {"id": "q-" + uuid.uuid4().hex[:10], "task": text[:4000],
               "priority": int(priority or 0), "status": "queued",
               "attempts": 0, "max_attempts": max(1, int(max_attempts or 1)),
               "config": dict(config or {}), "created": time.time(),
               "started": 0.0, "finished": 0.0, "result": "",
               "error": ""}
        tasks.append(row)
        self._save(tasks)
        return dict(row)

    def list(self, status="", limit=100):
        rows = self._load()
        if status:
            rows = [r for r in rows if r.get("status") == status]
        rows.sort(key=lambda r: (-int(r.get("priority") or 0),
                                 float(r.get("created") or 0)))
        return rows[:max(1, int(limit or 100))]

    def get(self, task_id):
        for row in self._load():
            if row.get("id") == task_id:
                return dict(row)
        return None

    def claim(self, worker_id: str = "", lease_seconds: float = 300.0):
        with self._locked():
            tasks = self._load()
            queued = [r for r in tasks if r.get("status") == "queued"]
            queued.sort(key=lambda r: (-int(r.get("priority") or 0),
                                       float(r.get("created") or 0)))
            if not queued:
                return None
            row = queued[0]
            now = time.time()
            row["status"] = "running"
            row["attempts"] = int(row.get("attempts") or 0) + 1
            row["started"] = now
            row["worker_id"] = str(worker_id or "")
            row["lease_until"] = now + max(5.0, float(lease_seconds or 300))
            self._save(tasks)
            return dict(row)

    def recover_stale(self, max_age_seconds=1800):
        """Requeue running tasks whose worker/lease disappeared."""
        with self._locked():
            now = time.time()
            limit = max(1, int(max_age_seconds or 1800))
            tasks = self._load()
            changed = []
            for row in tasks:
                if row.get("status") != "running":
                    continue
                lease = float(row.get("lease_until") or 0)
                started = float(row.get("started") or 0)
                if started and now - started < limit:
                    continue
                if not started and lease > now:
                    continue
                row["error"] = "worker_stale_recovered"
                if int(row.get("attempts") or 0) < int(row.get("max_attempts") or 1):
                    row["status"] = "queued"
                    row["started"] = 0.0
                    row["worker_id"] = ""
                    row["lease_until"] = 0.0
                else:
                    row["status"] = "error"
                    row["finished"] = now
                changed.append(dict(row))
            if changed:
                self._save(tasks)
            return changed

    def complete(self, task_id, result=""):
        return self._update(task_id, status="done", result=str(result or "")[:20000],
                            finished=time.time(), error="")

    def fail(self, task_id, error=""):
        tasks = self._load()
        for row in tasks:
            if row.get("id") != task_id:
                continue
            row["error"] = str(error or "")[:4000]
            if int(row.get("attempts") or 0) < int(row.get("max_attempts") or 1):
                row["status"] = "queued"
            else:
                row["status"] = "error"
                row["finished"] = time.time()
            self._save(tasks)
            return dict(row)
        return None

    def cancel(self, task_id):
        tasks = self._load()
        for row in tasks:
            if row.get("id") == task_id:
                if row.get("status") in ("queued", "running"):
                    row["status"] = "cancelled"
                    row["finished"] = time.time()
                    self._save(tasks)
                return dict(row)
        return None

    def retry(self, task_id):
        tasks = self._load()
        for row in tasks:
            if row.get("id") == task_id and row.get("status") in ("error", "cancelled"):
                row["status"] = "queued"
                row["attempts"] = 0
                row["finished"] = 0.0
                row["error"] = ""
                self._save(tasks)
                return dict(row)
        return None

    def _update(self, task_id, **fields):
        tasks = self._load()
        for row in tasks:
            if row.get("id") == task_id:
                row.update(fields)
                self._save(tasks)
                return dict(row)
        return None

    def stats(self):
        rows = self._load()
        out = {"total": len(rows)}
        for key in ("queued", "running", "done", "error", "cancelled"):
            out[key] = sum(1 for r in rows if r.get("status") == key)
        return out
