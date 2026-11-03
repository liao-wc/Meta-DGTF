# App V2.1.26 发布说明

发布日期：2026-11-03

上一版：App 2.1.25

## 主题

agent_daemon 常驻 + 技术知识库持续追踪提案。

## 改动

- agent_daemon 与 Autopilot 解耦：App 启动默认启动 agent_daemon，不再依赖 Autopilot enabled。
- 新增 dgtf_app/agent_knowledge_sync.py：读取 agent_knowledge.jsonl。
- 将 triage 为 actionable / evaluate / observe 的条目生成 dgtf_memory/dsh_proposals/prop-kn-*.json。
- 每轮最多新增 5 条；同一条目更新时旧 pending 提案自动 superseded。
- reassess_audit_proposals.py 新增知识提案复评：条目移除/变化时关闭，否则标记 unchanged。
- 提案为 pending、manual 分类，供 DSH 巡检复评；不自动改源码。

## 验证

- 知识库 56 条：actionable 1 / evaluate 8 / observe 35，共 44 条目标。
- 首轮同步创建 3 条，第二轮创建 3 条，已有项正确 skipped。
- reassess 能识别 prop-kn-* 并保持/关闭。
- App 全方位检查、selftest、版本一致性、fast_gate。

## 静态缓存

2.1.26-knproposals
