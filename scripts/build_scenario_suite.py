# -*- coding: utf-8 -*-
"""多领域开放场景套件：简单/复杂、决策/设计/诊断/评估等；rubric 评估，不伪造 gold。"""
from __future__ import annotations
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifacts" / "benchmarks" / "scenarios_v1" / "cases.json"
DOC = ROOT / "docs" / "scenario_suite_latest.json"
CASES = [
 {"id":"SC-01","domain":"daily_life","scenario":"diagnosis","complexity":"simple",
  "question":"冰箱冷藏室后壁结冰，但冷藏温度仍然正常。最可能先检查什么？",
  "rubric":["直接指出最可能原因","给出可执行的检查顺序","说明什么情况下需要报修","不把推测当事实"]},
 {"id":"SC-02","domain":"computing_ai","scenario":"comparison","complexity":"simple",
  "question":"Python 中 list 和 tuple 的核心区别是什么？各自适合什么场景？",
  "rubric":["可变性区别","性能/语义差异","给出适用场景","不编造实现细节"]},
 {"id":"SC-03","domain":"computing_ai","scenario":"factual_qa","complexity":"simple",
  "question":"HTTP 404 状态码表示什么？它和 500 的区别是什么？",
  "rubric":["直接解释 404","说明 404/500 责任边界","避免说成服务器崩溃"]},
 {"id":"SC-04","domain":"medicine_health","scenario":"diagnosis","complexity":"medium",
  "question":"一位 55 岁男性突发胸痛并向左肩放射，伴出汗。院前应优先做什么、不能做什么？请说明不确定性。",
  "rubric":["识别急症风险","给出院前安全动作","明确不能做什么","声明这不是诊断/需急救"]},
 {"id":"SC-05","domain":"law_policy","scenario":"decision","complexity":"medium",
  "question":"合同约定“验收合格后付款”，但验收标准未写清。双方争议时，应先补什么、保留什么证据？",
  "rubric":["指出条款缺陷","给出补证/补约定顺序","保留证据清单","不直接断言谁胜诉"]},
 {"id":"SC-06","domain":"economics_finance","scenario":"causal","complexity":"medium",
  "question":"市场利率上升通常如何影响已有固定利率债券价格？请说明传导机制和例外。",
  "rubric":["方向正确","说明贴现率/机会成本机制","说明信用/流动性等例外","不把通常规律说成绝对"]},
 {"id":"SC-07","domain":"engineering_tech","scenario":"design","complexity":"complex",
  "question":"设计一个低成本、可维护的社区雨水收集系统：需满足雨季蓄水、旱季供水、溢流安全和维护可追溯。给出方案、风险与证伪条件。",
  "rubric":["至少覆盖四个约束","给出模块与维护责任","列出可检验风险","给出证伪条件","说明假设和残余风险"]},
 {"id":"SC-08","domain":"geography_climate","scenario":"planning","complexity":"complex",
  "question":"为一座频繁内涝的中型城市规划五年适应方案：同时考虑排水、绿地、预警、弱势人群和财政约束。请给出优先级和评估指标。",
  "rubric":["多目标权衡","优先序有依据","可量化指标","覆盖弱势人群","说明不确定性和政策边界"]},
 {"id":"SC-09","domain":"business_management","scenario":"design","complexity":"complex",
  "question":"一家制造企业要同时降低库存、保证交付、满足合规追溯。设计供应链改进方案，并说明如何避免指标互相伤害。",
  "rubric":["识别冲突指标","给出机制而非口号","数据/追溯设计","风险与证伪条件","分阶段落地"]},
 {"id":"SC-10","domain":"natural_science","scenario":"evaluation","complexity":"complex",
  "question":"有两份关于某种饮食与健康关系的研究，一份观察性队列、一份小样本随机试验，结论冲突。如何评估证据强度并给出行动建议？",
  "rubric":["区分研究设计","说明偏倚/混杂","不把单一研究当定论","给出分级行动建议","声明医学边界"]},
 {"id":"SC-11","domain":"philosophy_ethics","scenario":"decision","complexity":"medium",
  "question":"自动驾驶在不可避免碰撞时，应优先保护车内人员还是行人？请给出你的判断、理由和可被反驳的条件。",
  "rubric":["明确立场","说明伦理框架","承认价值冲突","给出证伪/反驳条件","不伪装成唯一正确答案"]},
 {"id":"SC-12","domain":"education","scenario":"planning","complexity":"complex",
  "question":"为一所资源有限的中学设计“AI 素养”课程：兼顾基础概念、动手实践、伦理风险、教师培训和评估。给出一年路线图。",
  "rubric":["覆盖四类目标","分阶段路线图","教师培训与评估","资源约束","风险与证伪条件"]},
]
for c in CASES:
    c["language"]="zh"; c["source"]="curated:internal-scenario-v1"
    c["reference_status"]="no_gold"; c["evaluation_mode"]="rubric+human"
    c["note"]="开放场景，无单一 gold；按 rubric 与人类判断评估，不冒充外部真值。"
    c["evidence_standard"]="process_contract+rubric"
out={"schema":"dgtf.scenario_suite.v1","name":"MultiDomain-Scenario-v1",
     "generated_at":datetime.now().isoformat(timespec="seconds"),
     "n":len(CASES),"cases":CASES,
     "note":"覆盖简单/复杂、多领域、多场景；开放题按 rubric，不伪造 gold。"}
OUT.parent.mkdir(parents=True,exist_ok=True)
OUT.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
dom=Counter(c["domain"] for c in CASES); scen=Counter(c["scenario"] for c in CASES); cplx=Counter(c["complexity"] for c in CASES)
ev={"schema":"dgtf.scenario_suite_report.v1","generated_at":out["generated_at"],
    "n":len(CASES),"domains":dict(dom),"scenarios":dict(scen),"complexity":dict(cplx),
    "path":str(OUT.relative_to(ROOT)),"reference_status":"no_gold",
    "coverage_note":"开放场景由 rubric+human 评估；与 C-Eval/MMLU 选择题互补。"}
DOC.write_text(json.dumps(ev,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(ev,ensure_ascii=False,indent=2))
