# App 链路实机体验与快答优化（Round 97，2026-11-30）

## 体验路径
```text
App 用户入口：POST /api/tasks
问题：请用一句话说明当前本机SA在线状态，并给出一个可执行的检查建议

结果：5 分钟仍在 running；
日志显示 auto → daosheng 质量链，4 层串行 + forge CPU 多轮 JSON 修复。
```

## 发现
```text
简单状态问题被 auto 解析为高质量 daosheng，
不再适合快速交互；且本地 forge 4B 单次调用约 30–45s。
```

## 已优化
```text
1. App 2.16.163：
   auto 对问候/致谢/在线状态短问题 → daosheng_fast；
   显式 daosheng 仍走质量档。

2. App 2.16.164：
   /api/quick/answer 云臂优先（deepseek-chat，12s 超时，失败回本地）；
   实测：
     你好：825ms（云），原本地 38s；
     在线状态问题：793ms（云），原 45s 超时。
```

## 教训
```text
快答与深度任务必须是两条链路；
深度 DGTF 链不应承接“你好/状态”这类交互问题；
本地 CPU 4B 只适合兜底，快答优先云臂。
```

## 待办
```text
1. 把快答接到 App 输入框（简单问题直接展示答案，不建 DGTF 任务）；
2. 给 /api/tasks 增加简单问题短路，返回轻量已完成任务；
3. 完整验收重跑（当前被 FastGate 长跑/App 自检链路拖慢）。
```