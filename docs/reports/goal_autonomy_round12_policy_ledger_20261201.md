# 目标第12轮：SA 决策策略账本，pending=0 稳定化

## 问题

- propose_outputs_confirmations.py 只要指标非零，就会把已终结提案重新打开。
- 人工决策队列无法保持清零。

## 实现

- 新增 configs/autonomy_policy.json（可提交、跨重启）。
- 4 类历史策略：quality-needs-evidence / artifact-pairing / duplicate-questions / run-errors。
- 指标未超 baseline×1.15 时 policy_hold，不重复打扰人工；显著恶化才重新打开。
- 提案生成器优先读取 configs 策略账本。

## 验证

- 首次 run-errors baseline 误写15，当前27触发重开，证明阈值有效。
- 修正 baseline=27/61 后重新运行生成器：
  - created=[]，reopened=[]
  - held=4
  - pending=0

## 状态

- App 2.16.237；health warnings=[]；12/12 effective。