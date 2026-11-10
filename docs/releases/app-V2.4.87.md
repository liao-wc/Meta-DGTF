# App 2.4.87（2026-11-10，PATCH · V2主链错误传播）

## 主题

独立 V2 主链阶段失败时返回 error，而不是空答案假 done。

## 改动

- v2_chain_tools 阶段失败/空输出 → status=error + error
- v2_mainchain 任一 lane 失败 → status=error
- App「V2主链LLM」无可用模型时明确失败

## 验证

- workspace 模式：done / 3305 字
- LLM 模式：error（当前环境未成功完成）
- Agent 114 PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 回退 Agent V0.10.54；缓存串回退 2.4.86。
