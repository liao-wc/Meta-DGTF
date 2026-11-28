# SA 质量短板 2026-11-24

## 雷达质量轴
- 旧值：100（错误率回退，掩盖真实质量）
- 新值：13.1（answer_ready_rate）
- 数据源：docs/quality_kpi_latest.json recent.ready_rate

## 真实读数
- recent 主样本：200
- ready_true：16
- ready_false：106
- ready_rate：13.1%
- unverified：97
- verified：23
- needs_evidence：2

## 主要缺失契约
- 证伪条件：31
- 整合后的回答：20
- 保留的张力/未判定：14
- 残余风险：14
- 确定的部分：11
- 被打破/失效的部分：11
- 退回 0 的残余：11
- 证据/可检验动作：6
- 构造出的结构：6
- 仍然空白的部分：6

## 2026-11-24 14:05 更新（最新 verified pack）
- pack：20261124_135553
- answer_ready：true
- answer_quality：verified
- answer_contract_missing：[]
- standard_all：true
- all_closure：closure=1.0 / actions=5 / risks=6 / gaps=[]
- FastGate 41/41，outputs_consistency PASS。
- 聚合 ready_rate 仍为 13.1，需要更多 verified 样本抬升。

## 2026-11-24 13:56 更新
- 契约缺失：0。
- standard_all：true（四层全达标）。
- all_closure：closure=1.0 / actions=5 / risks=6 / gaps=[]。
- answer_ready 仍为 false，原因只剩“内容仍需外部验证”。
- 这不再是格式/过程缺失，而是外部验证门。

## 2026-11-24 13:14 更新
- 2M 真实任务：ops_stop_hit=false，无预算停止。
- 仍产出完整 all_closure：closure=1.0 / actions=5 / risks=6 / not_do=3。
- 但 answer_ready=false，原因变成“路线回答契约缺失：整合后的回答”。
- 说明预算已不是唯一瓶颈，回答契约仍有随机缺口。

## 2026-11-24 12:58 更新
- 1M 真实任务首次产出完整 all_closure：
  - closure=1.0 / actions=5 / residual_risks=6 / not_do=3 / confidence=0.7571
- 回答契约已补齐。
- answer_ready 仍为 false，原因只剩“内容仍需外部验证”。
- 这不再是格式缺失，而是外部验证链路缺口。

## 结论
雷达质量轴已经从“假 100”改为“真 13.1”。
下一步不是调分数，而是提高 ready_rate：
- 答案装配必须写出证伪条件和残余风险；
- 必须写出整合后的回答；
- 必须保留张力和未判定部分；
- 不能只写“无/不适用”占位。

## 证据
- docs/quality_kpi_latest.json
- dgtf_app/agent_console.py（answer_ready_rate）
- dgtf_app/static/app.js（quality_score 渲染）
