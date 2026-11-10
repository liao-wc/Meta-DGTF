# App 2.4.84（2026-11-10，PATCH · V2主链 LLM 适配）

## 主题

独立 Super-Agent V2 主链新增真实 LLM/阶段工具适配。

## 改动

- v2_chain_tools：make_phase_executor / make_llm_review / make_llm_repair
- llm.py：OpenAICompatibleClient.chat
- App 能力新增 v2main_llm
- 仍不导入 DGTF 生产引擎

## 验证

- Agent 112 PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 回退 Agent V0.10.52；缓存串回退 2.4.83。
