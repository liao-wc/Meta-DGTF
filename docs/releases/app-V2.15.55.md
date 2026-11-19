# App V2.15.55（2026-11-20）

## 多文件源码交付 + 失败自动回滚
- 自然语言 fenced code block 支持多个路径 + 多个代码块：
  `源码交付` + `path` + ```块``` + `path` + ```块``` + `确认交付`。
- 测试/编译失败自动 discard worktree + 分支，避免残留半成品源码树。
- API 增加 cleanup_on_failure（默认 true）；对话框交付固定启用。
- source_delivery tests：6 PASS（多文件、失败回滚、穿越/确认等）。

## 验证
- 多文件解析/交付单测 PASS
- 失败自动回滚单测 PASS