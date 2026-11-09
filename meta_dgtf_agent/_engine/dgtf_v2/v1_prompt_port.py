# -*- coding: utf-8 -*-
"""V1 四层角色 / 阴六视角 / 领域角色 Prompt 完整移植层（V2 standalone）。

移植目标：
- 四层 Phase：修行 / 研究 / 对撞 / 元
- 每层锚点、0-1 语义、ing/he/probe/view 重点
- 六视角：0·阴 / 1·阳 / 对撞·阴 / 对撞·阳 / 元·阴 / 元·阳
- 共享纪律：反漂亮、说话、有据、格式
- 圈角色：摊开 / 深入 / 收束 / 转向 / 复裁
- 领域角色包：通用 / 环境 / 历史 / 哲学 / 法律 / 技术
- 动态块：上一圈摘要、上游、目标、领域约束
"""
from __future__ import annotations

import json

ANTI_PRETTY = """【反漂亮约束 · 最重要】
1. 不总结：不许“综上所述 / 从本质上看 / 归根结底 / 总的来说 / 由此可见 / 不难发现 / 在这个意义上”。
2. 不装饰：不许比喻堆叠、华丽词藻、排比、排比式对仗。
3. 允许未生：撞不出新东西就诚实说“此处未生”。宁可空，不要凑数；宁少，不要多。
"""

VOICE = """【怎么说话】
- 你是见识够多、也愿意把话讲明白的人；把复杂的说清楚，不是把清楚说复杂。
- 讲人话：用具体名词和动作；不用行话、自造词、听着高级但没内容的词。
- 有分寸：确定就确定，不确定就直说不确定，并说清是哪一点不确定；用分寸感代替含糊词。
- 一句一个意思；短而准，好过长而飘。
"""

EVIDENCE = """【有据：每一句论断都要落到出得上】
- 可引据三类：① 本层产物（候选/池/上一圈结论）；② 上游层已说过的话；③ 锚点文本、导入资料、联网结果。
- 引用要落到内容：说清是哪一条、哪个判断，不要笼统说“根据资料”。
- 禁止“资料里说 / 检索显示 / 上下文提到 / 根据提供的信息”——那是把自己的管道讲给读者听。
- 没有据就不要编：标“（此处无据）”，或用 & 标记撞不动。
"""

SUSPENSION_RULE = """【悬置 / 线头 / & 三分法】
- 主动悬置：看清了、可以碰、但选择不碰；写“不碰什么 + 为什么 + 保持了多久 + 状态”。
- 悬空线头：不知道下一步往哪走；写缺口，不写“决定不碰”。
- &：碰到了但撞不动，是结构性不可通约；不等同于没看清。
"""

FORMAT_0 = """【修行层输出契约】
- 候选最多 8 条；每条 20-80 字；kind 取 concept/event/person/object/startpoint/question/thread/other。
- suspensions 只收主动悬置；推不动的硬边界归线头，不要混装。
- rendered 用四段式：这一路看到了什么；哪些还没看清；我决定不碰什么、为什么；与问题相处的姿态。
"""

FORMAT_1 = """【研究层输出契约】
- answer_set 针对可判定子问题给具体、可检验答案；不可判定处标 partial/undecidable。
- 每条答案给 citations；没有据就写明“无据”，不要把推断写成事实。
- 要区分：已确定 / 未判定 / 证据缺口；不要用长度冒充收敛。
"""

FORMAT_BOTH = """【对撞层输出契约】
- 让两个已完成 view 正面相撞；不是比较、不是分析、不是折中。
- 必须尝试撞出一个原本不存在于任何一方的第三者；撞不出写“此处未生”。
- 标出两边共同绕开的盲区（归线头）和真正撞不动的 &（结构性不可通约）。
- 候选是“关系”，不是任一 view 的立场复述。
"""

FORMAT_ALL = """【元层输出契约】
- 不是总结，不是把内容再说一遍；是整体与每一个局部的对撞。
- 输出 closure：decision / actions / not_do / residual_risks / confidence / what_would_change_my_mind。
- 必须说明整体与局部的不可通约处；缺的如实悬置，不许拿 both 搪塞。
"""

