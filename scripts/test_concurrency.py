# -*- coding: utf-8 -*-
"""并发锁自检：同题互斥 + 异题并行 + 释放后可再取。

此前该文件是一个占位桩：无论断言结果如何都硬编码打印
"TOTAL 0 FAIL ..."，导致 fidelity_gate 里的 concurrency 检查永远判红。
本版改为真实计数并据此设置退出码（rc=0 全过）。
"""
import sys
from pathlib import Path

ROOT = Path(".").resolve()
sys.path.insert(0, str(ROOT / "dgtf_engine"))

from dgtf_v2.concurrency import QuestionLock  # noqa: E402

Q_SAME = "concurrency-lock-selftest-same-question"
Q_OTHER = "concurrency-lock-selftest-other-question"


def main() -> int:
    root = ROOT / "outputs" / "_locks"
    a = QuestionLock(root, Q_SAME, timeout=0)
    b = QuestionLock(root, Q_SAME, timeout=0)
    c = QuestionLock(root, Q_OTHER, timeout=0)
    checks = []

    def ck(name, cond):
        checks.append((name, bool(cond)))
        print(("PASS " if cond else "FAIL ") + name, flush=True)

    try:
        ck("same_question_first_acquire", a.acquire() is True)
        ck("same_question_second_blocked", b.acquire() is False)
        ck("different_question_parallel", c.acquire() is True)
        a.release()
        c.release()
        got = b.acquire()
        ck("reacquire_after_release", got is True)
        if got:
            b.release()
    finally:
        a.release()
        b.release()
        c.release()

    passed = sum(1 for _, ok in checks if ok)
    failed = len(checks) - passed
    print("TOTAL %d PASS %d FAIL %d concurrency lock mutual exclusion "
          "same-question, parallel different-question" % (len(checks), passed, failed))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
