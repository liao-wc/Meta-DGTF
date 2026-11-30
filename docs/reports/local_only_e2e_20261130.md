# local_only 端到端验收（2026-11-30）

## 请求
```text
App unified run：
  task=用一句话解释什么是光合作用
  budget_mode=local_only
  dispatch=true
```

## 结果
```text
11.3s
status=done
backend=local_hybrid
attempts 仅 1 条：local_hybrid ok 4339ms cost=1
无云/无 WorkBuddy/无 DSH 尝试
答案正确
```

## 结论
```text
local_only 已从 App 统一入口端到端可用；
仍作为可选模式，生产默认 local_first。
```