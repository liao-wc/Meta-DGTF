# -*- coding: utf-8 -*-
"""Cross-process exclusive lock for small SA state files (V0.16.26).

同一进程内用线程本地计数实现可重入（同一线程嵌套 load→save 不会自锁），
跨进程用独立 `<path>.lock` 文件 + msvcrt/fcntl 非阻塞锁重试。锁只保护
读改写事务，不保护 step 执行（Mission step 期间仍可被 pause/stop 打断）。
"""
from __future__ import annotations

import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path

_HELD = threading.local()


def _held_map():
    m = getattr(_HELD, "held", None)
    if m is None:
        m = {}
        _HELD.held = m
    return m


def _key(path) -> str:
    try:
        return os.path.normcase(os.path.abspath(str(path)))
    except Exception:  # noqa: BLE001
        return str(path)


@contextmanager
def exclusive(path, timeout: float = 20.0):
    """对 data path 的读改写事务加跨进程排他锁（可重入）。"""
    key = _key(path)
    held = _held_map()
    if held.get(key, 0) > 0:
        held[key] += 1
        try:
            yield
        finally:
            held[key] -= 1
        return
    lock_path = Path(str(path) + ".lock")
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR)
    except Exception:
        # 锁文件都建不了时退回无锁（不阻塞调用方）；正常路径不会走到这里。
        yield
        return
    deadline = time.time() + max(0.1, float(timeout))
    locked = False
    try:
        if os.name == "nt":
            try:
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"0")
            except Exception:  # noqa: BLE001
                pass
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, 0)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except OSError:
                if time.time() >= deadline:
                    raise TimeoutError("file_lock_timeout: %s" % path)
                time.sleep(0.02)
        held[key] = 1
        try:
            yield
        finally:
            held[key] = 0
    finally:
        if locked:
            try:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, 0)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
            except Exception:  # noqa: BLE001
                pass
        try:
            os.close(fd)
        except Exception:  # noqa: BLE001
            pass


__all__ = ["exclusive"]
