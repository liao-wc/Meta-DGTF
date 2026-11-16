# -*- coding: utf-8 -*-
"""追加第二十一批工作记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第二十一批：执行入口统一调度层 + 会话视图时间线（App 2.11.277）

- `executor_port.run_step()` 改为纯适配层：state → ctx → `backend_dispatch.dispatch` → StepResult。旧 `pick()` + 六种 ExecutorPort 保留给外部调用/判据；补 `MissionBackend` 对齐旧只读路径。至此三处决策（choose_executor / pick / plan）收敛为一处。
- ★ 当场踩到两个语义坑：① driver 每步一条动作，`ActionsBackend` 不支持 `ctx.step` 时第一步就跑完全部、后续重复 → 加 step 分片；② state 带 actions 但 goal 为空时，调度层当对话任务送网页版再降级，一次白等 8.2s 且动作没执行 → 显式 `backend=actions` 照单执行，修后 0.2s。另修 `StepResult.output` 取错字段（真输出在 `dispatch.output`，非 `answer`）。
- 输出层：`backend_dispatch.timeline(events)` 纯函数把 emit 规范化为 `{type,text,ok}`；run 带 `timeline`；前端 `_render` 优先渲染时间线，旧 `steps` 兼容。实测时间线：`dispatch_plan → action×2 → dispatch_attempt`，可读且任务真完成。
- ★ 判据随实现更新：新增 `mission` 后端让两条集合断言过时；其 cost 设 FREE 时会按名字排序抢在 planned_actions 前 → 改 COST_LOCAL 并说明原因（只读本地任务不该当工具首选）。
- 判据：SA **207/207**、sim 42/42、时间线端到端 8/8、`fast_gate` 32/0、版本账/README 数字全绿。App 重启至 2.11.277（pid 2104）。
"""


def main() -> int:
    before = P.read_bytes()
    with P.open("a", encoding="utf-8", newline="") as f:
        f.write(NOTE)
    after = P.read_bytes()
    assert len(after) > len(before) and after.startswith(before), "必须是 append-only"
    print("[ok] 追加 %d 字节" % (len(after) - len(before)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
