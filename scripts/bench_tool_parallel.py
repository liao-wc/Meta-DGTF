# -*- coding: utf-8 -*-
"""并行工具加速比基准（相对结论，同口径两臂）。

为什么需要它
------------
verify_tool_parallel_live.py 实测墙钟 0.008s，太快——那是缓存命中下的
微秒级本地 I/O，测不出并行收益，也不能据此宣称加速。

本脚本用**同口径两臂**测真实的并行收益，并诚实区分两类负载：
- 臂 A（慢 I/O，真实子进程）：每次工具调用启动一个 python 子进程做小量工作，
  这种「等待型」I/O 是并行真正能受益的场景（多门禁、多后端调用同构）；
- 臂 B（快 I/O，真实文件读）：WorkspaceTools.read_file 冷/热读，
  微秒级操作下线程开销可能反而让并行变慢——**这不是 bug，是边界**。

口径：每臂同负载、预热 2 轮、实测 7 轮取中位数；报告加速比 = 串行中位数 / 并行中位数。
不做绝对性能承诺，只给相对数字与适用边界。

用法：python scripts/bench_tool_parallel.py
"""
from __future__ import annotations

import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa"))
import parallel_tools as P  # noqa: E402

PY = sys.executable
ROUNDS = 7
WARMUP = 2


def median_run(fn, rounds=ROUNDS, warmup=WARMUP):
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(rounds):
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples), samples


def load_slow():
    """慢 I/O 负载：3 个真实子进程，每个做少量 CPU + 退出。"""
    def exec_one(name, args):
        r = subprocess.run([PY, "-c",
                            "sum(range(%d))" % int(args.get("n", 200000))],
                           capture_output=True, timeout=60)
        return {"ok": r.returncode == 0, "output": str(r.returncode)}
    calls = [(str(i), "read_file", {"n": 200000 + i * 10000}) for i in range(3)]
    return calls, exec_one


def load_fast():
    """快 I/O 负载：真实 read_file（WorkspaceTools）。"""
    from autonomous import WorkspaceTools
    wt = WorkspaceTools(str(ROOT), permission="workspace-read")
    calls = [("r%d" % i, "read_file",
              {"path": p, "max_chars": 6000})
             for i, p in enumerate(("README.md", "CHANGELOG.md", "fast_gate.py"))]
    return calls, lambda n, a: wt.call(n, a)


def bench(name, load_fn):
    calls, exec_one = load_fn()
    par_calls, _ = P.partition_calls(calls)

    def serial_arm():
        return {cid: exec_one(n, a) for cid, n, a in calls}

    def parallel_arm():
        return P.run_parallel(par_calls, exec_one, max_workers=3)

    s_ms, s_samples = median_run(serial_arm)
    p_ms, p_samples = median_run(parallel_arm)
    ratio = s_ms / p_ms if p_ms > 0 else 0.0
    print("\n=== %s ===" % name)
    print("  串行中位数 %.4fs  (样本 %s)" % (
        s_ms, [round(x, 3) for x in s_samples[:3]]))
    print("  并行中位数 %.4fs  (样本 %s)" % (
        p_ms, [round(x, 3) for x in p_samples[:3]]))
    print("  加速比 %.2fx" % ratio)
    return ratio, s_ms, p_ms


def main():
    print("并行工具加速比基准（相对数字；预热 %d 轮 + 实测 %d 轮取中位数）"
          % (WARMUP, ROUNDS))
    sr, ss, sp = bench("臂A 慢I/O：3 个真实子进程", load_slow)
    fr, fs, fp = bench("臂B 快I/O：3 个真实 read_file", load_fast)

    print("\n=== 结论（诚实边界）===")
    if sr > 1.15:
        print("  慢 I/O 有明确加速：%.2fx —— 并发对「等待型」工具（子进程门禁/后端调用）有效" % sr)
    else:
        print("  慢 I/O 未见明显加速：%.2fx —— 3 个子进程的启动开销掩盖了收益" % sr)
    if fr >= 1.0:
        print("  快 I/O 也有加速：%.2fx" % fr)
    else:
        print("  快 I/O 并行更慢：%.2fx（1/%.2f=%.2f 倍开销）—— 微秒级操作下线程开销占主导，"
              % (fr, fr, 1 / fr if fr else 0))
        print("    这是适用边界，不是 bug：只并发等待型工具，不并发纯内存/缓存命中操作。")

    # 判据：至少不让慢 I/O 变慢（否则并行机制本身有问题）
    ok = sr > 0.9
    print("\nBENCH %s | slow=%.2fx fast=%.2fx" % ("PASS" if ok else "FAIL", sr, fr))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
