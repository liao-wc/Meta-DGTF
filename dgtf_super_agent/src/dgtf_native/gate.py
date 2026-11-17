# -*- coding: utf-8 -*-
"""Global native concurrency gate: bounded slots + metrics + timeout fallback."""
from __future__ import annotations

import os
import threading
import time


class NativeGate:
    def __init__(self, max_concurrent: int = 0, timeout_s: float = 0.0):
        self.max_concurrent = max(1, int(max_concurrent or
                                          os.getenv("DGTF_NATIVE_MAX_CONCURRENT",
                                                    "3") or 3))
        self.timeout_s = float(timeout_s or
                               os.getenv("DGTF_NATIVE_GATE_TIMEOUT", "120") or 120)
        self._sem = threading.BoundedSemaphore(self.max_concurrent)
        self._lock = threading.Lock()
        self.active = 0
        self.peak = 0
        self.total = 0
        self.rejected = 0
        self.waited = 0
        self.acquired = 0

    def acquire(self) -> bool:
        deadline = time.time() + max(1.0, self.timeout_s)
        waited = False
        while True:
            ok = False
            try:
                if self._sem.acquire(timeout=0.05):
                    ok = True
            except Exception:
                ok = False
            if ok:
                with self._lock:
                    self.acquired += 1
                    self.total += 1
                    self.active += 1
                    self.peak = max(self.peak, self.active)
                    if waited:
                        self.waited += 1
                return True
            waited = True
            if time.time() >= deadline:
                with self._lock:
                    self.rejected += 1
                return False

    def release(self) -> None:
        with self._lock:
            self.active = max(0, self.active - 1)
        try:
            self._sem.release()
        except Exception:
            pass

    def snapshot(self) -> dict:
        with self._lock:
            return {"max_concurrent": self.max_concurrent,
                    "timeout_s": self.timeout_s, "active": self.active,
                    "peak": self.peak, "total": self.total,
                    "acquired": self.acquired, "waited": self.waited,
                    "rejected": self.rejected}


_GATE = None
_GATE_LOCK = threading.Lock()


def gate() -> NativeGate:
    global _GATE
    if _GATE is None:
        with _GATE_LOCK:
            if _GATE is None:
                _GATE = NativeGate()
    return _GATE
