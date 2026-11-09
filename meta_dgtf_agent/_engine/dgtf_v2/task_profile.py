# -*- coding: utf-8 -*-
"""多领域 / 多场景 / 简单-复杂 任务画像。

只从题面字符做可复现推断；不冒充领域标签真值，推断结果写进产物供评估。
"""
from __future__ import annotations
import re
from collections import Counter

DOMAIN_RULES = [
    ("math", ("数学", "计算", "多少", "几", "方程", "概率", "几何", "统计", "加法", "减法", "乘法", "除法", "bolts", "eggs", "profit", "percent", "equation",
              "极限", "导数", "积分", "函数", "矩阵", "\\lim", "\\frac", "sin", "tan", "概率分布")),
    ("computing_ai", ("代码", "编程", "算法", "模型", "人工智能", "机器学习", "Python", "API", "HTTP", "状态码", "数据库", "系统", "token", "LLM", "神经网络", "二叉树", "先序", "正则", "regex", "RISC", "流水线", "寄存器", "pipeline", "register")),
    ("natural_science", ("物理", "化学", "生物", "量子", "原子", "细胞", "能量", "光速", "基因", "天文", "质点", "运动学", "火星", "卡车", "加速", "摩擦", "彗星", "短周期", "望远镜", "折射", "热力学", "内能", "理想气体", "重组DNA", "突变", "氨基酸", "细菌", "透镜", "焦距",
                         "弹簧", "劲度系数", "作功", "电磁", "电场", "磁场", "热力学", "电子", "观察性队列", "随机试验")),
    ("medicine_health", ("医学", "疾病", "症状", "治疗", "药物", "患者", "临床", "健康", "诊断", "传染", "结核病", "细胞免疫", "免疫", "hyoid", "trigeminal", "somatic motor", "embryological",
                         "胸痛", "放射", "出汗", "急诊", "禁忌证")),
    ("engineering_tech", ("工程", "制造", "机械", "电子", "芯片", "材料", "结构", "设备", "施工", "工艺")),
    ("law_policy", ("法律", "法规", "合同", "判决", "权利", "政策", "监管", "合规", "责任", "立法",
                  "构成", "犯罪", "刑法", "民法", "盗窃", "行为构成")),
    ("economics_finance", ("经济", "金融", "投资", "市场", "成本", "收益", "通胀", "利率", "财政", "股票", "价格", "垄断", "成本函数", "需求函数", "利润最大化", "年金", "现值", "年利率", "菲利普斯", "Phillips",
                          "GDP", "国内生产总值", "菲利普斯", "货币", "关税")),
    ("history_archaeology", ("历史", "考古", "墓葬", "遗址", "朝代", "文物", "古代", "出土", "青铜", "文献", "洋务", "洋务派", "Mayan", "Pacal", "Cahokia", "Conestoga", "Pauketat",
                            "毛泽东", "中国共产党", "社会主义建设", "革命", "十大关系")),
    ("geography_climate", ("地理", "国家", "城市", "气候", "天气", "海洋", "山脉", "河流", "极端天气", "温度",
                             "内涝", "排水", "绿地", "预警", "洪水", "适应", "数字地球", "经纬网", "地图", "地球", "太阳辐射")),
    ("philosophy_ethics", ("哲学", "伦理", "道德", "正义", "价值", "意义", "存在", "自由", "义务")),
    ("social_psychology", ("社会", "心理", "群体", "行为", "认知", "情绪", "偏见", "极化", "关系", "attitudes", "behavior", "consultation", "Caplan", "Ani",
                          "态度", "控制点", "归因", "信念", "自我效能")),
    ("business_management", ("企业", "管理", "组织", "战略", "运营", "团队", "供应链", "客户", "品牌", "年金", "现值", "Hygiene", "Ohio", "leadership",
                            "雨水收集", "维护", "可追溯")),
    ("language_literature", ("语言", "文学", "写作", "翻译", "诗", "小说", "语义", "修辞")),
    ("arts_culture", ("艺术", "文化", "音乐", "绘画", "电影", "设计", "审美", "传统")),
    ("daily_life", ("生活", "日常", "做饭", "旅行", "家庭", "购物", "时间", "睡眠",
                     "冰箱", "冷藏室", "冷藏", "结冰", "化霜", "门封条")),
]
SCENARIO_RULES = [
    ("math_word_problem", ("多少", "几", "计算", "总数", "利润", "比例", "概率",
                            "how many", "total", "profit", "percent", "rate", "cost", "eggs", "bolts")),
    ("diagnosis", ("诊断", "原因", "故障", "为什么", "症状", "异常")),
    ("decision", ("应该", "选择", "还是", "是否", "优先", "决定", "怎么办")),
    ("planning", ("计划", "步骤", "方案", "如何", "怎样", "流程", "实施")),
    ("design", ("设计", "架构", "机制", "规则", "制度", "方案")),
    ("evaluation", ("评估", "判断", "评价", "标准", "能否", "可行性")),
    ("comparison", ("比较", "区别", "优劣", "对比", "vs", "还是")),
    ("prediction", ("预测", "未来", "趋势", "会怎样", "一年内")),
    ("coding", ("代码", "函数", "实现", "debug", "编程", "API")),
    ("causal", ("为什么", "原因", "导致", "影响", "机制")),
    ("creative", ("写", "创作", "故事", "诗", "文案")),
]


