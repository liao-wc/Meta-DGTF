# 目标第2轮：DSH 用户对话链路修复

## 修复

- DSH 陈旧 pin e1e0 -> 当前 d339 自动纠正。
- /api/dsh/current/messages RPC busy 时返回当前 d339 归档消息，不再空白。
- 用户消息读路径优先 RPC 锁，后台任务快速失败让路。
- 热门话题失败重试风暴：文件新鲜直接认账；失败 10 分钟退避；反馈 30 分钟一条。

## 实测

- App 2.16.212，warnings=[]
- PIN=session-d339（当前会话）
- DSH RPC busy 时消息接口返回 session-d339 当前历史
- AUTO last_hot 从 hot_topics.json mtime 认账，无失败风暴

## 剩余

- DSH 实时 RPC 仍会被当前 Harness 回合占用；下一轮继续优化实时读取与守护/热话题并发。
