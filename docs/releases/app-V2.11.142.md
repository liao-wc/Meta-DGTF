# App V2.11.142 发布说明

日期：2026-11-14
主题：团队子会话本地 DSH RPC，真实子结果恢复

## 根因

团队派发仍通过 App 的 HTTP 接口：

- /api/dsh/direct 实际发送到“当前主会话”，不是指定子会话；
- /api/dsh/sessions/{sid}/messages 自调用；
- /api/dsh/sessions/{sid}/cancel 自调用。

结果子会话收不到任务，全部超时。

## 修复

- 子会话任务直接：
  _dsh_current_rpc("session/prompt", sessionId=child)
- 轮询直接：
  _dsh_session_messages(child)
- 取消直接：
  session/cancel
- 预检/主视图切换已在 2.11.141 改为进程内。

## 验证

团队真实任务：

children_done = 3
fallback = null
elapsed_s = 50.9
answer = Super Agent 统一输出：团队生产验收通过
汇总来源 = 子1 / 子2 / 子3
probe = team_probe_1794586860.txt
probe 内容 = team-full-access-ok

## 意义

团队不再是 team_local 降级，子会话真实执行、真实写入并汇总。

版本号 2.11.141 → 2.11.142，缓存标记 2.11.142-team-local-rpc。
