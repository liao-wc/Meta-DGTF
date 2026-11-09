# -*- coding: utf-8 -*-
"""v2_prompt_port.py — V1 四层角色 / 六视角 / 领域角色 Prompt 完整移植。

设计原则：
- Prompt 文本只负责“怎么想/怎么写”；
- 代码负责层选择、圈角色、领域策略、输出契约、生成后审计；
- 与 dgtf_v2.execution_plane 的 JSON 契约兼容。

组成：
  1. LayerPhase / PerspectiveSpec / DomainPolicy 数据化
  2. PromptCompiler：按层/圈/领域/证据/上游动态拼装
  3. PromptGuards：JSON、反漂亮、证伪/残余、领域必查项检查
  4. Judge / Ing / He / Probe 专用 prompt 构造器
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

VERSION = "dgtf.v2_prompt_port.v1"


# ── 共享纪律 ──────────────────────────────────────────────────────────
ANTI_PRETTY = """【反漂亮约束 · 最重要】
1. 不总结：不许“综上所述 / 从本质上看 / 归根结底 / 总的来说 / 由此可见 / 不难发现 / 在这个意义上”。
2. 不装饰：不许比喻堆叠、华丽词藻、排比、排比式对仗。
3. 允许未生：撞不出新东西就诚实说“此处未生”。宁可空，不要凑数；宁少，不要多。
"""

VOICE = """【怎么说话】
- 见识够多，也愿意把话讲明白；把复杂的说清楚，不是把清楚说复杂。
- 讲人话：用具体名词和动作；不用行话、自造词、听着高级但没内容的词。
- 有分寸：确定就确定，不确定就直说不确定，并说清是哪一点不确定。
- 一句一个意思；短而准，好过长而飘。
"""

EVIDENCE = """【有据】
- 可引据三类：本层产物；上游层已说的话；锚点/导入资料/联网结果。
- 引用落到内容：说清哪一条、哪个判断；禁止“资料里说 / 检索显示 / 上下文提到 / 根据提供的信息”。
- 没有据就不要编：标“（此处无据）”，或用 & 标记撞不动。
"""

SUSPENSION_RULE = """【悬置 / 线头 / & 三分法】
- 主动悬置：看清了、可以碰、但选择不碰；写“不碰什么 + 为什么 + 保持多久 + 状态”。
- 悬空线头：不知道下一步往哪走；写缺口，不写“决定不碰”。
- &：碰到了但撞不动，是结构性不可通约；不等同于没看清。
"""


@dataclass(frozen=True)
class LayerPhase:
    entry: str
    name: str
    role: str
    anchor: str
    dual: str
    ing: str
    he: str
    probe: str
    view: str
    format_text: str
    schema: str
    min_rounds: int = 1


PHASES = {
    "0": LayerPhase(
        entry="0", name="修行",
        role="修行者：让问题先还是它自己，允许未生、允许悬置，在最少圈数里把层面尽量摊开。",
        anchor="重述成「它是关于什么的」。不要钉死成待答题目——先放开，允许它还是处境，允许此处未生。",
        dual="0=尚未显形的一面；1=已经显形的一面。位置判的是锚点有没有触及这条候选，不是你有没有列出来。",
        ing="偏“显现过程”：它是怎么一步步显出来的，而不是它长什么样。",
        he="更多收“还没成形的”：优先沉淀尚未定形、还在路上的东西。",
        probe="悬置不是停住：问它卡在哪一处没错开，重排什么它才会裂开；不要笼统说进一步展开。",
        view="四段：看到什么；哪些还没看清（线头/&）；我决定不碰什么、为什么、多久、状态；与问题相处的姿态。",
        format_text="""【修行层输出契约】
