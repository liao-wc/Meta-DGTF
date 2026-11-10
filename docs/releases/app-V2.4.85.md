# App 2.4.85（2026-11-10，PATCH · V2主链LLM模式）

## 主题

App 独立 V2 主链支持 workspace / llm 两种执行模式。

## 改动

- POST /api/agent/v2main/run 支持 mode
- App「V2主链」workspace；「V2主链LLM」llm
- 仍不依赖 DGTF 生产引擎
- LLM 模式需要可用的模型 API Key

## 验证

- Agent 113 PASS
- workspace 模式 PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 回退 Agent V0.10.53；缓存串回退 2.4.84。
