# App 2.4.38（2026-11-10，PATCH · 定时任务预算）

## 主题

提高定时任务子进程预算，避免真实 v2 写任务因 token 不足被 blocked。

## 改动

- max_steps 6 → 8
- max_tool_steps 2 → 4
- max_tokens 20000 → 60000
- max_wall 120 → 180

## 验证

- 定时写真实执行：文件写入 PASS
- 预算提升后 last_status 复测
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 恢复原预算；缓存串回退 2.4.37。
