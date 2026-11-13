# -*- coding: utf-8 -*-
"""多任务并发锁：按问题分锁，原子创建目录；不同问题可并行。"""
import hashlib, json, os, shutil, time
from pathlib import Path


def _pid_alive(pid) -> bool:
    """跨平台 PID 存活判定。

    ★ Windows 上绝不能用 os.kill(pid, 0)：Python 里 CTRL_C_EVENT 的值就是 0，
      os.kill(pid, 0) 会被当作「向控制台进程组发送 Ctrl+C」，把父进程一起打断
      （实测 fidelity_gate 调 test_concurrency 时父进程收到 KeyboardInterrupt）。
      这里改用 OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION) 判句柄。
    """
    try:
        _p = int(pid)
    except (TypeError, ValueError):
        return False
    if _p <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            _h = ctypes.windll.kernel32.OpenProcess(0x1000, False, _p)
            if not _h:
                return False
            try:
                ctypes.windll.kernel32.CloseHandle(_h)
            except Exception:  # noqa: BLE001
                pass
            return True
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(_p, 0)
        return True
    except OSError:
        return False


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
                age = time.time() - self.path.stat().st_mtime
                # 死锁恢复：owner 进程已退出则立即清理，不再等 6 小时。
                _pid = 0
                try:
                    _pid = int(owner.get("pid") or 0)
                except (TypeError, ValueError):
                    _pid = 0
                _alive = _pid_alive(_pid)
                if _pid > 0 and not _alive:
                    shutil.rmtree(self.path, ignore_errors=True)
                    continue
                if age > 6 * 3600:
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
