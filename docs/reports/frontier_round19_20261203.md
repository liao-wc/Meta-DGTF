# 前沿路线 · 第 19 轮：高危步骤审批门

## 前沿检索

- Azure HITL：暂停等待人工批准后恢复；
- nava-agent：APPROVAL 策略 + CRITICAL 硬阻断；
- 结论：高危动作必须 pause → approve → resume。

## 新能力

- 危险关键词自动标记：发布/回滚/删除/付款/转账/生产环境/部署/安装/sudo/rm -rf
- run_goal_loop 遇到未批准高危步骤：
  - status=awaiting_approval
  - 不执行、runs=0
- API：action=approve&id=&step=
- approve 后 goal 恢复 active

## 验证

- 高危目标“发布 2.16.999 到生产环境”：
  - approval_required=true
  - tick → awaiting_approval，runs=0
  - approve → active，approved=true
- 安全目标“当前 pending”：
  - tick → done，runs=1

## 环境

APP 2.16.464
warnings=[]
pending=0
余额 ¥6.05