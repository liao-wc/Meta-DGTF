# App V2.10.97（2026-11-11，PATCH · 侧边栏头尾与 worker 单实例）

## 改动

- 侧边栏头部/底部栏同高 48px，白底。
- 个人工作台字体黑色。
- mission worker 按 slot 单实例锁，修复双 worker 并发导致任务误失败。
- 自改进建议写入 dgtf_memory/self_improve_advisories.jsonl。

## 验证

- 头部/底部 48px 白底：PASS
- 个人工作台黑字：PASS
- 同 slot 双启动仅 1 个 worker：PASS
- 自改进任务 done：PASS
- 建议记忆持久化：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
