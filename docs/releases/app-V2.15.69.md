# App V2.15.69（2026-11-20）

## 长任务保护：重启前检查
- /api/app/restart 现在检查 long_tasks/progress。
- 有 running 且 updated<180s 的长任务时返回 409 busy / long_tasks。
- 防止版本切换/人工重启在长任务执行中打断任务。
- 实机：慢长任务运行中调用 restart → 409，long_tasks=1，App 未重启。

## 验证
- restart guard PASS