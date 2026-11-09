# App 2.4.37（2026-11-10，PATCH · 定时写审批）

## 主题

App 定时任务增加「定时写」显式勾选与二次确认，才允许 v2/workspace-write。

## 改动

- 配置区新增「定时写」checkbox。
- 勾选后 window.confirm 二次确认。
- 创建时传 backend=v2 / permission=workspace-write / allow_unsafe=true。
- 不勾选仍为 dry/read-only。

## 验证

- allow_unsafe API 创建 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 checkbox 与 unsafe 分支；缓存串回退 2.4.36。
