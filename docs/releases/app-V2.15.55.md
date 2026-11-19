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
## 多文件对话框确认合并实机（补充）
- 对话框发送两个路径 + 两个 fenced 代码块 + 确认交付 + 确认合并。
- branch=autonomy/20261120-014306-b5c2d9，commit=8b247b9fc0c3，UI 显示已合并。
- 主工作区同时存在 multi_dialog_a.py（A = 1）和 multi_dialog_b.py（B = 2）。
- 证据：docs/reports/dialog_source_multi_merge_20261120.json、docs/ui_dialog_source_multi_merge.png
