# 目标第2轮：storage 周期自愈 + 人工决策减量

## storage 周期验证

- 把 latest 快照改成 7200s 前。
- POST autopilot action=cycle。
- 2s 内自动刷新：age 7200s → 0.2s。
- health warnings=[]。

## 人工决策减量

- pending 6 → 4。
- 两条知识提案：翻译模型目录核对、DeepSeek 更新追踪。
- SA 依据策略自动结论：质量收口期不切换模型，保持当前 DeepSeek 配置，后续质量窗口复盘。
- 知识条目 triage=already_applied，applied=true；提案 superseded。
- 剩余4条为 audit 质量/预算类人工门（异常run/重复题/配对缺口/needs_evidence），保留必要审批。

## 状态

- App 2.16.234；health warnings=[]；12/12 effective。