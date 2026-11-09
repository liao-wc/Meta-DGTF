# App 2.4.4（2026-11-10，PATCH · 下载内容预览）

## 主题

浏览器下载产物在 App 中可直接查看文本内容。

## 改动

- changed 中 op=download 的文本文件显示「查看内容」。
- 支持 txt/md/json/csv/log/yaml。
- 内容最多 4000 字符，可展开/收起。
- 保留文件原始链接。

## 验证

- App 版本一致性 PASS
- App 全量检查 PASS
- App Agent 9 PASS
- Super Agent E2E 8/8 PASS
- Agent 93 PASS

## 回滚

- 移除查看内容按钮；缓存串回退 2.4.3。
