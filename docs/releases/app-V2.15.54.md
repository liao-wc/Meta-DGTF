# App V2.15.54（2026-11-20）

## 对话框自然语言源码交付
- 对话框检测「源码交付/交付源码/改源码/修改源码/代码交付/源码修改」。
- 必须显式「确认交付」；仅「确认合并」才合并，默认交付独立 worktree 分支。
- 解析 files JSON 或自然语言「创建源码文件 path，内容为 ...」。
- 前端统一会话显示：源码交付：branch · commit · 已合并/待合并。
- 修复：App 由 pythonw 启动时，pythonw 未在测试命令白名单，导致 source delivery 误判 tests_failed。
- 实机：对话框发送 files JSON + 确认交付 →
  branch=autonomy/20261120-012121-1dc00e，commit=961f67157f9e，主文件未合并（待确认）。

## 验证
- dialog_source_delivery PASS
- source_delivery tests 3 PASS
## 对话框「确认交付 + 确认合并」实机（补充）
- 任务：源码交付 files JSON + 确认交付 + 确认合并。
- 结果：branch=autonomy/20261120-012742-1d486a，commit=9ba48174202d，merge=74b2a952，UI 显示「已合并」。
- 主工作区文件 dgtf_super_agent/src/dialog_merge_smoke.py 存在，内容逐字一致。
- 证据：docs/reports/dialog_source_merge_20261120.json、docs/ui_dialog_source_merge.png

## 自然语言 fenced code block 源码交付（补充）
- 支持「源码交付 <path> + ```代码块 + 确认交付」，无需 JSON。
- 实机对话框：branch=autonomy/20261120-013346-da642a，commit=0cc23e61f960，待合并；主文件不存在。
- 单测：natural_language_fenced_block_delivery PASS。
- 证据：docs/reports/dialog_source_natural_20261120.json、docs/ui_dialog_source_natural.png
