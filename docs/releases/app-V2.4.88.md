# App 2.4.88（2026-11-10，PATCH · V2主链 auto）

## 主题

独立 V2 主链默认 auto：优先 LLM，失败回退 workspace。

## 改动

- run_auto_chain
- App「V2主链」mode=auto
- 历史显示 mode/fallback
- Agent 115 PASS

## 验证

- auto fallback PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 回退 V0.10.55；缓存串回退 2.4.87。
