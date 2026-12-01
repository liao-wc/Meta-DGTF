# 目标第13轮：SA 自治状态接口

## 新增

- /api/sa/autonomy/status。
- 汇总 pending 提案、策略账本、autopilot/self_cycle、learning/feedback。
- App 2.16.238。

## 实测

- pending_proposals=0。
- policy_holds=4（artifact-pairing/duplicate-questions/quality-needs-evidence/run-errors）。
- autopilot enabled=true，thread_running=true。
- learning runs=357，feedback 已更新。
- health warnings=[]。

## 状态

- 12/12 effective；payload 可被 UI/巡检直接消费。