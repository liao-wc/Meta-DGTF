# App 2.10.50

日期：2026-11-11
类型：PATCH 批量发布

## 主题

自学习、自迭代闭环与灰度治理。

## 改动

- SA EML shadow、晋升候选、推荐一致性、灰度 active、失败阈值回滚。
- SA EML 合成/真实样本隔离、灰度路由/分类白名单。
- DGTF EML 经验复用至 SA EML。
- 经验技能库：成功 mission 技能蒸馏、检索、去重、复用计数。
- 执行后 Critique：assessment、lessons、面板。
- 失败驱动自改进任务、自我改进提案库与解析。
- 分析型任务强制答案通道。
- hints 元数据通道，避免污染任务文本。
- mission 原子写、多行任务单阶段、技能/批判提示隔离。

## 验证

- App 全量检查 PASS
- Super Agent E2E PASS
- v2main UI E2E PASS
- 单元测试 6/6
- SA EML 灰度/回滚 PASS
- 技能库/提案闭环 PASS
