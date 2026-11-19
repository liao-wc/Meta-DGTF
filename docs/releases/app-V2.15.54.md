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