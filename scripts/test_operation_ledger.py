# -*- coding: utf-8 -*-
"""SA 副作用幂等账本判据：确定性 operation_id、回放、失败、持久化、接线。"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_engine.sa import operation_ledger as ol  # noqa: E402

checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if not cond else ""))


def main() -> int:
    scope = ol.scope_hash("任务原文", "role-a")
    args = {"path": "docs/x.md", "content": "hello"}
    oid1 = ol.operation_id(scope, "write_file", args, "call-1")
    oid2 = ol.operation_id(scope, "write_file", {"content": "hello", "path": "docs/x.md"}, "call-1")
    ck("op_id_deterministic", oid1 == oid2 and len(oid1) == 32)
    ck("op_id_varies_call", ol.operation_id(scope, "write_file", args, "call-2") != oid1)
    ck("mutating_detect", ol.is_mutating("write_file") and ol.is_mutating("unknown_tool")
       and not ol.is_mutating("read_file"))

    with tempfile.TemporaryDirectory() as td:
        led = ol.Ledger(root=td)
        calls = []

        def exec_ok():
            calls.append(1)
            return {"ok": True, "bytes": 12}

        r1, m1 = led.guard(scope, "write_file", args, "call-1", exec_ok)
        r2, m2 = led.guard(scope, "write_file", args, "call-1", exec_ok)
        ck("first_executes", r1.get("ok") and len(calls) == 1 and not m1.get("replayed"), m1)
        ck("second_replays", r2.get("ok") and len(calls) == 1 and m2.get("replayed"), m2)

        # 新 Ledger 实例（模拟进程重启）仍应回放
        led2 = ol.Ledger(root=td)
        r3, m3 = led2.guard(scope, "write_file", args, "call-1", exec_ok)
        ck("persistent_replay", r3.get("bytes") == 12 and len(calls) == 1 and m3.get("replayed"), m3)

        # 只读工具不包裹
        ro, rm = led.guard(scope, "read_file", {"path": "x"}, "call-r", exec_ok)
        ck("read_unwrapped", len(calls) == 2 and rm.get("guarded") is False, rm)

        # 失败不落 done，可重试
        def exec_fail():
            calls.append(1)
            raise RuntimeError("boom")

        try:
            led.guard(scope, "edit_file", {"path": "y"}, "call-f", exec_fail)
        except RuntimeError:
            pass
        after = calls[:]
        r4, m4 = led.guard(scope, "edit_file", {"path": "y"}, "call-f", exec_ok)
        ck("failure_retryable", not m4.get("replayed") and len(calls) == len(after) + 1, m4)

        p = Path(td) / ol.LEDGER_REL
        ck("ledger_file", p.is_file() and p.stat().st_size > 0)
        raw = p.read_text(encoding="utf-8")
        ck("no_task_raw", "任务原文" not in raw)

    src = (ROOT / "dgtf_engine" / "sa" / "autonomous.py").read_text(
        encoding="utf-8", errors="replace")
    ck("wired_ledger", "_op_ledger.guard(" in src and "_OperationLedger" in src)

    n_fail = sum(1 for _, ok, _ in checks if not ok)
    print("TOTAL %d PASS %d FAIL %d operation_ledger" %
          (len(checks), len(checks) - n_fail, n_fail))
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
