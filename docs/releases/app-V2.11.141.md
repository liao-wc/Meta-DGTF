# App V2.11.141 发布说明

日期：2026-11-14
主题：团队派发去自调用与心跳覆盖

## 改动

- 团队派发不再通过 HTTP 自调用 App：
  - 移除 /api/dsh/current/status（10s 超时）；
  - 移除 /api/dsh/app_state（15s 超时）；
  - 改为进程内：
    _dsh_current_session_id()
    _app_state_ensure()
    _dsh_running_ids()
- 主视图切换改为 _dsh_pin_set，不再 POST /api/dsh/app_state/action；
- 取消旧子会话、补建子会话、逐子提交阶段补心跳。

## 效果

- 团队任务不再 35s 内因自调用超时直接降级；
- 实测进入真实子会话派发阶段，任务运行到约 195s；
- heartbeat_at 持续刷新，派发活性可观测。

## 仍未解决

DSH 子会话本轮仍返回：

all_child_sessions_timeout

因此最终仍走 team_local 降级，探针未写入。该问题属于 DSH 子会话执行环境，不是 App 侧自调用。

版本号 2.11.140 → 2.11.141，缓存标记 2.11.141-team-no-selfcall。
