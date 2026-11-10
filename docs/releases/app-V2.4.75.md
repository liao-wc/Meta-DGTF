# App 2.4.75（2026-11-10，PATCH · 统一状态落盘）

## 主题

统一状态机快照落盘 sessions/<sid>.unified.json，会话删除同步清理。

## 改动

- /api/agent/fullchain/unified 返回 stored，并写 unified.json。
- delete_session 增加 unified.json 清理。
- App「统一状态」显示落盘文件。

## 验证

- unified API PASS
- unified.json 存在 PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 停止落盘/清理；缓存串回退 2.4.74。
