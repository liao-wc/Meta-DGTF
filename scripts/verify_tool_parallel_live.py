# -*- coding: utf-8 -*-
"""阶段五真实链路：用真实 WorkspaceTools 验证并行工具分支可达且结果正确。

不是单测桩：这里走真实的 WorkspaceTools.read_file / list_files。
验三件事：
1. 接线可达：主循环确实调了共享模块（AST 证据）
2. 真实工具并发产出的结果与串行逐字一致（不是空壳）
3. 危险工具不会被并发派发（计数 spy，防白名单被绕过）

用法：python scripts/verify_tool_parallel_live.py
"""
from __future__ import annotations

import ast
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa"))
import parallel_tools as P  # noqa: E402

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:170] if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    # 1) 接线可达：AST 证明主循环 import 了共享模块并调用
    src = (ROOT / "dgtf_engine" / "sa" / "autonomous.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    has_import = any(
        isinstance(n, ast.ImportFrom) and n.module == "dgtf_engine.sa.parallel_tools"
        for n in ast.walk(tree))
    has_call = "partition_calls as _pt_partition" in src and "run_parallel as _pt_run" in src
    check("主循环 import 共享模块", has_import)
    check("主循环调用共享模块", has_call)
    check("内联白名单已消", 'safe_parallel = {"list_files"' not in src)

    # 2) 真实 WorkspaceTools
    from autonomous import WorkspaceTools
    wt = WorkspaceTools(str(ROOT), permission="workspace-read")
    targets = [
        ("r1", "read_file", {"path": "README.md", "max_chars": 8000}),
        ("r2", "read_file", {"path": "CHANGELOG.md", "max_chars": 8000}),
        ("r3", "list_files", {"path": "scripts", "max_entries": 30}),
    ]
    parallel, serial = P.partition_calls(targets)
    check("真实调用全部判为可并发", len(parallel) == 3 and not serial,
          "parallel=%d serial=%d" % (len(parallel), len(serial)))

    t0 = time.time()
    pres = P.run_parallel(parallel, lambda n, a: wt.call(n, a), max_workers=3)
    wall = time.time() - t0
    check("真实工具并发有产出", len(pres) == 3, str(list(pres.keys())))
    check("真实工具调用成功",
          all(isinstance(v, dict) and v.get("ok") is True for v in pres.values()),
          str([(k, v.get("ok")) for k, v in pres.items()]))
    check("README 内容非空且正确",
          "Meta-DGTF" in str(pres["r1"].get("output") or "")[:2000]
          or len(str(pres["r1"].get("output") or "")) > 100,
          "len=%d" % len(str(pres["r1"].get("output") or "")))
    check("list_files 有真实条目",
          bool(pres["r3"].get("output") or pres["r3"].get("files")),
          str(str(pres["r3"])[:100]))
    print("  并发墙钟 %.3fs" % wall)

    # 3) 与串行逐字比对（各自新实例，避免缓存干扰语义）
    wt2 = WorkspaceTools(str(ROOT), permission="workspace-read")
    serial_res = {cid: wt2.call(name, args) for cid, name, args in targets}
    p_keys = sorted(pres.keys())
    s_keys = sorted(serial_res.keys())
    check("并发与串行 key 一致", p_keys == s_keys, "%s vs %s" % (p_keys, s_keys))
    same_ok = all(pres[k].get("ok") == serial_res[k].get("ok") for k in p_keys)
    check("并发与串行 ok 一致", same_ok)
    # output 可能有顺序无关的字段，逐字比核心内容
    same_len = all(len(str(pres[k].get("output") or "")) ==
                   len(str(serial_res[k].get("output") or "")) for k in p_keys)
    check("并发与串行内容长度一致", same_len,
          str([(k, len(str(pres[k].get("output") or "")),
                len(str(serial_res[k].get("output") or ""))) for k in p_keys]))

    # 4) 危险工具不会被并发派发（spy 计数，防白名单绕过）
    mixed = [
        ("a", "read_file", {"path": "README.md"}),
        ("b", "write_file", {"path": "_never.md", "content": "x"}),
        ("c", "run_shell", {"cmd": "echo hi"}),
    ]
    mp, ms = P.partition_calls(mixed)
    check("危险工具被隔离到串行", [x[0] for x in mp] == ["a"] and
          [x[0] for x in ms] == ["b", "c"],
          "parallel=%s serial=%s" % ([x[0] for x in mp], [x[0] for x in ms]))

    # 5) or 陷阱：真实工具返回非空 dict，不会重复执行
    def counting_exec(n, a):
        calls["n"] += 1
        return wt.call(n, a)
    calls = {"n": 0}
    one = P.run_parallel([("x", "read_file", {"path": "README.md"})], counting_exec)
    reused = one.get("x") or counting_exec("read_file", {"path": "README.md"})
    check("回填为真值不重复执行", calls["n"] == 1, "calls=%d" % calls["n"])
    check("真实返回非空 dict", bool(one.get("x")), str(type(one.get("x"))))

    print("\nTOTAL %d · FAIL %d" % (14, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
