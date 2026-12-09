# -*- coding: utf-8 -*-
"""阶段五判据：只读工具并发执行（单元 + 真实线程池产出）。

零 LLM / 零服务；用真实 ThreadPoolExecutor 验证并发确实发生、结果保序。
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa"))
import parallel_tools as P  # noqa: E402

FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:180] if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    # 1) 白名单边界
    check("白名单含只读三件套",
          {"list_files", "read_file", "search_text"} <= set(P.SAFE_PARALLEL_TOOLS),
          str(sorted(P.SAFE_PARALLEL_TOOLS)))
    for dangerous in ("write_file", "delete_file", "run_shell", "delegate_task",
                      "parallel_delegate", "ask_user"):
        check("危险工具不并发: " + dangerous, dangerous not in P.SAFE_PARALLEL_TOOLS)

    # 2) 分片保序
    calls = [("c1", "read_file", {"path": "a"}),
             ("c2", "write_file", {"path": "b"}),
             ("c3", "search_text", {"q": "x"}),
             ("c4", "list_files", {}),
             ("c5", "run_shell", {"cmd": "x"})]
    par, ser = P.partition_calls(calls)
    check("并发分片正确", [c[0] for c in par] == ["c1", "c3", "c4"],
          str([c[0] for c in par]))
    check("串行分片正确", [c[0] for c in ser] == ["c2", "c5"],
          str([c[0] for c in ser]))
    check("分片不改变总调用数", len(par) + len(ser) == len(calls))

    # 3) 空/单条不建线程池
    check("空调用返回空", P.run_parallel([], lambda n, a: {"ok": True}) == {})
    one = P.run_parallel([("x", "read_file", {})],
                         lambda n, a: {"ok": True, "tag": "one"})
    check("单条也产出", one == {"x": {"ok": True, "tag": "one"}}, str(one))

    # 4) 真实并发：用 sleep + barrier 证明确实同时跑（不是串行）
    barrier = threading.Barrier(3, timeout=5)
    reached = {"n": 0}
    lock = threading.Lock()

    def slow_exec(name, args):
        with lock:
            reached["n"] += 1
        barrier.wait()  # 三个调用必须同时到达才放行；串行会超时
        time.sleep(0.02)
        return {"ok": True, "name": name}

    pcalls = [("a", "read_file", {}), ("b", "list_files", {}),
              ("c", "search_text", {})]
    t0 = time.time()
    cres = P.run_parallel(pcalls, slow_exec, max_workers=3)
    wall = time.time() - t0
    check("三调用真并发（barrier 通过）", reached["n"] == 3,
          "reached=%d" % reached["n"])
    check("并发墙钟 < 串行估时", wall < 0.5, "wall=%.3fs" % wall)
    check("并发结果按 id 回填", set(cres.keys()) == {"a", "b", "c"},
          str(list(cres.keys())))

    # 5) 异常隔离：一个炸了不影响其他
    def flaky(name, args):
        if name == "read_file":
            raise RuntimeError("boom")
        return {"ok": True, "name": name}

    eres = P.run_parallel(pcalls, flaky, max_workers=3)
    check("异常被隔离成结构化结果",
          eres["a"].get("ok") is False and "RuntimeError" in str(eres["a"].get("error")),
          str(eres["a"]))
    check("其他调用仍成功",
          eres["b"].get("ok") is True and eres["c"].get("ok") is True,
          str([eres["b"], eres["c"]]))

    # 6) merge_results 按原顺序，并发结果查表、串行就地执行
    merged = P.merge_results(calls, {"c1": {"ok": True, "v": 1},
                                     "c3": {"ok": True, "v": 3},
                                     "c4": {"ok": True, "v": 4}},
                             lambda n, a: {"ok": True, "v": "ser:" + n})
    check("merge 保持原调用顺序",
          [x[0] for x in merged] == ["c1", "c2", "c3", "c4", "c5"],
          str([x[0] for x in merged]))
    check("merge 串行项就地执行",
          merged[1][1]["v"] == "ser:write_file" and merged[4][1]["v"] == "ser:run_shell",
          str([merged[1][1], merged[4][1]]))
    check("merge 并发项未重复执行", merged[0][1]["v"] == 1)

    # 7) 审计统计
    st = P.stats(pcalls[:2], {"a": {"ok": True}, "b": {"ok": False}})
    check("stats 记录并发数", st.get("parallel_calls") == 2, str(st))
    check("stats 记录成功失败", st.get("ok") == 1 and st.get("failed") == 1, str(st))

    print("\nTOTAL %d · FAIL %d" % (24, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
