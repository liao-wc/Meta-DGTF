# App V2.11.277 发布说明

日期：2026-11-16
主题：执行入口统一调度层 + 会话视图时间线输出层

## 最后一套重复决策已合并

`autonomy_driver.start()` 的 `step_fn` 此前调 `executor_port.run_step()`，
后者内部又有一套 `pick()` if/else——与 `autonomy.choose_executor()`、
`backend_dispatch.plan()` 形成三处决策。现在 `run_step()` 变成纯适配层：

```
state → ctx → backend_dispatch.dispatch() → StepResult
```

旧的 `pick()` 与六个 ExecutorPort 类**保留**（外部调用和判据还在用），
但驱动不再维护第二套决策；新增后端只需在 `backend_impls` 注册一次。
另补 `MissionBackend` 对齐旧 MissionExecutor，避免统一后丢失只读本地路径。

## 两个必须守住的语义

**分步**：driver 每步只跑一条动作。给 `ActionsBackend` 传 `ctx.step`，
只执行 `acts[step]`；不传 step（API/模板直达）才跑整份清单。
否则第一步就把所有动作跑完，后面几步重复做。

**显式动作不降级**：state 带 `actions` 时强制 `backend=actions`。
否则空 goal 会被调度层当对话任务送去网页版，失败再降级——
实测一次白等 8.2s 且动作根本没执行；修后 0.2s 照单完成。

顺带修了 `StepResult.output` 取错字段：命令类动作的真输出在
`dispatch.output`，`answer` 只是执行摘要。

## 输出层

`backend_dispatch.timeline(events)` 是纯函数，把内部 emit 事件规范化成
稳定的 `{type, text, ok}` 结构；run 携带 `timeline`，前端 `_render` 优先渲染它，
旧 `steps` 仍兼容。实际效果：

```
dispatch_plan ✓ · 调度链：actions（显式指定：actions）
action ✓ · 动作 mkdir ✓：mkdir tmp/timeline_check
action ✓ · 动作 write_file ✓：write tmp/timeline_check/a.txt (11 B)
dispatch_attempt ✓ · 尝试 actions ✓：2 条动作全部完成
```

后端内部事件名可以变，前端只认这层稳定结构——避免展示层跟着实现漂移。

## 判据

- SA 套件 207/207、sim 42/42；
- 时间线端到端 8/8（含"任务真的完成"）；
- `fast_gate` 32/0。