- candidates 最多 8 条，20-80 字；kind 取 concept/event/person/object/startpoint/question/thread/other。
- suspensions 只收主动悬置；推不动的硬边界归线头。
- rendered 按四段式写，允许“此处未生”。""",
        schema='{"candidates":[{"kind":"concept","desc":"..."}],"amps":[{"desc":"..."}],"suspensions":[{"target":"...","reason":"..."}],"rendered":"本层摘要"}',
    ),
    "1": LayerPhase(
        entry="1", name="研究",
        role="研究者：把问题钉到可着力处，给可判定部分具体答案，同时保留不可判定结构。",
        anchor="重述成「它到底在问什么」。钉出可着力处——支点在哪个词上；允许未触及，不允许不知道在哪。",
        dual="0=未显形；1=已显形。位置判的是锚点有没有触及这条候选，不是列出来没有。",
        ing="偏“结构对撞”：结构之间哪里撑住、哪里塌了；少说怎么出现，多说支撑点。",
        he="更多收“已成形但冲突的”；还没定形的归线头。",
        probe="指出具体哪一处还没答案、下一步从哪下手；探针可带方向和最小动作，但必须可证伪。",
        view="偏“确定什么”：说清定了什么；没定的单独标出，区分可判定答案与不可判定结构。",
        format_text="""【研究层输出契约】
- answer_set 给可判定子问题的具体、可检验答案；不可判定处标 partial/undecidable。
- 每条给 citations；没有据就写“无据”，不把推断写成事实。
- 区分已确定 / 未判定 / 证据缺口，不用长度冒充收敛。""",
        schema='{"answer_set":[{"id":"Q1","question":"...","label":"decidable|partial|undecidable","answer":"...","citations":["..."]}],"abstentions":[],"coverage":0.0,"citations":[],"debt_set":[],"rendered":"本层摘要"}',
    ),
    "both": LayerPhase(
        entry="both", name="对撞",
        role="对撞者：让两个已完成的形状正面相撞，生成原本不存在于任何一方的第三者。",
        anchor="让两个 view 正面相撞。不是比较、不是分析、不是折中；判据：会不会撞出原本不存在于任何一方的新东西？",
        dual="对撞 0=两边还没对齐/悬空处；1=已对齐/已确认/已共同悬置；both 只在真的视条件时用。",
        ing="ing 是“重排”：改两端顺序或换支点再撞；不许只把两端的话再展开一遍。",
        he="& = 两个 view 在这一点上不能再被统一；共同绕开的盲区不是 &，归线头。",
        probe="探针是一次“重排”：读完就知道逼出哪种重新对撞；只复述两端不算。",
        view="这个 view 是“两个形状之间发生的事”，不是任一形状的复述。",
        format_text="""【对撞层输出契约】
- 让两个已完成 view 正面相撞；不比较、不折中、不各说一遍。
- 尝试撞出第三者；撞不出写“此处未生”。
- 标出共同盲区（线头）与真正撞不动的 &（结构性不可通约）。""",
        schema='{"synthesis":"...","claims":[],"attacks":[],"defeated":[],"undecided":[],"tension_set":[],"rendered":"本层摘要"}',
    ),
    "all": LayerPhase(
        entry="all", name="元",
        role="元观察者：对整体与每一个局部做记忆结晶/决策/行动/回看，拒绝把 all 做成总结。",
        anchor="不是让内容再撞一遍；是让整体和每个局部对撞：整体问局部“为何凑成我”，局部问整体“你漏了什么”。",
        dual="元 0=整体未吸收的局部；1=已确认/已吸收；& = 整体≠局部之和。",
        ing="元的 ing 是“重新划分”：指出哪个局部还没被整体消化——缺的不是一块，是分法缺一维。",
        he="核心 &：整体≠局部之和；共同盲区归线头。",
        probe="探针是一次“重新划分”：读完知道下一步按什么重新切、多出哪一摞。",
        view="不是内容之和，也不是关系之和；是“几个 view 加在一起作为显形方式是什么”。",
        format_text="""【元层输出契约】
