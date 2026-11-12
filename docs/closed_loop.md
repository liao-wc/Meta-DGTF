# 四者闭环

目标结构：

    引擎：负责可审计的生成
    App：负责操作和证据展示
    Super Agent：负责治理与自学习
    DSH：负责执行

## 当前实现

- `dgtf_super_agent/src/closed_loop.py`：四阶段编排与证据落盘
- `GET  /api/agent/closed_loop/latest`
- `POST /api/agent/closed_loop/run`
- 证据：`dgtf_memory/closed_loop/latest.json` + `runs/v2main/closed_loop/<run_id>/closed_loop.json`
- 自学习：写入 `self_learning` 统计

## 治理策略

- 引擎本地优先；
- 需要执行且 DSH 可用时选择 DSH；
- 远端 API 默认关闭；
- 所有结果保留治理、引擎、App、DSH、学习五个证据面。

## 验收

    python scripts/closed_loop_check.py

当前状态：本地生成、证据落盘、学习记录、DSH 可用性检查均通过；
DSH 实际委派执行仍待下一轮接入。