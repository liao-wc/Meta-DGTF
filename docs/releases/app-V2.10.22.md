# App 2.10.22

日期：2026-11-11
类型：PATCH

## 主题

自主循环、工具调用解析、队列恢复与本地问答增强。

## 改动

- LLM tool_calls 解析，自主循环可真正调用工具。
- agent_loop 硬超时，超时自动转问答模型。
- 远程 agent_loop 优先；已验证远程多步任务返回。
- 本地问答增加项目文档检索、多采样、噪声过滤。
- 队列 running 超时自动恢复 API/worker/UI。
- DSH 失败自动回落统一内核。
- 工作区答案复核补全。

## 验证

- 单元测试 6/6 PASS
- App 全量检查 PASS
- Super Agent 对话框 E2E PASS
- v2main UI E2E PASS