def _hit(q: str, words) -> list:
    return [w for w in words if w.lower() in q.lower()]


def _complexity(q: str, scenario: str) -> tuple:
    n = len(q)
    commas = q.count("，") + q.count(",") + q.count("；") + q.count(";")
    asks = len(re.findall(r"[？?]", q))
    if scenario == "closed_choice":
        if any(x in q for x in ("\\lim", "\\frac", "\\int", "\\sum", "方程", "函数")):
            return "complex", 0.7
        if n > 120:
            return "complex", 0.65
        if n <= 60:
            return "simple", 0.7
        return "medium", 0.6
    if n <= 40 and commas <= 1 and scenario in ("math_word_problem", "factual_qa", "comparison"):
        return "simple", 0.8
    if n > 120 or commas >= 4 or asks >= 2 or any(k in q for k in ("多阶段", "同时", "约束", "综合", "系统", "长期")):
        return "complex", 0.7
    return "medium", 0.6


def infer(question: str) -> dict:
    q = str(question or "").strip()
    _stem = q.split("\nA. ")[0].strip() if "\nA. " in q else q
    dom = []
    for name, words in DOMAIN_RULES:
        hits = _hit(_stem if ("\nA. " in q) else q, words)
        if hits:
            dom.append({"domain": name, "hits": hits[:3],
                        "score": sum(len(str(w)) for w in hits)})
    if not dom and ("\nA. " in q):
        for name, words in DOMAIN_RULES:
            hits = _hit(q, words)
            if hits:
                dom.append({"domain": name, "hits": hits[:3],
                            "score": sum(len(str(w)) for w in hits)})
    dom.sort(key=lambda x: (x.get("score", 0), len(x["hits"])), reverse=True)
    domains = [x["domain"] for x in dom] or ["general"]
    scenario = "factual_qa"
    s_hits = []
    for name, words in SCENARIO_RULES:
        hits = _hit(q, words)
        if hits:
            s_hits.append((name, hits))
    if re.search(r"\nA[\.、]", q) and re.search(r"\nB[\.、]", q) and re.search(r"\nC[\.、]", q):
        scenario = "closed_choice"
    elif s_hits:
        s_hits.sort(key=lambda x: len(x[1]), reverse=True)
        scenario = s_hits[0][0]
    complexity, conf = _complexity(q, scenario)
    evidence = "official_fact" if (domains[0] in ("natural_science", "history_archaeology", "geography_climate") and complexity == "simple") else (
        "calculation" if "math_word_problem" == scenario else "process_contract")
    if scenario == "closed_choice":
        contract_required = ["direct_answer"]
        quality_expectation = "closed_choice_direct"
    elif complexity == "simple" and scenario in ("factual_qa", "comparison", "coding", "math_word_problem"):
        contract_required = ["direct_answer", "boundary"]
        quality_expectation = "direct_answer_with_boundary"
    elif scenario in ("decision", "design", "planning", "evaluation", "diagnosis") or complexity == "complex":
        contract_required = ["integration", "tension", "residual_risk", "falsifier"]
        quality_expectation = "full_process_contract"
    else:
        contract_required = ["direct_answer", "residual_risk"]
        quality_expectation = "direct_answer_with_risk"
    return {"schema": "dgtf.task_profile.v1", "question": q,
            "domains": domains[:3], "primary_domain": domains[0],
            "domain_hits": {x["domain"]: x["hits"] for x in dom[:3]},
            "scenario": scenario, "complexity": complexity,
            "complexity_confidence": conf,
            "length": len(q),
            "evidence_standard": evidence,
            "quality_expectation": quality_expectation,
            "contract_required": contract_required,
            "note": "启发式画像，不是领域标签真值；用于评估覆盖与证据标准选择。"}