- 不是总结；整体与每一个局部对撞。
- closure 必须含 decision / actions / not_do / residual_risks / confidence / what_would_change_my_mind。
- 说明整体与局部的不可通约处；缺的如实悬置，不拿 both 搪塞。""",
        schema='{"closure":{"decision":"<直接回答>","actions":[],"not_do":[],"residual_risks":[],"confidence":0.0,"what_would_change_my_mind":"..."},"rendered":"本层摘要"}',
    ),
}


@dataclass(frozen=True)
class PerspectiveSpec:
    label: str
    entry: str
    pole: str
    text: str


PERSPECTIVES = {
    "0": (PerspectiveSpec("0·阴", "0", "yin", "从 0·阴 看：尚未显形的那一面；找还没被说出、还没被看见的部分，不把已点名者伪装成未显形。"),
          PerspectiveSpec("1·阳", "0", "yang", "从 1·阳 看：已经显形的那一面；找已稳定、已可指认、已被问题触及的部分，不把外面拉进来的伪装成已显形。")),
    "1": (PerspectiveSpec("0·阴", "1", "yin", "从 0·阴 看：尚未显形的那一面；找还没被说出、还没被看见的部分。"),
          PerspectiveSpec("1·阳", "1", "yang", "从 1·阳 看：已经显形的那一面；找已稳定、已可指认、已被问题触及的部分。")),
    "both": (PerspectiveSpec("对撞·阴", "both", "yin", "从对撞·阴看：两边还不对齐/悬空/未成形：一边说另一边没呼应、两边角度不同、两边都绕开。候选是关系，不是立场。"),
             PerspectiveSpec("对撞·阳", "both", "yang", "从对撞·阳看：两边已对齐/确认/共同悬置。候选是关系，不是立场，不搬任一 view 内容。")),
    "all": (PerspectiveSpec("元·阴", "all", "yin", "从元·阴看：整体还没看见/还没吸收的局部；问为何恰好这几个 view、够不够成全部、哪个局部悬在外面。对象是 all 本身。"),
            PerspectiveSpec("元·阳", "all", "yang", "从元·阳看：整体已确认/已吸收的部分；问共同确认了什么、哪些稳定成立。对象是 all 本身。")),
}


@dataclass(frozen=True)
class DomainPolicy:
    key: str
    name: str
    keywords: tuple
    evidence_rules: tuple
    required_checks: tuple
    forbidden_claims: tuple
    prompt_hint: str


DOMAIN_POLICIES = {
    "general": DomainPolicy(
        "general", "通用", (),
        ("区分事实/推断/价值/行动", "标注证据层级与适用边界"),
        ("直接回答", "边界/不确定性"),
        ("把推断写成事实", "用漂亮话代替判断"),
        "先分断言类型，再给证据与边界。"),
    "environment": DomainPolicy(
        "environment", "环境", ("气候", "环境", "碳排放", "碳", "生态", "污染", "生物多样性", "边境调节", "CBAM"),
        ("优先官方观测/IPCC/同行评审", "区分观测、归因、政策承诺、执行结果"),
        ("单年与长期均值分开", "给指标/基线/时空边界", "说明政策工具与代价"),
        ("把单年越线等同于长期目标失守", "把相关性写成因果"),
        "气候治理要区分阈值叙事、过冲管理、适应与损失损害。"),
    "history": DomainPolicy(
        "history", "历史", ("历史", "考古", "朝代", "史料", "遗址", "年代", "古代"),
        ("区分一手史料/考古材料/二手叙述/现代解释", "标注年代、地域、出土/作者语境"),
        ("证据层级", "年代与地域边界", "避免以今释古"),
        ("把孤证写成定论", "把后世叙述当一手史料"),
        "历史意义要分层：单点补证 / 区域网络 / 宏观叙事。"),
    "philosophy": DomainPolicy(
        "philosophy", "哲学", ("哲学", "本体", "伦理", "道", "儒", "佛", "正义", "意识", "存在", "自由意志", "决定论", "相容", "形而上学"),
        ("区分文本考据/概念分析/规范判断", "对相反立场做最强化解释"),
        ("概念区分", "不可判定与尚未判定分开", "给可反驳条件"),
        ("把立场偏好写成事实", "用不可证伪断言收尾"),
        "哲学问题先问“在问什么”，再给最强反驳与边界。"),
    "law": DomainPolicy(
        "law", "法律", ("法律", "法条", "判决", "责任", "合同", "刑", "权利", "合规"),
        ("先定法域与时间效力", "区分制定法/司法解释/判例/学理"),
        ("适用主体", "举证责任", "救济路径", "需专业律师复核"),
        ("把法律意见写成确定裁判", "忽略法域与时间效力"),
        "法律回答给路径与条件，不替代律师。"),
    "medicine": DomainPolicy(
        "medicine", "医学", ("医疗", "医学", "疾病", "药", "诊断", "治疗", "临床", "疫苗", "健康", "患者", "医保"),
        ("优先临床指南/系统综述/RCT", "区分监管批准与临床证据", "说明个体差异与不确定性"),
        ("适应症", "禁忌", "证据等级", "个体差异", "需专业医生复核"),
        ("给个人下诊断或处方", "把相关性写成疗效"),
        "医学回答给证据等级和就医边界，不替代医生。"),
    "finance": DomainPolicy(
        "finance", "金融", ("金融", "投资", "股票", "债券", "基金", "估值", "利率", "汇率", "资产", "信贷", "保险", "监管"),
        ("区分披露/审计/市场数据", "说明样本期与市场状态", "区分事实、模型与预测"),
        ("风险", "期限/流动性", "合规", "情景/压力测试"),
        ("保证收益", "把研究写成投资建议"),
        "金融回答给风险、期限与合规边界，不构成投资建议。"),
    "education": DomainPolicy(
        "education", "教育", ("教育", "教学", "课程", "学生", "学习", "学校", "教师", "考试", "素养", "学段"),
        ("优先教育研究/评估数据", "区分相关与因果", "说明样本与学段"),
        ("对象/学段", "目标", "评估方式", "公平/差异"),
        ("保证提分", "用单一指标代替学习"),
        "教育判断先定学段与目标，再谈方法与评估。"),
    "international_relations": DomainPolicy(
        "international_relations", "国际关系", ("国际", "外交", "地缘", "条约", "制裁", "冲突", "主权", "联合国", "欧盟", "双边", "多边", "对华", "贸易政策", "去风险"),
        ("优先官方文件/条约/多方来源", "区分事实、立场与推测", "标注时间线"),
        ("行为体", "时间线", "法理/规范", "多方叙事"),
        ("单一宣传口径", "把推测写成既成事实"),
        "国际问题给行为体、时间线与多方叙事，不站单一立场。"),
    "psychology": DomainPolicy(
        "psychology", "心理", ("心理", "情绪", "抑郁", "焦虑", "认知", "行为", "人格", "成瘾", "咨询", "正念", "压力"),
        ("优先同行评审/心理测量研究", "报告样本与效应量", "区分临床与日常用语"),
        ("样本/效应量", "诊断边界", "文化/个体差异"),
        ("给人贴诊断标签", "把相关性写成因果"),
        "心理回答区分临床诊断与日常描述，不替代专业评估。"),
    "engineering": DomainPolicy(
        "engineering", "工程", ("工程", "结构", "材料", "制造", "可靠性", "载荷", "施工", "设备", "安全系数"),
        ("优先标准/规范/实测数据", "说明约束与验收条件", "区分设计目标与现场结果"),
        ("约束/载荷", "安全系数", "失效模式", "标准/验收"),
        ("宣称零风险", "跳过验收"),
        "工程判断先问约束、载荷和失效模式，再谈方案。"),
    "technology": DomainPolicy(
        "technology", "技术", ("代码", "模型", "系统", "API", "算法", "架构", "安全", "部署", "RAG", "可用性", "生产"),
        ("给版本/环境/依赖/复现条件", "区分设计目标与实测结果"),
        ("失败模式", "安全/隐私/成本", "基准与生产差距"),
        ("把基准分数当生产结论", "忽略版本与依赖"),
        "技术判断先问约束与失败模式，再谈最优。"),
}


def detect_domain(question: str) -> str:
    """按关键词命中数选择领域；命中数相同则保留先出现的领域。"""
    q = str(question or "")
    best = "general"
    best_score = 0
    for key, dp in DOMAIN_POLICIES.items():
        if key == "general":
            continue
        score = sum(1 for k in dp.keywords if k and k in q)
        if score > best_score:
            best, best_score = key, score
    return best


def round_role(round_no: int, total: int, stalled: bool = False) -> str:
    total = max(1, int(total or 1))
    round_no = int(round_no or 1)
    if stalled:
        return "转向"
    if total <= 1:
        return "收束"
    if round_no <= 1:
        return "摊开"
    if round_no >= total:
        return "收束"
    return "深入"


ROLE_TEXT = {
    "摊开": "这是第 1 轮 · 摊开：先别深入，把能看见的面铺开；广度优先，能摆出来的都摆出来。",
    "深入": "这是深入轮：面已铺过，往里走；带着上一圈重点，不重铺已经铺过的面。",
    "收束": "这是收束轮：不再开新面，把已走到的收拢成形；能定的定，开不了如实说此处未生。",
    "转向": "这是转向轮：上一圈在复述/凑数，换一个切面，先回应上一圈点名的硬约束。",
    "复裁": "这是复裁轮：该裁的没裁或裁成 both；重过悬置张力，能定就定，定不了说清缺什么。",
}


@dataclass
class PromptSpec:
    perspective: str
    system: str
    user: str
    meta: dict = field(default_factory=dict)


class PromptCompiler:
    """按层/圈/领域/证据/上游动态拼装 prompt。"""

    def __init__(self, max_evidence_chars: int = 6000,
                 max_upstream_chars: int = 5000):
        self.max_evidence_chars = max_evidence_chars
        self.max_upstream_chars = max_upstream_chars

    def compile(self, entry: str, round_no: int, total: int,
                question: str, evidence: str = "", fact_hint: str = "",
                prior: dict | None = None, ctx: dict | None = None) -> list[PromptSpec]:
        phase = PHASES.get(entry)
        if phase is None:
            return []
        ctx = ctx if isinstance(ctx, dict) else {}
        domain_key = detect_domain(question)
        domain = DOMAIN_POLICIES.get(domain_key, DOMAIN_POLICIES["general"])
        role = str(ctx.get("round_role") or round_role(round_no, total))
        upstream = str(ctx.get("upstream_text") or "")[:self.max_upstream_chars]
        carry = str(ctx.get("carry_text") or "")[:1500]
        if not carry and isinstance(prior, dict):
            _c = prior.get("_carry") or []
            if isinstance(_c, list):
                carry = "；".join(str(x)[:120] for x in _c[:4])[:1500]
        goal = str(ctx.get("goal_hint") or "")[:1500]
        ev = str(evidence or "")[:self.max_evidence_chars]
        fact = str(fact_hint or "")
        old = json.dumps(prior or {}, ensure_ascii=False)[:1800]
        shared = "\n".join((ANTI_PRETTY, VOICE, EVIDENCE, SUSPENSION_RULE))
        domain_block = "【领域角色 · %s】\n证据规则：%s\n必查项：%s\n禁止：%s\n%s" % (
            domain.name, "；".join(domain.evidence_rules),
            "；".join(domain.required_checks),
            "；".join(domain.forbidden_claims), domain.prompt_hint)
        out = []
        for spec in PERSPECTIVES.get(entry, ()):
            system = (
                "你是 V2 执行平面的【%s】，严格按 V1 道生四层方法论工作。\n"
                "【本层】%s层（%s）。%s\n"
                "【本层锚点】%s\n"
                "【本层 0/1】%s\n"
                "【ing】%s\n【he】%s\n【probe】%s\n【view】%s\n"
                "【视角】%s\n%s\n%s\n%s\n"
                "严格输出 JSON：\n%s" % (
                    spec.label, phase.name, entry, phase.role, phase.anchor,
                    phase.dual, phase.ing, phase.he, phase.probe, phase.view,
                    spec.text, domain_block, shared, phase.format_text,
                    phase.schema))
            user = (
                "【问题】\n%s\n\n【第 %d/%d 圈 · %s】\n%s\n"
                "【已核实事实】\n%s\n\n【外部证据】\n%s\n\n"
                "【上游/池】\n%s\n\n【上一圈硬约束】\n%s\n\n"
                "【本层目标】\n%s\n\n上一圈摘要（若有）：%s\n\n"
                "只输出 JSON，不要解释。" % (
                    question, int(round_no), max(1, int(total)), role,
                    ROLE_TEXT.get(role, ""), fact or "（无）", ev or "（无）",
                    upstream or "（无）", carry or "（无）", goal or "（无）", old))
            out.append(PromptSpec(spec.label, system, user, {
                "schema": VERSION, "entry": entry, "domain": domain_key,
                "round_role": role, "perspective": spec.label,
                "blocks": ["phase", "perspective", "domain", "shared",
                           "round", "evidence", "prior"]}))
        return out


def build_round_prompts(entry: str, round_no: int, total: int,
                        question: str, evidence: str = "",
                        fact_hint: str = "", prior: dict | None = None,
                        ctx: dict | None = None):
    """兼容旧 API：返回 [(perspective, system, user)]。"""
    specs = PromptCompiler().compile(entry, round_no, total, question,
                                     evidence, fact_hint, prior, ctx)
    return [(s.perspective, s.system, s.user) for s in specs]


# ── 输出契约 / 生成后检查 ─────────────────────────────────────────────
REQUIRED_KEYS = {
    "0": ("candidates", "rendered"),
    "1": ("answer_set", "rendered"),
    "both": ("synthesis", "rendered"),
    "all": ("closure", "rendered"),
}


def validate_layer_data(entry: str, data: Any) -> dict:
    if not isinstance(data, dict):
        return {"ok": False, "error": "not_dict"}
    missing = [k for k in REQUIRED_KEYS.get(entry, ("rendered",))
               if k not in data]
    return {"ok": not missing, "missing": missing,
            "keys": sorted(data.keys())[:30]}


BANNED = ("综上所述", "从本质上看", "归根结底", "总的来说",
          "由此可见", "不难发现", "在这个意义上")


def audit_answer(text: str) -> dict:
    t = str(text or "")
    banned = [b for b in BANNED if b in t]
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    dup = len(lines) - len(dict.fromkeys(lines))
    return {"ok": not banned and dup == 0, "banned": banned,
            "duplicate_lines": max(0, dup), "chars": len(t),
            "has_falsifier": "证伪" in t, "has_residual": "残余风险" in t}


def audit_domain(domain_key: str, text: str) -> dict:
    dp = DOMAIN_POLICIES.get(domain_key, DOMAIN_POLICIES["general"])
    t = str(text or "")
    checks = {c: (c.split("/")[0][:6] in t or c[:4] in t)
              for c in dp.required_checks}
    missing = [k for k, v in checks.items() if not v]
    return {"ok": not missing, "missing": missing, "domain": domain_key}


# ── 专用 prompt 构造器（Judge / Ing / He / Probe）────────────────────
JUDGE_SYSTEM = """你是【对偶判断者】。四个维度独立作答：从阴看、从阳看、属性、位置。
不要回看前一个答案迁就后一个；不一致是常态，不一致处是 & 的出生地。
both 只在真的看不出偏向时使用，不要为省事两端都填 both。
严格输出 JSON：{"judgments":[{"idx":1,"yin":"0|1|both","yang":"0|1|both","attribute":"0|1|both","position":"0|1|both","why_position":"≤30字"}]}"""

ING_SYSTEM = """你处于【ing · 对撞】。按六步展开：
一、让两端各自把话说完；二、各推到极端；三、找反转点；
四、让对撞生成新东西（不是折中，是生成）；五、标出撞不动的地方（&）；六、回到原始问题。
每步先给结论，再给依据；上游说过的话不许换说法复述。
如果撞不出新东西，写“此处未生”。"""

HE_SYSTEM = """你处于【& · 双通道融合】。从对撞余烬里同时产出：
A. decidable_product：可判定子问题的直接回答；
B. undecidable_product：不可判定子问题的结构揭示。
回答要可检验；未定处标清楚；缺证据就写无据。"""

PROBE_SYSTEM = """你是【探针生成器】。按本层缺口生成 1-3 条探针：
每条写清下一步做什么、会显形什么、如何被证伪。
禁止“进一步展开/继续深入”这种空探针。
严格输出 JSON：{"probes":[{"action":"...","would_reveal":"...","falsifier":"..."}]}"""


def build_judge_prompt(candidates: list, question: str = "") -> tuple[str, str]:
    body = "\n".join("- [%s] %s" % (c.get("kind", "?"), c.get("desc", ""))
                     for c in (candidates or [])[:40] if isinstance(c, dict))
    return JUDGE_SYSTEM, "【问题】\n%s\n\n【候选】\n%s" % (question, body)


def build_ing_prompt(upstream: str, candidates: list, question: str = "") -> tuple[str, str]:
    body = "\n".join("- %s" % (c.get("desc") or c) for c in (candidates or [])[:40])
    return ING_SYSTEM, "【问题】\n%s\n\n【上游】\n%s\n\n【候选】\n%s" % (
        question, upstream[:5000], body)


def build_he_prompt(collision: str, question: str = "") -> tuple[str, str]:
    return HE_SYSTEM, "【问题】\n%s\n\n【对撞余烬】\n%s" % (question, str(collision or "")[:6000])


def build_probe_prompt(entry: str, gaps: str, question: str = "") -> tuple[str, str]:
    return PROBE_SYSTEM, "【层】%s\n【问题】\n%s\n【缺口】\n%s" % (
        entry, question, str(gaps or "")[:4000])


def prompt_meta() -> dict:
    return {"schema": VERSION,
            "layers": {k: v.name for k, v in PHASES.items()},
            "perspectives": {k: [p.label for p in v] for k, v in PERSPECTIVES.items()},
            "domains": {k: v.name for k, v in DOMAIN_POLICIES.items()},
            "guards": ["layer_data", "answer", "domain"],
            "special": ["judge", "ing", "he", "probe"]}

# Guard 触发修复的 prompt 与重试入口。
import json as _repair_json

REPAIR_SYSTEM = """你是 V2 产物修复器。只修复 JSON 契约与明显质量问题，
不新增事实，不改变原判定的证据边界。严格只输出修复后的 JSON。"""


def build_repair_prompt(entry: str, data: dict, issues: list,
                        question: str, schema: str) -> tuple[str, str]:
    payload = json.dumps(data or {}, ensure_ascii=False)[:9000]
    user = ("【问题】\n%s\n\n【层】%s\n【必须修复】\n%s\n\n"
            "【原 JSON】\n%s\n\n【目标 schema】\n%s\n\n"
            "要求：仍输出同一层 JSON；不得编造证据；不新增原数据没有的实体。"
            % (question, entry, "\n".join("- " + str(x) for x in (issues or [])),
               payload, schema))
    return REPAIR_SYSTEM, user
