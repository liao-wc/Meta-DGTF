# -*- coding: utf-8 -*-
"""多任务并发锁：按问题分锁，原子创建目录；不同问题可并行。"""
import hashlib, json, os, shutil, time
from pathlib import Path


class QuestionLock:
    def __init__(self, root, question, timeout=0):
        self.root = Path(root)
        self.key = hashlib.sha1(str(question).encode("utf-8")).hexdigest()[:16]
        self.path = self.root / (self.key + ".lock")
        self.timeout = float(timeout or 0)
        self.held = False

    def acquire(self):
        self.root.mkdir(parents=True, exist_ok=True)
        end = time.time() + self.timeout
        while True:
            try:
                self.path.mkdir()
                (self.path / "owner.json").write_text(json.dumps(
                    {"pid": os.getpid(), "t": time.time()}), encoding="utf-8")
                self.held = True
                return True
            except FileExistsError:
                # 死锁恢复：owner pid 已死或锁目录过旧 → 清理后重试
                try:
                    owner = json.loads((self.path / "owner.json").read_text(encoding="utf-8"))
                except Exception:  # noqa: BLE001
                    owner = {}
                dead = False
                pid = int(owner.get("pid") or 0)
                if pid > 0:
                    try:
                        os.kill(pid, 0)
                    except OSError:
                        dead = True
                age = time.time() - self.path.stat().st_mtime
                if dead or age > 6 * 3600:
                    shutil.rmtree(self.path, ignore_errors=True)
                    continue
                if time.time() >= end:
                    return False
                time.sleep(0.2)

    def release(self):
        if self.held:
            shutil.rmtree(self.path, ignore_errors=True)
            self.held = False

    def __enter__(self):
        if not self.acquire():
            raise TimeoutError("question lock busy: %s" % self.key)
        return self

    def __exit__(self, *a):
        self.release()
