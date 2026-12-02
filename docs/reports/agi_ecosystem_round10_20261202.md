# AGI 生态闭环 · 第 10 轮：热加载降低重启抖动

## 新增

- App 新增 `GET /api/app/hot_reload`（需 token）；
- `importlib.reload`：
  - dgtf_super_agent.src.chat_orchestrator；
  - dgtf_super_agent.src.ecosystem；
- 返回 reloaded 列表；失败返回错误；
- 后续代码更新可热加载，不再每次重启 PID。

## 实机验证

```text
RELOAD {"ok": true,
  "reloaded": ["...chat_orchestrator", "...ecosystem"]}
HEALTH warnings=[]
```

## 意义

- 降低 app_restart_hot；
- 保留 guard 冷却窗口；
- 发布/重启仍用于 server.py 自身变更。

## 说明

本轮为安装端点重启一次；之后 SA 模块更新走热加载。