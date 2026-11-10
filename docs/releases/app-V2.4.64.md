# App 2.4.64（2026-11-10，PATCH · 修复前后字数）

## 主题

自动修复事件记录修复前后字数与增量。

## 改动

- repair：before_chars / chars / delta。
- App 显示「第N次 · M字 (+/-D)」。
- 复核记录 API 返回 before_chars/delta。

## 验证

- Agent 104 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除字段；缓存串回退 2.4.63。
