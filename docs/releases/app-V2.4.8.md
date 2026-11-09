# App 2.4.8（2026-11-10，PATCH · 复制变更路径）

## 主题

changed 列表支持一键复制文件路径。

## 改动

- 每个变更文件增加「复制路径」按钮。
- navigator.clipboard 优先，失败提示。
- 与下载预览/大小/MIME 图标并存。

## 验证

- App 版本一致性 PASS
- App 全量检查 PASS
- App Agent 9 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除复制路径按钮；缓存串回退 2.4.7。
