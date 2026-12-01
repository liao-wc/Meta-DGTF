# 新目标第7轮：项目规则→技能候选

## 新增

- scripts/derive_rule_skills.py。
- 读取 project_rules.jsonl active 规则。
- 按域映射为受控步骤/工具/verifier。
- 调用 skill_lifecycle.propose 去重生成 candidate。
- 输出 docs/reports/rule_skills_latest.json。

## 本次派生

- active_rules=1。
- rule-coverage-gap-5d9fe133 → skill-4e8e00b4a8（candidate）。
- 技能步骤：读取 coverage→定位缺口→标记直证门→不重复重试。
- skills total=24，active=7，candidate=4。

## 结论

- 反馈/规则/技能三层已连通：snapshot→rules→skill candidate。