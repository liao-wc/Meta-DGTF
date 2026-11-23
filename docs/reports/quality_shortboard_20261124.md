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
