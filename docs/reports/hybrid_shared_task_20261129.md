# 混合系统共享任务与互相监督（Round 84，2026-11-29）

## 分工
```text
local 臂    执行者：desktop_context（原生 UIA/psutil）
MCP 臂      执行者：desktop_windows（外部 MCP）
deterministic 臂 复核：前台标题是否在窗口列表
cloud 臂    复核：deepseek-chat 独立判断两臂一致
```

## 共享任务板
```text
dgtf_memory/hybrid_board.json：
  task：目标、状态、subtasks
  subtask：arm / role(executor|reviewer) / status / evidence / result
  原子写入，最多保留 50 个任务
```

## 执行
```text
local 与 MCP 两个执行臂并行（ThreadPoolExecutor）；
deterministic 复核；
cloud 复核；
两个 reviewer 都 match 才判 done。
```

## 实测
```text
task_id：hb-5b3b33e6f3
deterministic：match
cloud：match
cloud model：deepseek-chat
cloud tokens：744
ok=true
```

## 意义
```text
同一事实由不同臂独立产出，再由不同臂复核；
结果写回共享任务板，谁执行、谁复核、证据是什么都可追溯。
```