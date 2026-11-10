# App 2.4.59（2026-11-10，PATCH · 预算阻断复核）

## 主题

token 预算导致 blocked 但有答案时也进入自动复核/修复。

## 改动

- review 条件：status in (done, blocked) 且 answer 非空。
- 负向仍自动修复+复审，最多 2 次。
- 修复后仍 token_budget 时按原规则转为 done + warning。

## 验证

- Agent 104 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 恢复仅 done 复核；缓存串回退 2.4.58。
