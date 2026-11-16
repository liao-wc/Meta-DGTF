# App V2.11.261 发布说明

日期：2026-11-16
主题：写路径实证失败，系统改为诚实报错

## 实证结果

用自主循环跑一条真写任务（`permission=workspace-write`、`allow_write=true`）：

```
在 tmp/ 下创建 sim_write_probe.txt 写 SIM_WRITE_OK
```

结果：**没有创建任何文件**。原实现却显示 `done`（因为步数预算用完了），note 是 `autonomous ?`
（因为 `run_autonomous` 的顶层没有 `status` 字段，状态在 `out["total"]` 里）。

## 两处"假装成功"已修

1. `AutonomousExecutor` 从 `out.total` 读 `status` / `answer`；
   识别「模型把内部 JSON 当答案吐回来、没走工具」→ 判失败并写明原因；
2. 状态机：**预算耗尽但存在失败步** → `blocked / budget_steps_failed`，不再标 `done`。

修复后同一条任务：

```
status=blocked  reason=budget_steps_failed  step=1
note=模型只回了 JSON，未产生工具动作
```

## 结论（边界写清楚）

本地 8773 的模型**不支持工具调用**，所以 `workspace-write` 这条路径在当前配置下走不通。
要真写成功，只有两条路：

- 接**远程模型**（DeepSeek 支持 function calling，要花钱）；
- 接 **DSH 工具链**（DSH 有工具，但它的权限模型独立于本系统的 `permission`，需要在 DSH 侧约束）。

## 判据

- 仿真矩阵 12 条（新增「预算耗尽但步失败 → blocked」）；
- 单测 17 条；
- `fast_gate` 32/0。
