# -*- coding: utf-8 -*-
"""变异体自检：证明 route_kernel 三条判据有牙。

A) 去掉 STATE_ROUTE_ONLY 隔离 → 两条老判据必须红（前置 AnswerPolicy 截流）；
B) 把新判据的 answer_llm=True 改成 False → 新判据必须红（前置分支没被调用）。
不修改原文件，exec 变异副本。
"""
from __future__ import annotations

import io
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
SRC = ROOT / "dgtf_super_agent" / "tests" / "test_route_kernel.py"


def load_mutant(tag: str, replacements):
    src = SRC.read_text(encoding="utf-8")
    for old, new in replacements:
        assert old in src, "[%s] 变异锚点不存在：%s" % (tag, old[:80])
        src = src.replace(old, new)
    name = "mut_route_" + tag
    mod = types.ModuleType(name)
    mod.__file__ = str(SRC)
    sys.modules[name] = mod
    exec(compile(src, "<mut:%s>" % tag, "exec"), mod.__dict__)
    return mod


def passes(mod, method: str) -> bool:
    suite = unittest.TestLoader().loadTestsFromName(
        "TestRouteKernel." + method, mod)
    result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    return result.wasSuccessful()


def main() -> int:
    cases = [
        ("no_isolation_A",
         [("fallback=False, **STATE_ROUTE_ONLY)", "fallback=False)")],
         "test_fixed_is_state_driven_subroute"),
        ("no_isolation_B",
         [("fallback=True, **STATE_ROUTE_ONLY)", "fallback=True)")],
         "test_state_falls_back_to_fixed"),
        ("answer_off",
         [("fallback=False, answer_llm=True)", "fallback=False, answer_llm=False)")],
         "test_answer_policy_preempts_state_when_enabled"),
    ]
    killed = 0
    for tag, repl, method in cases:
        mod = load_mutant(tag, repl)
        ok = passes(mod, method)
        print("[%s] %-14s 变异=%s -> 原判据%s" %
              ("KILLED" if not ok else "SURVIVED", tag, method,
               "失败（有牙）" if not ok else "仍绿（无牙）"))
        killed += 0 if ok else 1
    print("\n变异体 %d/%d 被杀死" % (killed, len(cases)))
    return 0 if killed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
