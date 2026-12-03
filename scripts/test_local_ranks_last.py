# -*- coding: utf-8 -*-
"""判据：本地后端（mission / local）在任何预算模式下都不得排在链首。

为什么需要这条判据
------------------
本机只有 Qwen2.5-0.5B（5 亿参数），它只能做自检 / 路由这类判断，
拿去做真实任务会产出「看起来完成了、其实是垃圾」的答案 —— 比不答更糟。

2026-11-17 用户明确要求「把本地模型降为兜底」。当时 `frugal`（省钱）模式
只看成本，会把免费的本地路径顶到链首；`balanced` 下 `mission` 也能靠
quality=2 与 dsh 同级、再凭成本优势排到前面。

这条判据盯的就是**排序结果本身**，不是实现方式 ——
以后有人重写 `_order()`，只要链首是本地就会红。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa import backend_dispatch as bd          # noqa: E402
from dgtf_engine.sa.backend_impls import build_registry    # noqa: E402

LOCAL_NAMES = ("mission", "local")
MODES = ("frugal", "balanced", "premium")
TASKS = (
    "读取文件并总结",
    "帮我重构这个模块并跑测试",
    "你好",
)


def main() -> int:
    fails = []
    for task in TASKS:
        for mode in MODES:
            ctx = {"root": str(ROOT), "budget_mode": mode}
            try:
                p = bd.plan(task, ctx, build_registry(ctx))
            except Exception as exc:  # noqa: BLE001
                fails.append("%s / %s → plan 抛异常 %s" % (mode, task[:8], exc))
                continue
            chain = p.get("chain") or []
            if not chain:
                continue          # 全不可用是另一种情况，不归本条判据管
            if chain[0] in LOCAL_NAMES:
                fails.append("%s / %s → 链首是本地：%s"
                             % (mode, task[:8], " → ".join(chain[:3])))

    if fails:
        print("FAIL local_must_rank_last")
        for f in fails:
            print("  " + f)
        return 1
    print("PASS local_must_rank_last（%d 任务 × %d 模式）" % (len(TASKS), len(MODES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
