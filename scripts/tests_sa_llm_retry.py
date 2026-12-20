# -*- coding: utf-8 -*-
"""SA 云端重试判据：402 余额不足不得重试，429 限流仍退避重试。

纯函数 + mock client，零网络、秒级；进 fast_gate 与 final_acceptance。
自带变异体：若把 402 加回 transient，402_calls_once 立即判红。
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.arch.action_governor import (  # noqa: E402
    _cloud_complete_retry, _is_transient_cloud_error,
)


def main():
    checks = []

    def check(name, cond, detail=None):
        checks.append((name, bool(cond), detail))

    for s in ("402", "402 Payment Required", "HTTP 402: Insufficient Balance"):
        check("402_not_transient", not _is_transient_cloud_error(s), s)
    for s in ("429", "Too Many Requests", "rate limit exceeded",
              "temporarily unavailable"):
        check("429_transient", _is_transient_cloud_error(s), s)
    check("timeout_not_transient",
          not _is_transient_cloud_error("TimeoutError: read timed out"),
          "timeout")

    orig_sleep = time.sleep
    time.sleep = lambda _s: None
    try:
        class Fake402:
            def __init__(self):
                self.n = 0

            def complete(self, *a, **k):
                self.n += 1
                raise RuntimeError("402 Payment Required")

        c1 = Fake402()
        try:
            _cloud_complete_retry(c1, "s", "u")
        except Exception:
            pass
        check("402_calls_once", c1.n == 1, {"n": c1.n})

        class Fake429:
            def __init__(self):
                self.n = 0

            def complete(self, *a, **k):
                self.n += 1
                if self.n < 3:
                    raise RuntimeError("429 Too Many Requests")
                return "OK"

        c2 = Fake429()
        r = _cloud_complete_retry(c2, "s", "u")
        check("429_retries_to_success", r == "OK" and c2.n == 3,
              {"n": c2.n, "result": r})
    finally:
        time.sleep = orig_sleep

    ok = all(c[1] for c in checks)
    for name, passed, detail in checks:
        print(("PASS " if passed else "FAIL ") + name, detail or "")
    print("cloud retry contract: %s (%d/%d)" % (
        "PASS" if ok else "FAIL", sum(c[1] for c in checks), len(checks)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
