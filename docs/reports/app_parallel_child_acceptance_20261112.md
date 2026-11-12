# 子会话并行调度与统一输出验收

时间：2026-11-12 17:38 CST
版本：2.11.30

## 问题

原调度是串行：切到子1等完成，再切子2、子3。

## 修复

改为服务状态机驱动的并行提示与并行轮询：

1. 依次把任务登记到子1/子2/子3（每次只切换会话视图）；
2. 三个子会话同时执行；
3. 统一轮询所有子会话结果；
4. 恢复主会话；
5. 由本地 Super Agent 统一输出。

## 实机结果

    queue_id: dshq-e685c233f573
    task: 请执行只读检查并只回复：并行完成。
    wall: 16.5s
    sources: 子2 / 子1 / 子3

统一输出：

    Super Agent 统一输出：
    并行完成。

    （汇总来源：子2 / 子1 / 子3）

App 实时面板：

    queue=dshq-e685c233f573
    来源：子2 / 子1 / 子3
    multi-child-session

主会话已恢复：

    session-e1e0aa52-f10b-4dbf-b12a-67c1ae9f4925

## 验收

    four_party: true
    engine: true
    app_evidence: true
    super_agent_learning: true
    dsh_executed: true
    dsh_mode: multi-child-session
    parallel: true

## 说明

子会话仍共享同一个 DSH 桌面宿主，但提示与轮询已并行，不再串行等待。