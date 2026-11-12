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

当前状态：本地生成、证据落盘、学习记录、DSH 可用性检查均通过。

DSH 实际执行尝试记录：

- 已创建独立 DSH 子会话并提交执行任务；
- 180 秒内未收到 assistant 回复，已自动取消子会话；
- 证据：`runs/v2main/closed_loop/<run_id>/closed_loop.json`；
- 原因待查：可能因当前 DSH 主回合占用执行槽位；
- 下一轮改为回合外后台执行并补充权限/会话诊断。

DSH 执行会话策略：

- 优先复用 App 已登记的空闲子会话（子1/子2/子3）；
- 全部子会话忙时才新建；
- 临时把当前 DSH 会话切到该子会话；
- 执行后恢复原会话。

DSH 执行切换策略：

- 保存当前 DSH 会话；
- 创建隔离子会话；
- 临时把当前会话切到子会话；
- 执行并轮询；
- 无论成功失败恢复原会话；
- 若当前 DSH 正在运行，则立即 deferred，不切会话。

DSH 执行队列（当前最可行路径）：

    scripts/closed_loop_dsh_queue_worker.py

- 任务写入 dgtf_memory/closed_loop/dsh_queue.json；
- App 无头队列优先选择空闲子会话（子1/子2/子3）；
- 会话视图实时切到该子会话；
- 通过 /api/dsh/direct 提交并捕获子会话回复；
- 执行完恢复原主会话；
- 结果写回四者闭环证据和 docs/closed_loop_dsh_queue_result.json。

回合外验收：

    scripts/closed_loop_dsh_async.py

它会等待 DSH 当前回合结束（running=false），再发起一次 DSH 执行闭环，
结果写入 docs/closed_loop_dsh_acceptance.json。