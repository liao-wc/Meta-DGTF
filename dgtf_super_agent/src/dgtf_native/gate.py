# -*- coding: utf-8 -*-
"""Global native concurrency gate with adaptive limit, metrics and timeout."""
from __future__ import annotations

import os
import threading
import time


def _envf(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)) or default)
    except Exception:
        return float(default)


class NativeGate:
    def __init__(self, max_concurrent: int = 0, timeout_s: float = 0.0,
                 min_concurrent: int = 0, high_ms: float = 0.0,
                 low_ms: float = 0.0, initial_concurrent: int = 0):
        self.max_concurrent = max(1, int(max_concurrent or
                                          os.getenv("DGTF_NATIVE_MAX_CONCURRENT",
                                                    "2") or 2))
        _initial = int(initial_concurrent or
                            os.getenv("DGTF_NATIVE_INITIAL_CONCURRENT", "2") or 2)
        self.initial_concurrent = max(1, min(self.max_concurrent, _initial))
        self.min_concurrent = max(1, min(self.max_concurrent,
                                         int(min_concurrent or
                                             os.getenv("DGTF_NATIVE_MIN_CONCURRENT",
                                                       "1") or 1)))
        self.timeout_s = float(timeout_s or
                               os.getenv("DGTF_NATIVE_GATE_TIMEOUT", "120") or 120)
        self.high_ms = float(high_ms or _envf("DGTF_NATIVE_GATE_HIGH_MS", 45000))
        self.low_ms = float(low_ms or _envf("DGTF_NATIVE_GATE_LOW_MS", 25000))
        self.limit = self.initial_concurrent
        self.active = 0
        self.peak = 0
        self.total = 0
        self.rejected = 0
        self.waited = 0
        self.acquired = 0
        self.ewma_ms = 0.0
        self.ok_n = 0
        self.err_n = 0
        self.audit_fail_n = 0
        self._cond = threading.Condition()
        self._next_ticket = 0
        self._serving = 0

    def acquire(self) -> bool:
        deadline = time.time() + max(1.0, self.timeout_s)
        waited = False
        with self._cond:
            ticket = self._next_ticket
            self._next_ticket += 1
            while self.active >= self.limit or ticket != self._serving:
                remaining = deadline - time.time()
                if remaining <= 0:
                    self.rejected += 1
                    return False
                waited = True
                self._cond.wait(min(0.05, remaining))
            self._serving += 1
            self.active += 1
            self.acquired += 1
            self.total += 1
            self.peak = max(self.peak, self.active)
            if waited:
                self.waited += 1
            return True

    def release(self) -> None:
        with self._cond:
            self.active = max(0, self.active - 1)
            # 有排队 + 近期质量健康时，逐步把初始 2 提升到 max 3。
            if (self.limit < self.max_concurrent
                    and self.active >= self.limit
                    and self._next_ticket > self._serving
                    and self.ok_n > 0
                    and self.err_n == 0
                    and self.audit_fail_n == 0
                    and (self.ewma_ms <= 0 or self.ewma_ms < self.high_ms)):
                self.limit += 1
            self._cond.notify_all()

    def record_result(self, ok: bool, elapsed_ms: float = 0) -> dict:
        """Adaptive limit: slow/failed -> shrink; fast/healthy -> grow."""
        ms = max(0.0, float(elapsed_ms or 0))
        with self._cond:
            if ok:
                self.ok_n += 1
            else:
                self.err_n += 1
            if ms > 0:
                self.ewma_ms = (ms if self.ewma_ms <= 0
                                else 0.7 * self.ewma_ms + 0.3 * ms)
            bad = (not ok) or (self.ewma_ms > self.high_ms)
            good = ok and self.ewma_ms > 0 and self.ewma_ms < self.low_ms
            if bad:
                self.limit = max(self.min_concurrent, self.limit - 1)
            elif good and self.limit < self.max_concurrent:
                self.limit += 1
            self._cond.notify_all()
            return self.snapshot_locked()

    def record_audit(self, ok: bool) -> dict:
        """Audit feedback: only failures shrink the limit; pass is neutral."""
        with self._cond:
            if not ok:
                self.audit_fail_n += 1
                self.limit = max(self.min_concurrent, self.limit - 1)
                self._cond.notify_all()
            return self.snapshot_locked()

    def snapshot_locked(self) -> dict:
        total = self.ok_n + self.err_n
        return {"max_concurrent": self.max_concurrent,
                "min_concurrent": self.min_concurrent,
                "limit": self.limit,
                "initial_concurrent": self.initial_concurrent, "timeout_s": self.timeout_s,
                "active": self.active, "peak": self.peak,
                "total": self.total, "acquired": self.acquired,
                "waited": self.waited, "rejected": self.rejected,
                "ewma_ms": round(self.ewma_ms, 1),
                "error_rate": round(self.err_n / total, 4) if total else 0.0,
                "audit_fail_n": self.audit_fail_n,
                "queue_depth": max(0, self._next_ticket - self._serving)}

    def snapshot(self) -> dict:
        with self._cond:
            return self.snapshot_locked()


_GATE = None
_GATE_LOCK = threading.Lock()


def gate() -> NativeGate:
    global _GATE
    if _GATE is None:
        with _GATE_LOCK:
            if _GATE is None:
                _GATE = NativeGate()
    return _GATE
