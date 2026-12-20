# -*- coding: utf-8 -*-
"""SA 重复动作熔断判据。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_engine.sa.loop_guard import LoopGuard  # noqa: E402

checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if not cond else ""))


def main() -> int:
    g = LoopGuard(max_streak=3)
    r1 = g.check("read_file", {"path": "a.md"})
    r2 = g.check("read_file", {"path": "a.md"})
    r3 = g.check("read_file", {"path": "a.md"})
    ck("streak_counts", [r1["streak"], r2["streak"], r3["streak"]] == [1, 2, 3],
       [r1["streak"], r2["streak"], r3["streak"]])
    ck("blocks_on_third", r3["blocked"] is True and r1["blocked"] is False
       and r2["blocked"] is False, r3)
    r4 = g.check("read_file", {"path": "b.md"})
    ck("arg_change_resets", r4["streak"] == 1 and not r4["blocked"], r4)
    r5 = g.check("list_files", {"path": "a.md"})
    ck("tool_change_resets", r5["streak"] == 1 and not r5["blocked"], r5)
    # 参数 key 顺序不同应视为同一动作
    g2 = LoopGuard(max_streak=2)
    g2.check("write_file", {"a": 1, "b": 2})
    r = g2.check("write_file", {"b": 2, "a": 1})
    ck("canonical_args", r["blocked"] is True, r)
    g.reset()
    ck("reset", g.check("read_file", {"path": "b.md"})["streak"] == 1)

    src = (ROOT / "dgtf_engine" / "sa" / "autonomous.py").read_text(
        encoding="utf-8", errors="replace")
    ck("wired_loop_guard", "_LoopGuard(max_streak=3)" in src
       and "repeat_action_blocked" in src and "loop_guard_blocked" in src)

    n_fail = sum(1 for _, ok, _ in checks if not ok)
    print("TOTAL %d PASS %d FAIL %d loop_guard" %
          (len(checks), len(checks) - n_fail, n_fail))
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
