# App V2.11.150 发布说明

日期：2026-11-14
主题：对话发送 attempt_id 幂等

## 问题

主会话发送在网络重试/双击/超时重发时，可能把同一条消息重复交给 DSH。

## 修复

/api/dsh/governed 增加 attempt_id 幂等缓存：

- key = attempt_id + task hash；
- 仅缓存成功响应；
- TTL 120s；
- 重复请求直接返回 cached 响应；
- 不同 task 同 attempt_id 不命中。

## 验证

send_idempotency：

send_idem.first = PASS
send_idem.second_cached = PASS
send_idem.same_session = PASS
send_idem.different_task_not_cached = PASS

第二次相同请求返回：

cached = true
session_id 与第一次一致

版本号 2.11.149 → 2.11.150，缓存标记 2.11.150-send-idem。
