# App 2.5.0（2026-11-10，MINOR · v2main 唯一生产后端）

## 主题

Super-Agent 接入 App 的全部配置强制迁移为 v2main；历史旧 v2 资料归档。

## 改动

- App 配置一次性迁移：backend -> v2main，写 v2main_migrated
- 默认后端 v2main；dry 保留为开发模式（两者并存）
- v2main 对话框 UI E2E PASS
- 归档旧 v2 文档/脚本到 archive/legacy_v2

## 验证

- App Agent 测试 9 PASS
- App 全量检查 PASS
- v2main 对话框 UI E2E PASS
- App 版本一致性 PASS
