# 本地 Super Agent 统一输出与重试

时间：2026-11-12 17:17 CST

## 本轮结果

    queue_id: dshq-a966fcee38d3
    task: 请执行只读检查并只回复：重试完成。
    子1: 重试完成
    子2: 重试完成
    子3: 重试完成。

统一输出：

    Super Agent 统一输出：
    重试完成。

    （汇总来源：子1 / 子2 / 子3）

## 关键实现

- 子会话执行后固定恢复主会话 `main_session_id`；
- 子会话超时自动取消并简化重试一次；
- DSH 回合错误写入 `dgtf_memory/closed_loop/turn_errors.jsonl`；
- 统一输出优先由本地 Super Agent 生成，非法/低质 LLM 输出自动回退；
- App 面板每 1.5 秒刷新统一输出。

## 验收

    four_party: true
    engine: true
    app_evidence: true
    super_agent_learning: true
    dsh_executed: true
    dsh_mode: multi-child-session

## 限制

本轮未复现 invalid JSON 回合错误；重试路径已实现但需后续异常轮次验证。
子会话仍顺序执行。
未 push。