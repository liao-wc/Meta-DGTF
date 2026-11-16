# App V2.11.263 发布说明

日期：2026-11-16
主题：写路径接 DSH / 远端 API（端到端未验证）

## 改动

- `executor_port` 新增两种写执行器：
  - `DSHExecutor`：把整步 submit 给 DSH，由 DSH 的工具链执行；DSH 自己的权限设置是真正闸门；
  - `RemoteExecutor`：走 OpenAI 兼容远端（`Super_Agent_API_KEY` / `DEEPSEEK_API_KEY`），DeepSeek 支持 function calling。
- 写权限的执行器选择顺序：**DSH → 远端 → 本地**（本地没有工具能力，会失败并留痕）。
- 服务端在启动写任务前调用 `_ensure_dsh_web_base(auto_start=True)` 兜底拉起 DSH；拉不起来就直接拒绝。

## 验证进展

- 单测 17/17 通过（执行器选择顺序已覆盖）；
- DSH 可被 `/api/dsh/restart` 拉起（进程 5 个）；
- **但 App 侧 discovery 仍返回 `base=""`**：DSH 的 HTTP 端口（实测 64470）对未授权请求返回 401，
  仅写 `dgtf_web_url.txt` 不足以建立会话，`/api/dsh/health` 判为 down。
- 因此**写路径端到端仍未打通**，没有覆盖任何既有证据。

## 下一步

1. 修 discovery：DSH 401 说明握手缺 cookie/令牌，需要复用 `_dsh_current_cookie` 的取法并验证；
2. 打通后再跑同一条写探针任务（`tmp/sim_write_probe.txt`）作为验收。

## 备注

本轮同时出现一次**其他会话的提交** `d13e4fd7 chore(release): 2.11.262`（标签错位与盲评废题），
本版在其之上继续，未回滚。
