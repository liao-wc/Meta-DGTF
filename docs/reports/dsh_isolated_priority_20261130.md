# DSH 隔离会话 + 动手任务优先（2026-11-30）

## 策略

- 所有需要动手的任务（needs_tools 或 write_intent）在候选链中优先 DSH。
- DSH 后端改用隔离会话：submit_isolated(backend="dsh")，不碰当前 DSH GUI 对话。
- 隔离会话创建后自动登记入 SA 外部会话注册表（source=dsh-isolated）。
- local_only 是显式“仅本地”硬约束，保持不插入 DSH。

## 实测候选链

- local_first + 工具任务：dsh → engine → mission → remote → ...
- balanced + 工具任务：dsh → remote → workbuddy_tools → ...
- frugal + 工具任务：dsh → deepseek_web → ...
- premium + 工具任务：dsh → remote → ...
- 纯对话任务不会被强制 DSH。

## DSH 执行

DSHBackend.run 调 dsh_client.submit_isolated：
- backend=dsh
- permission 从 SA 上下文下传（缺省 read-only）
- 单次 timeout=180s，隔离会话事件留 trace

## 测试

- test_dsh_isolated_priority.py：3 passed
- 覆盖 DSH 优先、纯对话不强推、隔离调用参数。
