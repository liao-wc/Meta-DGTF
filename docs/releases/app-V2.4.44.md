# App 2.4.44（2026-11-10，PATCH · ASR 置信度）

## 主题

transcribe_audio 返回 low_confidence 标记。

## 改动

- Agent V0.10.44：confidence < 0.5 → low_confidence=true。
- 仍返回 text / confidence / lang。
- 供 Agent 决定是否提示人工复核。

## 验证

- ASR 低置信度字段单元测试 PASS
- Agent 103 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 low_confidence；缓存串回退 2.4.43。
