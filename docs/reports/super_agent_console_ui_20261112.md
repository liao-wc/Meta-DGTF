# Super Agent 调度台 UI（App 2.11.31）

时间：2026-11-12 17:55–17:59 CST

## 设计目标

把 Super Agent 的执行状态机可视化，不再只显示一段统一输出文本。

## UI 结构

1. 标题：Super Agent 调度台；
2. 状态芯片：空闲 / 运行中 / 已完成；
3. 子会话网格：子1/子2/子3 空闲/执行中/完成；
4. 统一输出：左对齐、突出显示；
5. 元信息：DSH 地址、队列数、run_id、来源、执行模式；
6. 每 1.5 秒刷新。

## 新增接口

    GET /api/agent/closed_loop/state

返回：状态、pending 队列、latest 证据、子会话登记、当前/主会话、DSH 健康。

## 实机验证

运行中：

    chip = 运行中
    子1 · 执行中
    子2 · 执行中
    子3 · 执行中

完成后：

    chip = 已完成
    子1 · 完成
    子2 · 完成
    子3 · 完成

统一输出示例：

    App 正常：HTTPS 8765 端口正常监听，引擎 V2.4.1，
    本地推理 8772/8773 健康，DSH GUI 50616 在线。

## 证据

- docs/ui_agent_baseline_20261112.png（改前）
- docs/ui_super_agent_console_20261112.png（改后）
- docs/ui_super_agent_running_20261112.png（运行态）
- docs/app_audit_latest.json

## 版本

    App 2.11.30 → 2.11.31
    cache: 2.11.31-ui-console1（当前页面使用 ui-console2 缓存修正）