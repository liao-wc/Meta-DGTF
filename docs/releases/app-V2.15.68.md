# App V2.15.68（2026-11-20）

## 长任务 App 重启自动恢复
- App 启动后 5s 扫描 long_tasks/progress。
- 仅处理：status=running、updated 3–900s、state.next < total。
- 自动调用「长任务续跑 <id> 确认执行」，无需人工。
- 恢复日志：dgtf_memory/long_tasks/recovery.log。
- 实机：10 步任务 step 2 时杀 App → supervisor 拉起 → auto-resume → 10/10 done。

## 验证
- auto recovery PASS