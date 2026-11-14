# App V2.11.211 发布说明

日期：2026-11-14
主题：CADF 人工盲评入口（APP）

## 新增

### API

GET /api/super_agent/cadf/blind/next
POST /api/super_agent/cadf/blind/vote

- 从 30 题盲评数据集中循环出题；
- A/B 顺序按题号稳定随机；
- 投票写入 dgtf_memory/cadf_blind_votes.jsonl；
- 返回 baseline/pruned/tie 统计；
- 不下发 expected 与真实分组，避免揭示。

### UI

Super Agent 面板顶部新增“CADF 盲评”：

- 显示问题；
- A/B 两个匿名答案按钮；
- 平局/换一题；
- 实时显示已评票数与胜负统计。

### 门禁

新增 cadf_blind_ui 套件，门禁扩为 34 套。

## 验证

无头 UI 验收：

cadf_blind.ui_visible    PASS
cadf_blind.question      PASS
cadf_blind.options       PASS
cadf_blind.vote_recorded PASS（votes 0→1）
cadf_blind.screenshot    PASS（131820B）

截图：outputs/cadf_blind_ui.png

版本号 2.11.210 → 2.11.211，缓存标记 2.11.211-cadf-human-review。
