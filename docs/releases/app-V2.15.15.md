# App V2.15.15（2026-11-19）

## P0/P1/P2 批次落地
- SA 反馈库：完整 run.json 历史、分类结构化（category 字段）、只看已签署、含合成 run 开关、搜索/分页/去重、历史 run 补建反馈。
- RL：UCB 探索配置开关；backend Q + 后端经验排序；成本/延迟进入奖励；探索决策写审计。
- 记忆：EML 归档/GC + 写锁 + 原子替换；哈希向量混合召回；记忆注入清洗；记忆预算。
- 外部通道：email/webhook/ci 配置框架，默认 dry-run。
- 无头：机器级安装器（需管理员）。
- 复杂任务：complex_live 任务从 3 扩到 6。
- 浏览器 E2E：新增 SA 反馈列表/分类/选择/填写/提交步骤。

## 验证
- SA 全量 373/373 PASS（skipped=1）
- App 自测：见本轮
- fast_gate：见本轮
- 浏览器 E2E：PASS（10 步）
- fast_gate：37/0
- 全量 acceptance：见 docs/acceptance_latest.json
