# SA 前沿路线图（不限轮次）

## 当前能力

```text
工具 29：含 read_function / move_function / replace_in_file
结构化跨文件重构：truncate utils→compat，目标测试 2 passed
真实仓库多文件 feature：8 步 2 passed
真实发布→回滚→再发布：通过
失败自动回滚：已验证
内部 54 任务：98.1%
官方口径 n=370：49.5%（CI 44.4–54.5）
App 2.16.450，health=[]，pending=0，余额 ¥8.68
```

## 下一步

- P2：带目标测试文件的重构任务批量评测；
- P1：官方 benchmark 全量预算方案；
- P3：浏览器多步任务；
- P4/P5：多模态/多智能体选型。