# 本地-only 路由模式（2026-11-30）

## 新增
```text
backend_dispatch 支持 budget_mode=local_only：
  只保留本地后端 actions/planned_actions/engine/mission/local/local_hybrid；
  云端、workbuddy、dsh、deepseek_web 等全部排除；
  工具任务自动排除纯 chat 的 local_hybrid；
  闲聊任务优先 local_hybrid。
```

## 验证
```text
CHAT: local_hybrid → engine → mission
TOOL: engine → mission
```

## 用法
```text
.env：
  DGTF_BUDGET_MODE=local_only
或请求 ctx 传 budget_mode=local_only。
当前生产默认仍为 local_first（保留云端兜底）。
```

## 边界
```text
local_only 下本地不可用即失败，不会静默上云；
普通模式未动。
```