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
