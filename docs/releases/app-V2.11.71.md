# App V2.11.71 发布说明

日期：2026-11-13
主题：空闲切换同时识别运行中的 Super Agent 对话

## 改动

- 首屏空闲时先检查统一 Super Agent 最新运行状态；
- 若最新统一任务处于 running/queued：
  - 直接进入统一 Super Agent 对话视图；
  - 显示该运行任务的用户消息、过程分组和结果；
  - 轮询 live 时间线与状态，完成后更新 badge；
- 若没有运行中的 Super Agent 任务，再检查运行中的 DSH 对话；
- 仍然不会切换到空闲会话；
- 版本号 2.11.70 → 2.11.71，缓存标记 `2.11.71-sa-running`。

## 验证

- `node --check app.js` PASS。
