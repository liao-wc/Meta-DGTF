# App 2.4.6（2026-11-10，PATCH · 下载 MIME）

## 主题

下载文件在 changed 列表显示 MIME 类型。

## 改动

- op=download 显示 [mime]。
- 文本/图片/视频预览规则不变。
- 与 Agent V0.10.29 的 changed.mime 对齐。

## 验证

- App 版本一致性 PASS
- App 全量检查 PASS
- App Agent 9 PASS
- Super Agent E2E 8/8 PASS
- Agent 93 PASS

## 回滚

- 移除 mime 显示；缓存串回退 2.4.5。