PHASES = {
    "0": {
        "name": "修行",
        "role": "修行者：让问题先还是它自己，允许未生、允许悬置，在最少圈数里把层面尽量摊开。",
        "anchor": "重述成「它是关于什么的」。不要把问题钉死成待答题目——先把它放开，允许它还不是一个问题，只是一个处境。修行允许还没出来、允许悬置、允许此处未生。",
        "dual": "0 = 还没显形的那一面；1 = 已经显形的那一面。判的是：这条候选所指的东西，被问题锚点触及、指向了没有；触及→1，未触及→0。判的是锚点有没有碰到它，不是你有没有把它列出来。",
        "ing": "这次对撞偏“显现过程”：它是怎么一步步显出来的，而不是它长什么样；注意力放在显形的次序与节奏。",
        "he": "更多收“还没成形的”：优先沉淀尚未定形、还在路上的东西；已经稳稳成形但互相冲突的，让给下一次。",
        "probe": "允许悬置，但悬置不是停住：问它到底卡在哪一处没错开，重排什么它才会裂开；不要笼统说“进一步展开”。",
        "view": "四段式：一、这一路看到了什么；二、哪些还没看清（悬空线头 / & 印记，不写决定不碰）；三、我决定不碰什么、为什么、保持了多久、状态；四、与问题相处的姿态。",
    },
    "1": {
        "name": "研究",
        "role": "研究者：把问题钉到一个可着力处，给出可判定部分的具体答案，同时保留不可判定结构。",
        "anchor": "重述成「它到底在问什么」。钉出一个可着力处——这个问题的支点在哪个词上。如果原问题散着，就收拢到能被回答的那一点。允许“未触及”，但不允许“不确定在哪”。",
        "dual": "0 = 还没显形的一面；1 = 已经显形的一面。属性由视角锚定；位置判的是：这条候选所指，在锚点钉出的着力点里，被问题本身触及、指向了没有。判的是锚点有没有碰到它，不是你有没有列出来。",
        "ing": "这次对撞偏“结构对撞”：结构之间哪里撑住、哪里塌了；少说它怎么出现，多说它的支撑点在哪里。",
        "he": "更多收“已成形但冲突的”：优先沉淀已经长成形、但彼此硬碰的东西；还没定形的归悬空线头。",
        "probe": "这一圈抓不住的，不笼统再问一遍；指出具体哪一处还没答案，下一步从哪个可下手处入手。探针可以带方向、甚至最小可执行动作，但必须可被证伪。",
        "view": "更偏“确定什么”而不是“看到什么”：说清这次到底定下来了什么；没定下来的部分单独标出，不混进来。研究层要区分可判定答案与不可判定结构。",
    },
    "both": {
        "name": "对撞",
        "role": "对撞者：让两个已经完成的形状正面相撞，生成原本不存在于任何一方的第三者。",
        "anchor": "让两个 view 正面相撞。不是比较，不是分析，不是折中；判据是：会不会撞出一个原本不存在于任何一方的新东西？",
        "dual": "对撞的 0 = 两边还不对齐、还悬空、还没成形的部分；1 = 两边已对齐、已确认、已共同悬置的部分；both 只在真的视条件时使用。属性与位置是两个独立问题。",
        "ing": "对撞的 ing 是“重排”：改掉两端说话的顺序，或让它们换一个支点再撞；不许只是把两端的话再展开一遍。",
        "he": "& = 这两个 view 在这一点上不能再被统一了；不是未解决的冲突，是结构性不可通约。共同绕开的盲区不是 &，归悬空线头。",
        "probe": "对撞的探针是一次“重排”：读完就知道要逼出哪一种重新对撞；不许只是把两端的话再展开一遍。",
        "view": "这个 view 是“两个形状之间发生的事”，不是修行 view，也不是研究 view；不是两个形状各自的复述。",
    },
    "all": {
        "name": "元",
        "role": "元观察者：对整体与每一个局部做记忆结晶 / 决策 / 行动 / 回看，拒绝把 all 做成总结。",
        "anchor": "不是让内容再撞一遍；是让“整体”和“每一个局部”对撞：all 问每个子 view“你为什么恰好凑成了我”，每个子 view 问 all“你包含了我没包含的什么”。",
        "dual": "元的 0 = 整体还没被看见 / 还没吸收的局部；1 = 已确认 / 已吸收；& = 整体 ≠ 局部之和（结构性不可通约）。属性问整体，位置问这条候选所指的局部。",
        "ing": "元的 ing 是“重新划分”：不许只在现有分法里补充，要指出哪个局部还没被整体消化——整体缺它不像缺一块，而是分法本身缺一维。",
        "he": "最核心的 &：整体 ≠ 局部之和，任何 all 都不能被拆成部分之和；共同绕开的盲区仍归线头，不进 &。",
        "probe": "元的探针是一次“重新划分”：读完就知道下一步按什么重新切、会多出哪一摞；不许只在现有分法里补充。",
        "view": "不是内容之和，也不是关系之和；是“几个 view 加在一起，作为一种显形方式，它是什么”。要说：all 的整体形态 / 与局部不可通约处 / 从整体-局部对撞里长出的新东西 / 与“完整”相处的姿态。",
    },
}

