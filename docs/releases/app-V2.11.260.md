# App V2.11.260 发布说明

日期：2026-11-16
主题：执行器端口（只读 → 读写的能力边界打通）

## 之前

自主循环只会投"只读 mission"。想让它改文件、跑命令，没有任何入口；执行方式硬编码在驱动里。

## 现在

`dgtf_super_agent/src/executor_port.py` 定义三种实现，按任务属性选择：

| 执行器 | 触发条件 | 成本 | 能力 |
|---|---|---|---|
| `DryRunExecutor` | `dry_run=true` | 0 | 只验链路 |
| `MissionExecutor` | 权限 = read-only（缺省） | 0（本地 GPU） | 只读检查/总结 |
| `AutonomousExecutor` | 权限 = workspace-write | 本地模型 | 工具层 + 写工作区 |

规则：
- **写权限必须显式确认**：`allow_write=true`，否则 `start` 直接拒绝（保护"顺手点一下"）；
- 模型不可用时，写任务**退回只读并留痕**（`退回只读` 写进 note），不静默降级；
- 驱动只认 `StepResult{ok, progress, note}`，不关心是谁在干活 —— 加执行方式 = 加一个实现。

## 接口

`POST /api/agent/mission` 新增 `permission`（read-only / workspace-write）与 `allow_write`。
UI 卡片加了「权限 / 确认写」两个控件，选择读写但未勾选确认时，前端先拦一次。

## 验证

- 仿真台 17/17：按权限选执行器、写权限被拒、降级留痕、dry-run 步、多任务隔离、长期重新武装、日上限；
- `py_compile` / `node --check` 通过；`fast_gate` 32/0。

## 边界

`AutonomousExecutor` 走的是本地模型（8773），能力取决于本地模型质量；远程模型暂未接入该路径。
