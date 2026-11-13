# App V2.11.114 发布说明

日期：2026-11-13
主题：本地任务“误判中断”修复（120s 宽限窗口）

## 改动

- `dgtf_app/server.py` `_agent_local_chat_status`：任务开始 120s 内若任务表里暂时没有该任务（worker 注册/切换竞态），不再立即标记 `interrupted`，而是继续返回 `running`；超过 120s 才认定 worker 丢失。
- 版本 2.11.113 → 2.11.114，缓存串 `2.11.114-a`。

## 验证

- 修复后 App 重启健康（2.11.113→2.11.114），DSH `ok`。
- 通用评测复跑结果见 `docs/super_agent_general_eval_latest.json`（file_tool/planning 已 PASS，math/code 待复跑确认）。
- 历史证据：凭据统一（指纹 `0a2acc1c59`、运行时 7/7）、路由 `workspace_task`/`exec_keyword`→v2。