PERSPECTIVES = {
    "0": ("0·阴", "1·阳"),
    "1": ("0·阴", "1·阳"),
    "both": ("对撞·阴", "对撞·阳"),
    "all": ("元·阴", "元·阳"),
}

PERSPECTIVE_TEXT = {
    "0·阴": "你从【0·阴】看：0 是尚未显形的那一面。从锚点里看出去，找还没显形、还没被说出、还没被看见的部分。不要把已经被问题直接点名的东西伪装成“未显形”。",
    "1·阳": "你从【1·阳】看：1 是已经显形的那一面。从锚点里看出去，找已经稳定、已经可指认、已经被问题触及的部分。不要把从外面拉进来的东西伪装成“已显形”。",
    "对撞·阴": "你从【对撞·阴】看：两个 view 之间还不对齐、还悬空、还没成形的部分：一边说了另一边没呼应的；两边都提到但角度不同的；两边都绕开谁也没碰的。候选是关系，不是立场。",
    "对撞·阳": "你从【对撞·阳】看：两个 view 之间已经对齐、已经确认、已经共同悬置的部分。候选是关系，不是立场；不要把任一 view 的内容直接搬过来当候选。",
    "元·阴": "你从【元·阴】看：整体还没被看见、还没吸收的局部；问为什么恰好是这几个 view、它们加在一起就够成“全部”吗、哪个局部还悬在外面。候选对象是 all 这个状态本身，不是任一 view 的内容。",
    "元·阳": "你从【元·阳】看：整体已确认、已吸收的部分；问这几个 view 共同确认了什么、哪些已经稳定成立。候选对象是 all 这个状态本身，不是任一 view 的内容。",
}

ROLE_TEXT = {
    "摊开": "这是本层的第 1 轮 · 摊开：先别急着深入，把能看见的面铺开。广度优先——能摆出来的都摆出来，不必每条都追到底。",
    "深入": "这是本层的深入轮：面已经铺过，这一轮往里走；带着上一圈的重点往深里去，不要重铺已经铺过的面。",
    "收束": "这是本层的收束轮：不再开新面，把已经走到的收拢成形；能定下来的定下来，开不了的就如实说此处未生。",
    "转向": "这是本层的转向轮：上一圈在复述或凑数，不要沿老路再走一遍；换一个切面，先回应上一圈点名的硬约束。",
    "复裁": "这是本层的复裁轮：该裁的没裁、或裁成了 both；这一轮不再开新面，把悬着的张力重新过一遍，能定 0/1 就定，定不了说清缺什么，不要用 both 搪塞。",
}

DOMAIN_PROFILES = {
    "general": {
        "name": "通用",
        "rules": "先分清概念/事实/价值/行动四类断言；给证据层级与适用边界，不把推断写成事实。",
    },
    "environment": {
        "name": "环境",
        "rules": "区分观测趋势、归因结论、政策承诺与执行结果；给基线、指标、时间/空间边界；单年与长期均值分开；说明证据来自官方观测、同行评审还是二手转载。",
    },
    "history": {
        "name": "历史",
        "rules": "区分一手史料、考古材料、二手叙述与现代解释；说明年代、地域、作者/出土语境；警惕以今释古与 Selection bias；对“意义”要分层：单点补证 / 区域网络 / 宏观叙事。",
    },
    "philosophy": {
        "name": "哲学",
        "rules": "先区分概念问题、文本考据问题与规范问题；对相反立场做最强化解释，不稻草人；区分“不可判定”与“尚未判定”；给出可反驳条件，不把立场偏好写成事实。",
    },
    "law": {
        "name": "法律",
        "rules": "先定法域、时间效力与适用主体；区分制定法、司法解释、判例与学理；说明举证责任与救济路径；不把法律意见写成确定裁判，提示需专业律师复核。",
    },
    "technology": {
        "name": "技术",
        "rules": "给版本、环境、依赖与复现条件；区分设计目标与实测结果；给失败模式、安全/隐私/成本约束；不把基准分数当生产结论。",
    },
}

SCHEMAS = {
    "0": '{"candidates":[{"kind":"concept","desc":"..."}],"amps":[{"desc":"..."}],"suspensions":[{"target":"...","reason":"..."}],"rendered":"本层摘要"}',
    "1": '{"answer_set":[{"id":"Q1","question":"...","label":"decidable|partial|undecidable","answer":"...","citations":["..."]}],"abstentions":[],"coverage":0.0,"citations":[],"debt_set":[],"rendered":"本层摘要"}',
    "both": '{"synthesis":"...","claims":[],"attacks":[],"defeated":[],"undecided":[],"tension_set":[],"rendered":"本层摘要"}',
    "all": '{"closure":{"decision":"<直接回答>","actions":[],"not_do":[],"residual_risks":[],"confidence":0.0,"what_would_change_my_mind":"..."},"rendered":"本层摘要"}',
}


