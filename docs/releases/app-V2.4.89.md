# App 2.4.89（2026-11-10，PATCH · V2主链LLM诊断）

## 主题

明确报告 V2 主链 LLM 模式不可用原因。

## 改动

- GET /api/agent/v2main/llm_status
- v2main_run 返回 errors/error
- App LLM 模式失败显示具体原因
- 不暴露 API Key

## 验证

- llm_status configured=false PASS
- LLM 模式 error 含 missing key
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除诊断；缓存串回退 2.4.88。