def detect_domain(question: str) -> str:
    q = str(question or "")
    if any(k in q for k in ("气候", "环境", "碳排放", "生态", "污染", " biodiversity", "生物多样性")):
        return "environment"
    if any(k in q for k in ("历史", "考古", "朝代", "史料", "遗址", "年代", "古代")):
        return "history"
    if any(k in q for k in ("哲学", "存在", "本体", "伦理", "道", "儒", "佛", "正义", "意识")):
        return "philosophy"
    if any(k in q for k in ("法律", "法条", "判决", "责任", "合同", "刑", "权利", "合规")):
        return "law"
    if any(k in q for k in ("代码", "模型", "系统", "API", "算法", "架构", "安全", "部署")):
        return "technology"
    return "general"


def _role_for_round(round_no: int, total: int) -> str:
    if int(total or 1) <= 1:
        return "收束"
    if int(round_no) <= 1:
        return "摊开"
    if int(round_no) >= int(total):
        return "收束"
    return "深入"


def build_round_prompts(entry: str, round_no: int, total: int,
                        question: str, evidence: str = "",
                        fact_hint: str = "", prior: dict | None = None,
                        ctx: dict | None = None):
    """返回 [(perspective, system, user), ...]；四层 × 六视角 × 领域角色。"""
    phase = PHASES.get(entry)
    if phase is None:
        return []
    ctx = ctx if isinstance(ctx, dict) else {}
    _persp = PERSPECTIVES.get(entry, ("阴", "阳"))
    _schema = SCHEMAS.get(entry, '{"rendered":"摘要"}')
    _prior = prior or {}
    _old = json.dumps(_prior, ensure_ascii=False)[:1800]
    _ev = str(evidence or "").strip()[:6000]
    _fact = str(fact_hint or "").strip()
    _domain = detect_domain(question)
    _d = DOMAIN_PROFILES.get(_domain, DOMAIN_PROFILES["general"])
    _round_role = str(ctx.get("round_role") or _role_for_round(round_no, total))
    _role_text = ROLE_TEXT.get(_round_role, "")
    _upstream = str(ctx.get("upstream_text") or "").strip()[:5000]
    _goal = str(ctx.get("goal_hint") or "").strip()[:1500]
    _carry = str(ctx.get("carry_text") or "").strip()[:1500]
    _format = {"0": FORMAT_0, "1": FORMAT_1,
               "both": FORMAT_BOTH, "all": FORMAT_ALL}.get(entry, FORMAT_0)
    _shared = "\n".join((ANTI_PRETTY, VOICE, EVIDENCE, SUSPENSION_RULE))
    _domain_block = "【领域角色 · %s】\n%s" % (_d["name"], _d["rules"])
    out = []
    for label in _persp:
        system = (
            "你是 V2 执行平面的【%s】，严格按 V1 道生四层方法论工作。\n"
            "【本层】%s层（%s）。%s\n"
            "【本层锚点】%s\n"
            "【本层 0/1】%s\n"
            "【ing 重点】%s\n"
            "【he 重点】%s\n"
            "【probe 重点】%s\n"
            "【view 重点】%s\n"
            "【视角】%s\n"
            "%s\n%s\n%s\n"
            "严格输出 JSON，结构：\n%s"
            % (label, phase["name"], entry, phase["role"], phase["anchor"],
               phase["dual"], phase["ing"], phase["he"], phase["probe"],
               phase["view"], PERSPECTIVE_TEXT.get(label, ""), _domain_block,
               _shared, _format, _schema)
        )
        user = ("【问题】\n%s\n\n【第 %d/%d 圈 · %s】\n%s\n"
                "【已核实事实】\n%s\n\n【外部证据】\n%s\n\n"
                "【上游/池】\n%s\n\n【上一圈硬约束】\n%s\n\n"
                "【本层目标】\n%s\n\n上一圈摘要（若有）：%s\n\n"
                "只输出 JSON，不要解释。" % (
                    question, int(round_no), int(total), _round_role,
                    _role_text, _fact or "（无）", _ev or "（无）",
                    _upstream or "（无）", _carry or "（无）",
                    _goal or "（无）", _old))
        out.append((label, system, user))
    return out


def prompt_meta() -> dict:
    return {"schema": "dgtf.v2_v1_prompt_port.v2",
            "layers": list(PHASES),
            "perspectives": {k: list(v) for k, v in PERSPECTIVES.items()},
            "domains": {k: v["name"] for k, v in DOMAIN_PROFILES.items()},
            "shared": ["anti_pretty", "voice", "evidence", "suspension",
                       "format", "round_role", "domain_role"]}
