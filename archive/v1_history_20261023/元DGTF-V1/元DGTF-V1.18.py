#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF · v1.5

在 v1.0 基础上加入五道"防造假"防线：

    [动作 1] 流程顺序强制 —— 五步分离，中间产物先落盘
    [动作 2] 反漂亮约束 —— 每个生成 prompt 里都带
    [动作 3] self-check —— 跑完一次后 LLM 回看自己
    [动作 4] 允许空 —— 取消数量硬约束
    [动作 5] quality_flags —— 可量化检查，如实记录

v1.5 对偶判断补成四相：
    msg 120 写的是'从阴看、从阳看、从属性看、从位置看'，
    v1.4 只做了后两个。v1.5 补上阴/阳两个视角。
    每个候选现在有四个落点：yin / yang / attribute / position。
    & 的出生地扩成两处：属性≠位置（本性与此刻错位）、
    阴≠阳（两端读它读出不同结果）。

v1.10 落实 msg 120 §八「输入的是形状，不是数据」+ 防截断（用户裁决：方案 B + 两层 + 自动续跑）：

    A1 数据倾倒：View 新增 shape_of()，是 view 作为输入的形状切片——
       锚点 + 候选描述（不带任何 tag）+ & + 线头 + 元反思。
       rendered 里那些 ing 全文、属性/位置/阴阳标记、质量线索、自省
       一律不再进任何 LLM 输入（§八 三条禁令 + 连产物都不是的自我评注）。

    A2 ing 拿不到被撞对象：View 新增 speech_of()，只给 ing 环节——
       锚点 + 它说的话（collision 全文）+ & + 线头。
       刻意不含候选清单（候选是"原始阴阳展开"，仍在禁令内）；
       msg 128 §五 第一步"让两端各自把话说完"终于做得到。

    防截断：reasoner 的 max_tokens 是 reasoning + content 的合计上限，
       而 reasoning 单独要吃 8000-11000 字。原 clamp 值 8000 会把 content
       直接掐死在半步（V1.9 实测 both/all 层 ing 只出 516 字，断在第5步）。
       探针：8000→finish_reason=length；20000/32000/64000→stop。
       改动：clamp 8000 → 32000；新增 _call_long()，被掐断时带着最后 1200 字
       续跑（最多 2 次）；仍被掐则 add_error 标注"本层是残篇"——
       不许让半截产物假装成完整结果（v1.2 立的规矩，这是第三次同一性质的 bug）。

v1.8 落实"质量如实回答 + 自省加整体评价 + 第 3/4 条"：

    1. 质量线索如实回答：_quality_check 的 flag 名偏机械（如
       too_many_amp_candidates(100%) 听着像"& 太多"，其实是判断塌缩成机械全反）。
       新增 _quality_verdict()，把 flags 翻译成一句诚实定性：
       "对偶判断塌缩（机械全反/全同）：& 候选 100% 是假象，不是真实错位"。

    2. 自省加两个维度：_self_check 原来只回看候选/&/ing 是否造假，
       现在追加"整体流程评价"和"view 评价"（flow_verdict / view_verdict）。

    3.（第 3 条）both/all 层的 no_amp_candidates 降级为结构预期：
       候选层 0 条 & 在这两层不是失败（& 出生地在 ing 第五步，不在候选层），
       只有当 ing 也没沉淀出 & 时才报 no_amp_at_all。

    4.（第 4 条）_he 的 & 准入按 msg 128 §八/§十 分清"共同盲区"与"不可通约"：
       & = 两端各自成立但结构性不可通约；两个 view 共同绕开的盲区归悬空线头。

v1.7 修两处与"诚实"直接相关的 bug（用户裁决顺序：先做这两条）：

    1. _dual_judge 的失败兜底。V1.6 实测研究层 4 次运行 2 次整层对偶判断静默失效：
       JSON 解析不到或 idx 对不上时直接 continue，候选属性/位置留默认值 0/0，
       系统照常输出、不报错、不重试——失败被伪装成结果（与 v1.2 修掉的 ing bug 同一性质）。
       v1.7 改动：命中率 <50% 降级重试一次；仍不足则记进 view.errors；
       一次都没命中则不再让整层伪装成"全 0"。新增 _extract_judgments() 容错
       （judgments 是 dict / idx 写成 index）。

    2. _parse_candidate_line 清洗。展开 prompt 里写了"描述（20-80字）"，
       模型会把它连同括号抄进候选文本（both 层实测 4 条候选带"（36字）"这类尾巴）。
       v1.7 改动：剥掉尾部"（N-M字）""(N-M字)"这类格式说明。

v1.6 落实四相配置文档里的三个待定项中的两个：

    待定 1（部分采纳）：研究层「属性」锚定到展开来源。
        修行层不动，属性仍由 LLM 判断；
        研究层的属性改由代码直接填：阴展开产出 → 0，阳展开产出 → 1。
        理由：msg 130 只给了"更多 0 候选 / 更多 1 候选"的语气偏置，没给判据；
        而单子层的阴阳展开本来就是按 0 / 1 分的（阴找还没显形的，阳找已显形的），
        所以"属性 = 它从哪一面被看出来"在单子层是同义反复，不是妥协。
        这样"本性"是事实，"此刻落点"才是判断，错位才是真错位。
        同时撤回研究层的阴/阳维度：V1.5 实测它退化成橡皮图章（0 层 8/8、
        1 层 13/13 全发散），属性既已锚定，再问"从阴看/从阳看"是同一件事的重复问。

    待定 3：both / all 层的锚点改为**透传**。
        msg 128 §九 写的是「问题（透传）」——对撞不脱离问题，
        问题一直是对撞的锚点。V1.5 之前对上游层多做了一次 LLM 重述，
        既不符合原意，也多花一次调用。现在 both / all 直接用原始问题，不重述。

    待定 2（all 层属性/位置会不会还塌缩）不做代码改动，靠本次运行实测。

v1.5 落实「对偶判断的四相」（msg 120）：
    从阴看、从阳看、从属性看、从位置看，四个维度。
    实测结果：阴/阳维度退化成橡皮图章（0 层 8/8、1 层 13/13、all 层 14/14 全发散）。
    结论：让 LLM 在同一通调用里对同一条候选做两次独立二值判断，
    只会得到机械全同或机械全反。

v1.4 落实「对偶判断的语义分层」：
    v1.3 的四层共用一句'本性偏向哪端 / 此刻落在哪端'，
    但 0/1 层、both 层、all 层的 0 和 1 说的不是同一件事。
    结果：判出来属性永远等于位置，& 候选 0 条，
    '属性与位置不一致的地方是 & 的出生地'这条根失效。
    v1.4 新增 _dual_judge_spec()，按层给出 0/1 定义与两个维度的问法，
    并要求两个维度独立作答。

v1.3 落实「方法唯一」：
    v1.2 的 both / all 层只做了一次 LLM 调用，且只写了阴视角，
    与 0 / 1 层的「阴阳双展开」不是同一个方法。
    v1.3 把 _expand_from_views() 补成阴+阳两次调用，
    并把 msg 128 / msg 132 定下的分层 0/1 语义写进 prompt。

v1.2 修一个致命的诚实性 bug：
    v1.1 的 _ing() 在 LLM 失败/空返回时 catch 掉异常并 return ""；
    下游 _he() 见到空串就按"此处未生"处理。
    于是**调用失败被系统性地伪装成了"未生"**。
    一个以诚实为立身之本的系统，最核心的一步在说谎。

v1.2 改动：
    1. LLM.call 空内容视为失败，耗尽重试后 raise，不再返回 ""
    2. View 增加 errors 字段，失败被记录并渲染出来
    3. _ing 失败后用 default_model 降级重试一次
    4. "（此处未生）"只保留给真正的"无候选"情形
    5. _he 的 meta 落进 View 并渲染（v1.1 算出来就丢了）
    6. reasoner max_tokens 下限 8000，timeout 180 -> 240

改动集中在：
    - ANTI_PRETTY 常量
    - View 增加 quality_flags / self_check 字段
    - 所有 prompt 顶部插入反漂亮约束
    - 展开 prompt 从"4-6条"改为"0-8条"
    - 新增 _self_check() 和 _quality_check()
    - save_result 打印质量线索
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openai

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

try:
    import jieba
    HAS_JIEBA = True
except ImportError:
    HAS_JIEBA = False


__version__ = "1.18"  # v1.17 三通道记忆 + 锚点喂形状 + 选留到条
                      # v1.17.1 上游池真正进入 both / all 的展开（msg 98）
                      # v1.18 探针强制目标软方向（修行软/研究硬/对撞混合）
                      #       + 未触及(位置=0主 + 锚点自评补) + 关键词底裤
                      #       + ignored_targets 主动悬置

logger = logging.getLogger("dgtf")


# ============================================================
# 常量
# ============================================================
KINDS = {
    "concept": "概念", "event": "事件", "person": "人", "object": "物品",
    "startpoint": "新起点", "question": "探针问题", "thread": "悬空线头",
    "meta": "元反思", "other": "其他",
}

AMP_TYPES = {
    "logical": "逻辑性", "ontological": "存在论",
    "structural": "结构性", "axiological": "价值性", "pseudo": "伪合",
}

_STOPWORDS = set(
    "的了是在和与或及之于以及为此则就也都还但而所以因为如果那么这那这些那些"
    "一种一个进行已经可以通过我们你们他们它们什么怎么如何为何哪些这个那个哪个"
)


_ENTRIES = ("0", "1", "both", "all")


@dataclass(frozen=True)
class Phase:
    """一套完整配置（docs/DGTF四相配置.md §七）。

    一套 = 一个 DGTF 从锚点到 view 的完整语气配置。
    方法只有一个，但每层的 0/1 指的不是同一件事（msg 132 §七），
    所以每个环节的问法必须分开定。
    """
    name: str
    anchor: str        # 锚点重述的语气指令
    expand_order: str  # yin_first | yang_first
    dual_spec: str     # 本层 0/1 的定义 + 属性/位置的问法
    ing_focus: str     # ing 的侧重
    he_focus: str      # & 的侧重
    probe_focus: str   # 探针回归的侧重（v1.16）
    view_focus: str    # view 生成的侧重
    # v1.18 探针强制目标软方向（第 7 条分享第一笔哲学债）：
    #   soft  修行：未触及只作背景，措辞"可参考，允许完全忽略"
    #   hard  研究：未触及作约束，措辞"至少涉及其中一项"
    #   mixed 对撞：来自修行侧的软化、来自研究侧的硬化
    target_hardness: str = "soft"


PHASE_PRACTICE = Phase(
    name="修行",
    anchor=(
        "重述成「它是关于什么的」。\n"
        "不要把问题钉死成一个待答的题目——先把它放开，让它还是它自己。\n"
        "允许它还不是一个问题，只是一个处境。\n"
        "修行允许还没出来、允许悬置、允许此处未生。"
    ),
    expand_order="yin_first",
    dual_spec=(
        "【本层 0/1 的含义】\n"
        "0 = 还没显形的那一面；1 = 已经显形的那一面。这是问题内部的两端。\n"
        "【属性】已由展开来源确定，不用你判、也别猜：\n"
        "  阴视角展开出来的 → 0（还没显形），阳视角展开出来的 → 1（已显形）。\n"
        "【位置】唯一要你判断的维度。判的是：在锚点这句话里，这条候选所指的东西，\n"
        "  被问题本身触及、指向了没有。\n"
        "  锚点字面里已提到它、或直接指向它 → 1；\n"
        "  锚点里没有它、是你从问题外面拉进来的 → 0。（0/1/both）\n"
        "【重要 · 两条独立的线】\n"
        "- 属性问「本性」，位置问「锚点是否已触及它」，两者没有固定关系。\n"
        "- 判的是「锚点有没有碰到它」，不是「你有没有把它列出来」。\n"
        "  被列出来是候选的宿命，不是显形的证据。\n"
        "- 属性与位置一致是常态，不一致才是 &。\n"
        "  一致例：还没显形的东西，锚点也没提它 → 0×0，不是 &。\n"
        "  错位例：本性还没显形的东西，锚点却已经指向了它 → 0×1，是 &。\n"
        "  例：锚点问「能不能真正做前端设计」，候选「前端设计含 RTL/验证/综合」\n"
        "      → 锚点直接指向 → 位置 1；候选「责任归属决定授权」→ 锚点没提责任 → 位置 0。\n"
        "both 只在真的看不出偏向时才用；不要把两端都填 both，那是逃避判断。"
    ),
    ing_focus=(
        "这次对撞更偏「显现过程」：它是怎么一步步显出来的，\n"
        "而不是它长什么样。注意力放在显形的次序与节奏上。"
    ),
    he_focus=(
        "更多收「还没成形的」。\n"
        "本次沉淀优先选那些尚未定形、还在路上的东西；\n"
        "已经稳稳成形但互相冲突的，让给下一次。"
    ),
    probe_focus=(
        "修行允许还没出来、允许悬置（msg 130 §三）。\n"
        "但悬置不是停在那儿不动——这一圈没显形的，要问它还欠一个什么形状才肯出来。\n"
        "所以探针直接从具体的偏转点问进去：它到底卡在哪一处没错开，"
        "重排什么它才会裂开。\n"
        "不要急着把没闭合的东西收成一道待答的题；不许笼统地说「进一步展开」。\n"
        "一条合格的探针：读完就知道下一步要朝哪一边推、会松开什么。"
    ),
    view_focus=(
        "这个 view 是「一个事物被让它先静下来之后的显形」（msg 130 §三）。\n"
        "更偏「看到什么」，而不是「确定什么」。\n"
        "结论可以是开放的——它停在哪里，就说到哪里。"
    ),
)

PHASE_RESEARCH = Phase(
    name="研究",
    anchor=(
        "重述成「它到底在问什么」。\n"
        "要钉出一个可着力处——这个问题的支点在哪个词上。\n"
        "如果原问题散着，就把它收拢到能被回答的那一点。\n"
        "研究要求有所确定、有所指向；允许「未触及」，\n"
        "但不允许「不确定在哪」。"
    ),
    expand_order="yang_first",
    dual_spec=(
        "【本层 0/1 的含义】\n"
        "0 = 还没显形的那一面；1 = 已经显形的那一面。这是问题内部的两端。\n"
        "【属性】已由代码锚定：阴展开 → 0，阳展开 → 1。这是事实，别去推它。\n"
        "【位置】唯一要你判断的维度。判的是：在锚点钉出的那个着力点里，\n"
        "  这条候选所指的东西，被问题本身触及、指向了没有。\n"
        "  锚点字面里已提到/指向它 → 1；锚点里没有、是你从外面拉进来的 → 0。\n"
        "  （0/1/both）\n"
        "【重要】\n"
        "- 判的是「锚点有没有碰到它」，不是「你有没有把它列出来」。\n"
        "- 位置与属性（来源）没有固定关系：\n"
        "  从阴展开出来的（属性=0），锚点可能已指向它（1）也可能还没（0）；\n"
        "  从阳展开出来的（属性=1），锚点可能已指向它（1）也可能只是你展开的（0）。\n"
        "  不一致的地方才是 &。\n"
        "「偏向 1」只用于位置判不出的时候，别因此把位置全填 1。\n"
        "both 只在真的看不出偏向时才用。"
    ),
    ing_focus=(
        "这次对撞更偏「结构对撞」：结构之间哪里撑住、哪里塌了。\n"
        "少说它是怎么出现的，多说它的支撑点在哪里。"
    ),
    he_focus=(
        "更多收「已成形但冲突的」。\n"
        "本次沉淀优先选那些已经长成形、但彼此硬碰的东西；\n"
        "还没定形的，归到悬空线头。"
    ),
    probe_focus=(
        "研究要求有所确定、有所指向（msg 130 §四）。\n"
        "这一圈抓不住的，不该被笼统地再问一遍——"
        "要指出具体是哪一处还没答案，以及下一步该从哪个可下手的地方入手。\n"
        "探针可以带方向，甚至可以带一个最小可执行的动作，但必须可被证伪。\n"
        "一条合格的探针：读完就知道下一步要做什么、会显形什么。"
    ),
    view_focus=(
        "这个 view 是「一个事物被抓住之后，它四周的显形」（msg 130 §四）。\n"
        "更偏「确定什么」，而不是「看到什么」。\n"
        "要说清这次到底定下来了什么；没定下来的部分单独标出，不混进来。"
    ),
    target_hardness="hard",
)

PHASE_DUEL = Phase(
    name="对撞",
    anchor="透传（不重写）",
    expand_order="yin_first",
    dual_spec=(
        "【本层 0/1 的含义】（msg 128 §二）\n"
        "0 = 两个 view 之间还不对齐、还悬空、还没成形的部分；\n"
        "1 = 两个 view 之间已经对齐、已经确定、已经成形的部分；\n"
        "both = 两个 view 在这一点上各自成立，但不可通约。\n"
        "【属性】已由展开来源确定，不用你判：\n"
        "  阴视角（没对上/张力）→ 0，阳视角（已对上/共鸣）→ 1。\n"
        "  真的各自成立、不可通约的情况，放到位置里用 both 表达。\n"
        "【位置】问这条关系此刻的落点。此刻 = 两个 view 都说完话之后的这个当下。\n"
        "  在这个当下，这一点被对上了、被摆明了（1），还是仍然悬着、没人对上（0）？\n"
        "  （0/1/both）\n"
        "【重要 · 两个独立的问题】\n"
        "- 「张力/共鸣」与「已对齐/未对齐」不是同义词，别照抄。\n"
        "  本性的张力（属性=0），此刻可能已被两个 view 摆明对峙（位置=1）；\n"
        "  本性的共鸣（属性=1），此刻可能还没有人对上（位置=0）。\n"
        "- 属性与位置一致是常态，不一致才是 &。\n"
        "both 只在真的看不出偏向时才用。"
    ),
    ing_focus=(
        "让两个 view 正面相撞。不是比较，不是分析，不是折中。\n"
        "它的 0/1 不是问题本身的 0/1，是两个 view 之间的 0/1。\n"
        "判据（msg 128 §十）：会不会撞出一个原本不存在于任何一方的第三者？\n"
        "撞不出就诚实说「此处未生」——折中不是合法产出，未生是。"
    ),
    he_focus=(
        "& = 「这两个 view 在这一点上不能再被统一了」。\n"
        "不是未解决的冲突，是结构性的不可通约。\n"
        "两个 view 共同绕开的盲区不是 &，归悬空线头。"
    ),
    probe_focus=(
        "对撞要撞出一个原本不在任何一方里的第三者（msg 128 §十）。\n"
        "探针在这里是一次「重排」——改掉两端说话的顺序、或让它们换一个支点再撞。\n"
        "不许只是把两端的话再展开一遍，那不是对撞。\n"
        "一条合格的探针：读完就知道它要逼出哪一种重新对撞。"
    ),
    view_focus=(
        "这个 view 是「两个形状之间发生的事」（msg 128 §九）。\n"
        "不是修行 view，也不是研究 view——是两个形状相撞这件事本身。"
    ),
    target_hardness="mixed",
)

PHASE_META = Phase(
    name="元",
    anchor="透传（不重写）",
    expand_order="yang_first",
    dual_spec=(
        "【本层 0/1 的含义】（msg 132 §三）\n"
        "【属性】已由展开来源确定，不用你判：\n"
        "  阴视角（整体没被看见 / 没被收进去）→ 0，\n"
        "  阳视角（已确认 / 已吸收）→ 1。\n"
        "【位置】问这条候选所指的那个局部：\n"
        "  0 = 这个局部还没被 all 吸收进去；1 = 已经被吸收进去。\n"
        "【此刻】此刻 = 「全部都已经在了」这个状态本身。\n"
        "【重要】\n"
        "- 属性问的是「整体」，位置问的是「这条候选那个局部」——对象不同，\n"
        "  答案没有固定关系，别让它们互相迁就。\n"
        "- 一致例：整体已确认（1），某个局部也已被吸收（1）→ 1×1，不是 &。\n"
        "  错位例：整体已确认（1），但这条候选的某个局部没被收进去（0）→ 1×0，是 &。"
    ),
    ing_focus=(
        "不是让内容再撞一遍。是让「整体」和「每一个局部」对撞（msg 132 §四）：\n"
        "all 去问每个子 view「你为什么恰好凑成了我？」；\n"
        "每个子 view 去问 all「你包含了我没包含的什么？」\n"
        "msg 120 §十四：它的 ing 是「对三者本身再做一次」。"
    ),
    he_focus=(
        "最核心的 &：「整体 ≠ 局部之和」——\n"
        "任何 all 都不能被拆成它的部分之和，这是结构性的。\n"
        "共同绕开的盲区仍归悬空线头，不进 &。"
    ),
    probe_focus=(
        "元的 & 是「整体 ≠ 局部之和」（msg 132 §六）。\n"
        "探针是一次「重新划分」：不许只在现有的分法里补充，"
        "要指出哪个局部还没被整体消化——整体缺它不像缺了一块，"
        "而是整体本身的分法就缺了一维。\n"
        "一条合格的探针：读完就知道下一步要按什么重新切、会多出哪一摞。"
    ),
    view_focus=(
        "这个 view 不是内容之和，也不是关系之和（msg 132 §七）。\n"
        "是「几个 view 加在一起，作为一种显形方式，它是什么」。\n"
        "要说：all 作为整体的形态 / all 与局部不可通约处 /\n"
        "从整体·局部对撞里长出的新东西 / 一个新的姿态（与「完整」相处的方式）。"
    ),
)

PHASES = {
    "0": PHASE_PRACTICE,
    "1": PHASE_RESEARCH,
    "both": PHASE_DUEL,
    "all": PHASE_META,
}

# [动作 2] 反漂亮约束 —— 所有生成 prompt 都要带
ANTI_PRETTY = """
【反漂亮约束 · 最重要】
1. 不总结：不许用"综上所述"、"从本质上看"、"归根结底"、"总的来说"、
   "由此可见"、"不难发现"、"在这个意义上"。
2. 不装饰：不许比喻堆叠、不许华丽词藻、不许排比、不许排比式对仗。
3. 允许未生：如果这次撞不出新东西，就诚实说"此处未生"。
   宁可空，也不要凑数。宁少，也不要多。
"""


# 用于 quality_flags 的套话黑名单
_BOILERPLATE = (
    "综上所述", "从本质上看", "归根结底", "总的来说",
    "由此可见", "不难发现", "在这个意义上", "总而言之",
)

# v1.18 探针强制目标的软/硬措辞（第 7 条分享第一笔哲学债）。
#   软化 = 只作背景，允许完全忽略（修行）
#   硬化 = 作约束，至少涉及一项（研究）
SOFT_TARGET = "这些方面尚未触及，**可参考**，允许完全忽略——继续你的悬置。"
HARD_TARGET = "这些方面尚未触及，**至少涉及其中一项**。"


def _tokenize(text: str) -> List[str]:
    if not text:
        return []
    text = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9]", "", str(text))
    if not text:
        return []
    if HAS_JIEBA:
        return [t for t in jieba.cut(text) if len(t) >= 2 and t not in _STOPWORDS]
    return [text[i:i+2] for i in range(len(text) - 1)]


def _kw(text: str, top_n: int = 8) -> set:
    toks = _tokenize(text)
    if not toks:
        return set()
    from collections import Counter
    return {k for k, _ in Counter(toks).most_common(top_n * 2)}


def _similar(a: str, b: str, threshold: float = 0.75) -> bool:
    a = (a or "").strip()
    b = (b or "").strip()
    if not a or not b:
        return False
    if a == b:
        return True
    if min(len(a), len(b)) <= 8:
        return a in b or b in a
    ka, kb = _kw(a), _kw(b)
    if not ka or not kb:
        return a == b
    return len(ka & kb) / max(len(ka), len(kb)) >= threshold


# ============================================================
# 数据结构
# ============================================================
@dataclass
class Candidate:
    """候选 = 属性 + 位置。"""
    desc: str
    kind: str = "concept"

    attribute: str = "0"
    position: str = "0"

    # v1.5 四相：从阴看、从阳看
    yin: str = "0"
    yang: str = "0"

    # v1.6：候选是从哪一批展开里长出来的（"阴" / "阳"）
    source: str = ""
    # v1.6：属性是否由来源锚定（而非 LLM 判断）
    attribute_anchored: bool = False

    why_attribute: str = ""
    why_position: str = ""

    @property
    def is_amp_candidate(self) -> bool:
        # & 的出生地有两处：本性与此刻错位，或两端读它读出不同结果
        return (self.attribute != self.position
                or self.yin != self.yang)

    @property
    def amp_kind(self) -> str:
        if self.attribute != self.position and self.yin != self.yang:
            return "both"
        if self.attribute != self.position:
            return "attr_pos"
        if self.yin != self.yang:
            return "yin_yang"
        return ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["is_amp_candidate"] = self.is_amp_candidate
        return d


@dataclass
class Amp:
    desc: str
    type: str = "ontological"
    source: str = ""


@dataclass
class Thread:
    desc: str
    kind: str = "thread"


@dataclass
class Probe:
    """v1.16 · 探针（msg 122 §十一 探针回归的产物）。

    三个字段都不多余：
      question      自问本身
      link          它怎么把探索带回原始问题（"归问"）
                    ——没有 link 的探针是自言自语，不是回归
      expected_gain 它自己估计能推进多少
                    ——低于阈值就是"推不动"，允许为空让机制诚实
    """
    question: str
    link: str = ""
    expected_gain: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class View:
    """一次 DGTF 运行的全部形状。"""
    entry: str
    anchor: str = ""
    candidates: List[dict] = field(default_factory=list)
    collision: str = ""
    amps: List[dict] = field(default_factory=list)
    threads: List[dict] = field(default_factory=list)
    probes: List[dict] = field(default_factory=list)  # v1.16 探针回归
    meta: List[str] = field(default_factory=list)
    # v1.18 探针强制目标的"未触及"：本层判出的、还没被锚点触及的方面。
    # 每项 {"desc": "...", "source": "judge"|"anchor"}——
    #   judge  主来源：_dual_judge 判 position==0 的候选（V1.14 按锚点字面判）
    #   anchor 补充：_re_anchor 对 0/1 层 LLM 自评的 untouched
    untouched: List[dict] = field(default_factory=list)
    # v1.18 探针阶段 LLM 声明的"主动不碰"：把遗漏升级为判断。
    # 每项 {"target": "...", "reason": "..."}
    ignored_targets: List[dict] = field(default_factory=list)
    rendered: str = ""
    # v1.11 第六环节「view 生成」（msg 130 §五 表格末行）
    manifest: str = ""

    # [动作 3+5] 质量线索
    quality_flags: List[str] = field(default_factory=list)
    # v1.8：把 quality_flags 翻译成一句诚实定性
    quality_verdict: str = ""
    self_check: dict = field(default_factory=dict)

    # v1.2：失败必须留下痕迹，不许假装"未生"
    errors: List[str] = field(default_factory=list)

    # ---------- v1.9：view 的两种读法 ----------
    # msg 120 §七：view = 一次运行的全部形状，其他产物是它的显化路径。
    # msg 120 §八：输入的是"形状"，不是"数据"。三不输入——
    #             原始阴阳展开 / 原始对偶判断 / 原始 ing 全文。
    #
    # 所以 view 对外有两种读法：
    #   rendered = 给人看的终态（含过程全文，内部读法）
    #   shape    = 给 LLM 的输入（去掉过程标记与过程全文，外部读法）
    # 「质量线索 / 质量评价 / 自省 / 失败记录」连产物都不是，是过程的自我评注，
    # 一律不进任何 LLM 输入。

    @staticmethod
    def shape_of(v: "View") -> str:
        """view 作为输入的形状切片：锚点 + 候选描述 + & + 线头 + 元反思。

        候选只留描述本身，不带属性/位置/阴阳标记——那些是过程数据。
        ing 全文不在这里（§八 第三条）。
        """
        lines = [f"【view｜entry={v.entry}】", f"锚点：{v.anchor}"]
        if v.manifest:
            lines.append(f"它显形为：{v.manifest}")
        if v.candidates:
            lines.append("候选：")
            for c in v.candidates:
                lines.append(f"  - {c.get('desc', '')}")
        if v.amps:
            lines.append("& 印记：")
            for a in v.amps:
                lines.append(
                    f"  - [{AMP_TYPES.get(a.get('type', ''), '?')}] "
                    f"{a.get('desc', '')}")
        if v.threads:
            lines.append("悬空线头：")
            for t in v.threads:
                lines.append(f"  - {t.get('desc', '')}")
        if v.probes:
            lines.append("还没带走的自问：")
            for p in v.probes:
                lines.append(
                    f"  - {p.get('question', '')}"
                    f"（回来：{p.get('link', '')}）")
        if v.meta:
            lines.append("元反思：")
            for m in v.meta:
                lines.append(f"  - {m}")
        if v.untouched:
            lines.append("尚未触及的方面：")
            for u in v.untouched:
                lines.append(f"  - {u.get('desc', '')}")
        if v.ignored_targets:
            lines.append("主动悬置（判断过、决定不碰）：")
            for ig in v.ignored_targets:
                lines.append(f"  - {ig.get('target', '')}（{ig.get('reason', '')}）")
        return "\n".join(lines)

    @staticmethod
    def speech_of(v: "View") -> str:
        """view 作为「一端要说的话」交给 ing（msg 128 §五 第一步）。

        ing 要让两端各自把话说完，话说的是各自的 collision，不是候选清单。
        候选清单是「原始阴阳展开」，仍在 §八 禁令内。
        """
        lines = [f"【view｜entry={v.entry}】", f"锚点：{v.anchor}"]
        if v.collision:
            lines.append(f"它说的话：\n{v.collision}")
        if v.amps:
            lines.append("& 印记：")
            for a in v.amps:
                lines.append(
                    f"  - [{AMP_TYPES.get(a.get('type', ''), '?')}] "
                    f"{a.get('desc', '')}")
        if v.threads:
            lines.append("悬空线头：")
            for t in v.threads:
                lines.append(f"  - {t.get('desc', '')}")
        if v.meta:
            lines.append("元反思：")
            for m in v.meta:
                lines.append(f"  - {m}")
        return "\n".join(lines)

    def add_error(self, where: str, e: Exception):
        self.errors.append(f"{where} 失败：{type(e).__name__}: {e}")
        return self

    def to_dict(self) -> dict:
        return asdict(self)


# ============================================================
# v1.17 三通道记忆
# ============================================================
CHANNELS = ("content", "context", "self")

_LAYER_LABEL = {"0": "修行", "1": "研究", "both": "对撞", "all": "元"}
_CHANNEL_LABEL = {"content": "内容", "context": "背景", "self": "自我"}


class MemoryChannel:
    """记忆的三条「回来」通道（msg 116 §九 / msg 78 / msg 86 §五）。

    **留 / 回 是两件事**：写入由 `keep` 管（本性全留、自由可覆盖），
    读取由这里管（当下选择）。这就是 msg 126 说的
    「留下什么由层级决定，怎么回来由你决定」。

    | 通道    | 回到哪里           | 作用                     |
    |---------|--------------------|--------------------------|
    | content | 对应层的池         | 影响下次生成的内容       |
    | context | 对撞 / 元的上下文  | 影响观感，**不改问题**   |
    | self    | 元 DGTF 的"我是谁" | 影响整个语气与姿态       |

    msg 116 §十：**历史只在被选择回来时参与。**
    三条通道都是「选了才存在」——没有历史时它们天然为空，
    这正是 msg 116 §四「第一层永远是此刻」的自动实现，不需要额外保护。
    """

    @staticmethod
    def check(ch: str) -> str:
        if ch not in CHANNELS:
            raise ValueError(
                f"未知通道 {ch!r}。三通道只有 {', '.join(CHANNELS)}")
        return ch

    # ---------- 背景：留下"观感" ----------
    @staticmethod
    def context_of(results: dict, pools: dict, cfg: dict) -> str:
        """背景 = 上游走过的路的形状。

        原文定位：背景进的是「对撞 / 元 的上下文」，所以**只有 both / all
        层有背景**；0 / 1 层的输入是问题本身，它们不需要背景。

        它是**背景不是要求**：注入时明确写「不要把它当成要回答的东西」，
        否则就违反了「影响观感，不改问题」。
        """
        limit = int(cfg.get("shape_items", 6))
        chars = int(cfg.get("shape_chars", 900))
        out = []
        for k in ("0", "1", "both"):
            v = results.get(k)
            if v is None:
                continue
            tag = _LAYER_LABEL.get(k, k)
            if v.manifest and v.manifest != "（此处未生）":
                out.append(f"[{tag}层走过]：{v.manifest[:chars]}")
            p = pools.get(k)
            if p and (p.amps or p.threads):
                bits = [f"  & {a.get('desc', '')}" for a in p.amps[-limit:]]
                bits += [f"  ... {t.get('desc', '')}"
                         for t in p.threads[-limit:]]
                out.append(f"[{tag}层的沉淀]\n" + "\n".join(bits))
        return "\n\n".join(out)

    # ---------- 自我：留下"我是谁" ----------
    @staticmethod
    def accumulate_self(prev, entry: str, view, cfg: dict):
        """把这一层的显形累积进「上一次我是谁」（msg 78）。

        用户定案：**纯形状累积，不过 LLM。**
        累积的是 `view.manifest`——它就是这一层"是谁"的形状。
        不让 LLM 重述，是因为重述等于让系统对自己下判断。

        `prev` 内部一律是**块列表**，不是拼好的字符串。
        因为 `view.manifest` 本身是多行的：若先拼成字符串再按 `\\n` 切，
        标签行和正文行会混成一个"块"，`keep` 就变成了按行截而不是按层截，
        第一层的 `[层]` 标签会被切掉。** Tag 必须跟它自己那一块的正文一起走。**

        `self_layers` 是纯工程上限（防止无限增长），不是机制。
        """
        prev = list(prev or [])
        if not view.manifest or view.manifest == "（此处未生）":
            return prev
        chars = int(cfg.get("shape_chars", 900))
        keep = int(cfg.get("self_layers", 4))
        prev.append(f"[{_LAYER_LABEL.get(entry, entry)}层] {view.manifest[:chars]}")
        return prev[-keep:]

    @staticmethod
    def self_text_of(blocks) -> str:
        """把自我通道的块列表渲染成给下一层看的形状。

        只是渲染，不改内容——这也是"纯形状累积，不过 LLM"的另一半：
        连拼接都不重新组织语言。"""
        blocks = [b for b in (blocks or []) if str(b).strip()]
        return "\n\n".join(str(b).strip() for b in blocks)


@dataclass
class Pool:
    amps: List[dict] = field(default_factory=list)
    threads: List[dict] = field(default_factory=list)
    probes: List[dict] = field(default_factory=list)  # v1.16
    meta: List[str] = field(default_factory=list)
    # v1.18 主动悬置：探针阶段 LLM 声明"这一层主动不碰"的目标。
    # 和线头（没走完）不同——这是"判断过、决定不碰"，不是"没碰到"。
    ignored: List[dict] = field(default_factory=list)

    def merge(self, amps, threads, meta, probes=None, ignored=None):
        # v1.16 第 4 个参数：探针入池（msg 2 L38「产物、&、线头、探针入池」）。
        # 探针和 & / 线头不是同一件事：& 是撞不动的，线头是没走完的，
        # 探针是这一圈带不走、但下一圈还能被拾起来的那句自问。
        # v1.18 第 5 个参数：主动悬置入池（第 7 条分享「ignored_targets 应被池记录」）。
        # 三者同时留在池里，下一圈各自从不同的位置回来。
        for a in amps:
            if not any(_similar(a.get("desc", ""), x.get("desc", ""), 0.9)
                       for x in self.amps):
                self.amps.append(a)
        for t in threads:
            if not any(_similar(t.get("desc", ""), x.get("desc", ""), 0.9)
                       for x in self.threads):
                self.threads.append(t)
        for p in (probes or []):
            q = str(p.get("question", "")).strip()
            if q and not any(_similar(q, x.get("question", ""), 0.9)
                             for x in self.probes):
                self.probes.append(p)
        for m in meta:
            if m and m not in self.meta:
                self.meta.append(m)
        for ig in (ignored or []):
            t = str(ig.get("target", "")).strip()
            if t and not any(_similar(t, x.get("target", ""), 0.9)
                             for x in self.ignored):
                self.ignored.append(ig)

    def to_dict(self) -> dict:
        return {"amps": self.amps, "threads": self.threads,
                "probes": self.probes, "meta": self.meta,
                "ignored": self.ignored}


@dataclass
class Input:
    question: Optional[str] = None
    upstream_views: List[View] = field(default_factory=list)
    upstream_pools: List[Pool] = field(default_factory=list)
    # v1.6：both / all 的锚点用原始问题透传，所以上游层也要带着原始问题走。
    # 不能复用 question —— 那会让 is_base 为真，把展开路由到 _expand_from_question。
    root_question: Optional[str] = None
    # v1.16：上一圈没能带走的自问（探针回归的另一半）。
    # 它不是答案，是此刻处境里还悬着的那个角度（msg 116 §五 位置侧来源）。
    seed_probes: List[dict] = field(default_factory=list)
    # v1.17 背景通道：只有 both / all 层有。它是观感，不是要求——
    # 不改锚点，也不作为候选的来源。
    context: str = ""
    # v1.17 自我通道：元 DGTF 的"我是谁"。由 MetaDGTF 注入，
    # 子 DGTF 只读，不自己去攒。
    self_memory: str = ""
    # v1.18 关键词底裤：原始问题的核心词，防止螺旋忘掉问题在问什么。
    # 由 MetaDGTF 抽一次，所有层共用（第 7 条分享的 _extract_key_terms）。
    key_terms: List[str] = field(default_factory=list)
    # v1.18 上游层的"未触及"：与 upstream_views 平行，供 both / all
    # 按来源分软硬（对撞层：0 侧软化、1 侧硬化）。
    upstream_untouched: List[List[dict]] = field(default_factory=list)


    @property
    def is_base(self) -> bool:
        return self.question is not None


# ============================================================
# LLM
# ============================================================
class LLM:
    def __init__(self, config: dict):
        api_cfg = config["api"]
        key = (os.getenv("DGTF_API_KEY") or os.getenv("OPENAI_API_KEY")
               or api_cfg.get("key") or "").strip()
        if not key:
            raise RuntimeError("未找到 API Key。请设置 DGTF_API_KEY。")
        self.client = openai.OpenAI(
            api_key=key,
            base_url=api_cfg.get("base_url", "https://api.deepseek.com/v1"),
            timeout=api_cfg.get("timeout", 240),
        )
        self.default_model = api_cfg.get("default_model", "deepseek-chat")
        self.reasoner_model = api_cfg.get("reasoner_model", "deepseek-reasoner")
        self.max_retries = int(api_cfg.get("max_retries", 3))
        self.backoff = float(api_cfg.get("retry_backoff", 1.8))
        self.total_calls = 0
        self.total_tokens = 0

        # v1.10：上一次调用的 finish_reason / 是否被长度掐断。
        # 调用方必须在 call() 之后立刻读，下一次 call 会覆盖。
        self.last_finish: Optional[str] = None
        self.last_truncated: bool = False

    @staticmethod
    def _is_reasoner(name: str) -> bool:
        n = (name or "").lower()
        return "reasoner" in n or "-r1" in n or "reasoning" in n

    def call(self, system, user, temperature=0.6, max_tokens=3000,
             json_mode=False, model=None):
        model = model or self.default_model
        is_r = self._is_reasoner(model)
        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
        }
        if not is_r:
            kwargs["temperature"] = temperature
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
        if json_mode:
            system += "\n\n【重要】只输出一个合法 JSON 对象。"
            if is_r:
                system += "\n【再次强调】必须能被 json.loads 直接解析。"
            kwargs["messages"][0]["content"] = system
        if is_r:
            # v1.10：reasoner 的 max_tokens 是 reasoning + content 的合计上限，
            # 而 reasoning 单独就要吃 8000-11000 字。原来的 8000 会把 content
            # 直接掐死在半步——实测 both/all 层 ing 只出 516 字。
            # 探针数据：8000→length；20000/32000/64000→stop。
            # 提到 32000 后 completion_tokens 反而更少（被掐那次是白算的）。
            kwargs["max_tokens"] = max(max_tokens, 32000)

        self.last_finish = None
        self.last_truncated = False
        last_err = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.client.chat.completions.create(**kwargs)
                ch = resp.choices[0]
                usage = getattr(resp, "usage", None)
                if usage:
                    self.total_tokens += getattr(usage, "total_tokens", 0) or 0
                self.total_calls += 1
                # v1.10：finish_reason == length 意味着 output 没写完。
                # 对 reasoner 尤其常见——max_tokens 是 reasoning+content 的合计，
                # reasoning 单独能吃掉 8000-11000 字。
                self.last_finish = getattr(ch, "finish_reason", None)
                self.last_truncated = (self.last_finish == "length")
                if self.last_truncated:
                    logger.warning("输出被长度掐断(finish_reason=length)")
                content = ch.message.content or ""
                if content.strip():
                    return content
                # v1.2：空内容 = 失败。绝不静默返回 ""，
                # 否则下游会把"调用失败"读成"此处未生"。
                last_err = last_err or RuntimeError("LLM 返回空内容")
                logger.warning("返回空内容(%d/%d)", attempt, self.max_retries)
                if attempt < self.max_retries:
                    time.sleep(self.backoff ** attempt)
                    continue
            except Exception as e:
                last_err = e
                logger.warning("调用失败(%d/%d): %s", attempt, self.max_retries, e)
                if attempt < self.max_retries:
                    time.sleep(self.backoff ** attempt)
        raise RuntimeError(
            f"LLM 连续 {self.max_retries} 次失败: {last_err}")

    @staticmethod
    def parse_json(raw: str) -> Optional[dict]:
        if not raw:
            return None
        raw = raw.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
        s, e = raw.find("{"), raw.rfind("}")
        if s != -1 and e > s:
            chunk = raw[s:e+1]
            try:
                return json.loads(chunk)
            except json.JSONDecodeError:
                try:
                    fixed = re.sub(r",\s*([}\]])", r"\1", chunk)
                    return json.loads(fixed)
                except Exception:
                    return None
        return None


# ============================================================
# DGTF 核心
# ============================================================
class DGTF:
    def __init__(self, entry: str, llm: LLM, config: dict,
                 phase: Optional["Phase"] = None):
        assert entry in ("0", "1", "both", "all")
        self.entry = entry
        self.llm = llm
        self.config = config
        # v1.11：整套为单位。缺省取同名套；用户可把任意一套套到 0/1 上跑，
        # both / all 不接受换套（元的 0/1 依赖它的对象，换套会失去自洽）。
        self.phase = phase or PHASES[entry]
        self.verbose = config["output"].get("verbose", True)
        self.show_dual = config["output"].get("show_dual_judge", True)
        self.do_self_check = config["output"].get("self_check", True)
        # v1.17 三通道：这次运行时，历史从哪几条路回来。
        # 由当下决定（msg 126 第三层），不是配置写死的本性。
        mcfg = config.get("memory", {})
        self.channels = tuple(
            MemoryChannel.check(c)
            for c in mcfg.get("channels", CHANNELS))
        self.use_content = "content" in self.channels
        self.use_context = "context" in self.channels
        self.use_self = "self" in self.channels
        self.self_memory = ""

    def vp(self, *args):
        if self.verbose:
            print(*args)

    # ---------- v1.17 三通道 ----------
    def _self_block(self) -> str:
        """自我通道注入块（msg 78：「记忆成为系统的身体」）。

        挂在 system prompt 尾部，作用于**语气与姿态**，不是内容。
        未选该通道、或还没有历史时返回空串——这时不该有任何残留。

        ⚠️ 我的判断（可推翻）：msg 78 说「影响**整个**语气与姿态」，
        所以我挂进了全部 13 处 system prompt。若只想作用于生成类环节，
        去掉「对偶判断」与「自我回看」两处即可。
        """
        if not self.use_self or not self.self_memory:
            return ""
        return (
            "\n【你上一次是谁】（这是记忆，不是要求，也不要模仿它的腔调）\n"
            f"{self.self_memory}\n"
        )

    def _pool_shape(self, pool: "Pool", label: str = "") -> str:
        """池的**形状**（msg 119 §八：输入的是形状，不是数据）。

        v1.17 B 项：`_re_anchor` 原来喂的是 `&3 线头2` 这种计数——
        那是数据不是形状。这里改成把 desc 原样喂进去。
        """
        cfg = self.config.get("memory", {})
        limit = int(cfg.get("shape_items", 6))
        bits = [f"  & {a.get('desc', '')}" for a in pool.amps[-limit:]]
        bits += [f"  ... {t.get('desc', '')}" for t in pool.threads[-limit:]]
        bits += [f"  ? {p.get('question', '')}" for p in pool.probes[-limit:]]
        bits += [f"  ⏸ {ig.get('target', '')}" for ig in pool.ignored[-limit:]]
        body = "\n".join(bits)
        return f"{label}\n{body}" if body else f"{label}\n（空）"

    # ---------- v1.10：防截断 ----------
    def _call_long(self, system, user, temperature, max_tokens,
                   model=None, max_cont: int = 2) -> Tuple[str, bool]:
        """调用 LLM；若被长度掐断，带着已写的部分续跑。

        返回 (全文, 最终是否仍被截断)。仍被截断时调用方必须记 error——
        不能让半截产物假装是完整结果（v1.2 立的规矩）。
        """
        text = self.llm.call(system, user, temperature, max_tokens,
                             model=model)
        n = 0
        while self.llm.last_truncated and n < max_cont:
            n += 1
            tail = text[-1200:]
            self.vp(f"   ⚠️ 输出被长度掐断，续跑第 {n}/{max_cont} 次")
            cont_system = system + (
                "\n\n【续写】上一次输出因为长度限制被掐断。"
                "现在从它的断点处继续往下写。\n"
                "不要重述已经写过的部分，不要道歉，不要加开场白，\n"
                "不要写'继续'这类标题，直接从断点那句话接下去。"
            )
            cont_user = (
                f"{user}\n\n"
                f"【已经写到这里（最后一段）】\n…\n{tail}\n\n"
                "【从这里继续】把没走完的步骤接着走完。"
            )
            try:
                more = self.llm.call(cont_system, cont_user, temperature,
                                     max_tokens, model=model)
            except Exception as e:
                logger.warning("续跑失败: %s", e)
                break
            if not more.strip():
                break
            text = text + more
        return text, self.llm.last_truncated

    # ---------- 主入口 ----------
    def run(self, inp: Input, pool: Pool) -> View:
        # v1.17 自我通道：""我是谁""由元 DGTF 攒好递进来，子 DGTF 只读不写。
        # 这条通道没被选时，即使上游攒了也不收——同一个阅门，三条通道一致。
        if self.use_self and inp.self_memory:
            self.self_memory = inp.self_memory
        view = View(entry=self.entry)

        # [动作 1] 五步强制分离。
        # 每一步的产物先写入 view，下一步再读 view 的字段。

        # ─── 第 1 步：锚点重述 ───
        view.anchor, anchor_untouched = self._re_anchor(inp, pool)
        tag = "透传" if (self.entry in ("both", "all")
                        and inp.root_question) else "重述"
        self.vp(f"\n🪞 [锚点·{tag}] {view.anchor}")

        # v1.18：锚点自评的"未触及"先记下（补充来源），
        # 第 3 步对偶判断出的位置=0（主来源）再来合并。
        for u in anchor_untouched:
            view.untouched.append({"desc": u, "source": "anchor"})

        # ─── 第 2 步：阴阳展开 ───
        candidates = self._expand(inp, pool, view.anchor)
        self.vp(f"   📋 展开候选 {len(candidates)} 条")
        if not candidates:
            self.vp("   ⚠️ 本次未展开出候选——这不是失败，是此处未生")

        # ─── 第 3 步：对偶判断 ───
        candidates = self._dual_judge(candidates, inp, view.anchor, view)
        view.candidates = [c.to_dict() for c in candidates]
        amp_cands = [c for c in candidates if c.is_amp_candidate]
        self.vp(f"   🔮 & 候选 {len(amp_cands)} 条（属性≠位置）")

        # v1.18：位置=0 的候选 = 锚点"未触及"的方面（主来源，V1.14 按锚点字面判）。
        # 与第 1 步锚点自评的 untouched 合并去重，写进 view.untouched。
        for c in candidates:
            if c.position == "0" and c.desc.strip():
                if not any(_similar(c.desc, x.get("desc", ""), 0.85)
                           for x in view.untouched):
                    view.untouched.append({"desc": c.desc, "source": "judge"})

        # ─── 第 4 步：ing 对撞 ───
        try:
            view.collision = self._ing(candidates, inp, view.anchor, view)
            self.vp(f"   🔥 ing 输出 {len(view.collision)} 字")
        except Exception as e:
            # v1.2：ing 整体失败 → 记录，collision 留空串而不是"未生"
            view.add_error("ing", e)
            view.collision = ""
            self.vp(f"   ✗ ing 失败：{e}")

        # ─── 第 5 步：& 沉淀 ───
        try:
            amps, threads, meta = self._he(
                view.collision, amp_cands, pool)
        except Exception as e:
            view.add_error("&", e)
            amps, threads, meta = [], [], []
        view.amps = amps
        view.threads = threads
        view.meta = meta

        # ─── 第 6 步：探针回归 ───
        # v1.16：六法之一（msg 122 §十一 / msg 130 §一）。
        # 从这里生出来的探针既进 view（它是这一圈的形状），也进池（下一圈的种子）。
        try:
            view.probes = self._phase_probe(view, inp, pool)
            if view.probes:
                self.vp(f"   🌱 探针回归 {len(view.probes)} 个自问")
            else:
                self.vp("   🌱 探针回归：此处无自问可回归（允许空）")
        except Exception as e:
            # v1.2 同款原则：失败必须留痕，不许假装"回归了"
            view.add_error("探针回归", e)
            view.probes = []
            self.vp(f"   ✗ 探针回归失败：{e}")

        # [动作 5] 可量化检查（在 self-check 之前）
        view.quality_flags = self._quality_check(view, pool)
        view.quality_verdict = self._quality_verdict(view.quality_flags)
        if view.quality_flags:
            self.vp(f"   ⚑ 质量线索：{', '.join(view.quality_flags)}")
            self.vp(f"   ⚖ 质量评价：{view.quality_verdict}")

        # ─── 第 6 步：view 生成 ───
        # v1.11：放在 self-check 之前——自省要评价 view，view 得先存在。
        view.manifest = self._manifest(view, inp)
        if view.manifest:
            self.vp(f"   🌕 view 显形 {len(view.manifest)} 字")

        # [动作 3] self-check（LLM 回看）
        if self.do_self_check:
            view.self_check = self._self_check(view)
            if view.self_check.get("notes"):
                self.vp(f"   🔍 self-check: {view.self_check['notes']}")

        # ─── 显化 ───
        view.rendered = self._render(view, inp)

        # [动作 4] 回流到池（允许空）
        pool.merge(amps, threads, meta, view.probes, view.ignored_targets)

        return view

    # ---------- 锚点重述 ----------
    def _re_anchor(self, inp: Input, pool: Pool):
        """返回 (anchor_str, untouched_list)。

        v1.18：0 / 1 层在重述锚点时，顺手让 LLM 自评"还有哪些方面没被触及"——
        这是"未触及"的**补充**来源（第 7 条分享 `_re_anchor_question` 的 untouched，
        用户定 1C：主来源是位置=0，这里是补充）。
        both / all 仍透传，不产生 untouched（它们的锚点就是原始问题本身）。
        """
        # v1.6 待定 3：both / all 的锚点是「问题透传」，不是重述。
        # msg 128 §九：对撞不脱离问题，问题一直是对撞的锚点。
        # msg 132 §五：all 的内容是「全部都已经在了」，不额外改写。
        # 所以这两层不做 LLM 重述，直接把原始问题传下去（省一次调用，也更合原意）。
        if self.entry in ("both", "all") and inp.root_question:
            return inp.root_question.strip(), []

        # v1.17 B：原来这里喂的是 `&3 线头2` 这种计数——那是数据不是形状。
        # msg 119 §八 明写「输入的是形状，不是数据」，改成把 desc 原样喂进去。
        chars = int(self.config.get("memory", {}).get("shape_chars", 900))
        if inp.is_base:
            base = inp.question
            ctx = "（第一层）"
        else:
            base = "\n\n".join(
                View.shape_of(v)[:chars] for v in inp.upstream_views)
            shapes = [
                self._pool_shape(p, f"【上游池 {i}】")
                for i, p in enumerate(inp.upstream_pools, 1)]
            ctx = "\n\n".join(shapes) or "（无上游池）"
        if pool.amps or pool.threads or pool.probes:
            ctx += "\n\n" + self._pool_shape(pool, "【本层池】")

        # v1.11：锚点语气按套来（msg 130 §五）。
        system = (
            "你是【锚点重述者】。\n"
            "把输入重述成当下要处理的那个问题/处境。\n"
            "不改变本质，只让它成为'此刻的问题'。\n"
            f"{self.phase.anchor}\n"
            "同时，列出这个问题里**还没被触及、还没被展开**的方面（0-4 条）。\n"
            "严格 JSON：\n"
            '{"anchor":"≤80字一句话","untouched":["≤30字的方面"]}\n'
            + ANTI_PRETTY
            + self._self_block()
        )
        user = f"【输入】\n{base}\n\n【上下文】\n{ctx}"
        try:
            raw = self.llm.call(system, user, 0.3, 400, json_mode=True)
            data = self.llm.parse_json(raw) or {}
            anchor = str(data.get("anchor", "")).strip()
            untouched = [str(x).strip()[:60]
                         for x in data.get("untouched", [])
                         if str(x).strip()]
            if not anchor:
                anchor = raw.strip().split("\n")[0][:120]
            return anchor, untouched
        except Exception:
            return base[:120], []

    # ---------- 阴阳展开 ----------
    def _expand(self, inp: Input, pool: Pool, anchor: str) -> List[Candidate]:
        seeds = inp.seed_probes or []
        if inp.is_base:
            return self._expand_from_question(
                inp.question, pool, anchor, seeds)
        # v1.17.1：`upstream_pools` 在这里被真正消费（msg 98「三个 view + 三池」）。
        return self._expand_from_views(
            inp.upstream_views, pool, anchor, seeds, inp.context,
            inp.upstream_pools)

    @staticmethod
    def _seed_text(seeds) -> str:
        """上一圈没能带走的自问 —— 探针回归的另一半。

        探针在这里是**位置侧**的输入（msg 116 §五）：
        位置侧来自"当前处境的显形角度"。上一圈悬着的那句自问，
        就是此刻处境里最具体的一个角度。它不是新的候选，是展开的角度。
        """
        if not seeds:
            return "（无）"
        return "\n".join(
            f"  - {p.get('question','')}（回来：{p.get('link','')}"
            f"｜增益{p.get('expected_gain','?')}）"
            for p in seeds[:8])

    def _expand_from_question(self, question, pool, anchor,
                              seeds=()) -> List[Candidate]:
        # v1.11：顺序由套决定，不再按 entry 硬写（msg 130 §三/§四）。
        prompt_pair = (
            [("阴", self._yin_prompt()), ("阳", self._yang_prompt())]
            if self.phase.expand_order == "yin_first"
            else [("阳", self._yang_prompt()), ("阴", self._yin_prompt())]
        )
        order = prompt_pair

        pool_text = self._pool_text(pool)
        seed_text = self._seed_text(seeds)
        seen = []
        out: List[Candidate] = []

        for label, prompt in order:
            self.vp(f"\n💧 [{label}视角]")
            user = (
                f"【原始问题】\n{question}\n\n"
                f"【锚点重述】\n{anchor}\n\n"
                f"【上一圈没带走的自问】\n{seed_text}\n\n"
                f"【池】\n{pool_text}"
            )
            try:
                raw = self.llm.call(prompt, user, 0.9, 1500)
            except Exception as e:
                logger.warning("展开失败: %s", e)
                continue
            self.vp(f"   {raw[:200]}")
            for line in raw.splitlines():
                c = self._parse_candidate_line(line)
                if not c:
                    continue
                if any(_similar(c.desc, s, 0.85) for s in seen):
                    continue
                seen.append(c.desc)
                c.source = label
                out.append(c)
        return out

    def _expand_from_views(self, views, pool, anchor,
                           seeds=(), context="",
                           upstream_pools=()) -> List[Candidate]:
        # v1.3：阴阳双展开。both / all 层与 0 / 1 层用同一个方法。
        # 顺序按"先让哪一端说话"：
        #   both 从 0 侧起 —— 未对齐处是张力所在，也是 & 的出生地
        #   all  从 1 侧起 —— "全部都已经在"是既成，先确认成的，再看没收进去的
        # v1.9 A1：输入的是形状，不是数据（msg 120 §八）。
        # 原来这里喂的是 v.rendered —— 里面是整篇 ing 全文 + 带「属性0×位置0」
        # 标记的候选清单 + 质量线索 + 自省，三条禁令全占。
        views_text = "\n\n".join(
            View.shape_of(v) for v in views
        )
        pool_text = self._pool_text(pool)
        seed_text = self._seed_text(seeds)
        ctx_block = (
            "\n\n【背景】（这是来路，不是要求：它只影响你怎么看，"
            "不要把它当成要展开的东西）\n" + context
        ) if (self.use_context and context) else ""
        # v1.17.1 上游的**池**要进来（msg 98 反复四次的原话）：
        #    both 输入 = practice_view + research_view + 修行池 + 研究池
        #    all  输入 = 三个 view + 三池
        #    「输入：上游的 view + 上游的池。不是原始过程。」
        # 之前 `Input.upstream_pools` 是空转字段——传进来没有消费点，
        # 于是 both / all 只读到上游 view，读不到上游池。这里是它的落点。
        #
        # 走**内容**通道的阅门：content 没选 → 这一整块不给（msg 116 §十）。
        # 喂的是形状不是数据（`_pool_shape`，msg 119 §八），desc 原样进。
        # 每层单独标注：msg 94「通道清晰。从哪一层回来，就从哪一层的池回来。」
        #
        # ⚠️ 我的判断（可推翻）：只喂给**阴阳展开**这一步，不喂 ing / & / view。
        # msg 98 写的是「层的输入」，而这一层第一个真正读输入的地方就是展开；
        # 往后面几步铺开会让同一份历史在五步里出现五次。
        up_block = ""
        if self.use_content and upstream_pools:
            bits = []
            for i, p in enumerate(upstream_pools):
                v = views[i] if i < len(views) else None
                ent = getattr(v, "entry", "") if v is not None else ""
                tag = _LAYER_LABEL.get(ent, f"上游{i+1}")
                bits.append(self._pool_shape(p, f"[{tag}层的沉淀]"))
            up_block = ("\n\n【上游层的池】（这些是上游各自留下的东西"
                        "，是本层的输入）\n" + "\n\n".join(bits))

        # v1.11：顺序由套决定；prompt 仍按 entry 取（both/all 各自的对象不同）。
        pair = ((self._both_yin_prompt(), self._both_yang_prompt())
                if self.entry == "both"
                else (self._all_yin_prompt(), self._all_yang_prompt()))
        order = ([("阴", pair[0]), ("阳", pair[1])]
                 if self.phase.expand_order == "yin_first"
                 else [("阳", pair[1]), ("阴", pair[0])])

        seen: List[str] = []
        out: List[Candidate] = []
        for label, prompt in order:
            self.vp(f"\n💧 [{label}视角]")
            user = (
                f"【原始问题】\n{anchor}\n\n"
                f"【上一圈没带走的自问】\n{seed_text}\n\n"
                f"{views_text}"
                f"{up_block}"
                f"{ctx_block}\n\n【池】\n{pool_text}"
            )
            try:
                raw = self.llm.call(prompt, user, 0.9, 1500)
            except Exception as e:
                logger.warning("展开失败(%s): %s", label, e)
                continue
            self.vp(f"   {raw[:200]}")
            for line in raw.splitlines():
                c = self._parse_candidate_line(line)
                if not c:
                    continue
                if any(_similar(c.desc, s, 0.85) for s in seen):
                    continue
                seen.append(c.desc)
                c.source = label
                out.append(c)
        return out

    def _yin_prompt(self) -> str:
        # [动作 4] 取消数量硬约束
        return (
            "你处于【0 · 阴视角】。\n"
            "0 是尚未显形的那一面。\n"
            "从锚点里看出去，找出还没显形的部分。\n"
            "输出 0-8 条。如果没有值得显形的候选，就只输出一行：'（无）'\n"
            "每行格式：- [kind] 描述（20-80字）\n"
            "kind: concept/event/person/object/startpoint/question/thread/other\n"
            "不要解释，不要标题。\n"
            + ANTI_PRETTY
            + self._self_block()
        )

    def _yang_prompt(self) -> str:
        return (
            "你处于【1 · 阳视角】。\n"
            "1 是已经显形的那一面。\n"
            "从锚点里看出去，找出已经显形的部分。\n"
            "输出 0-8 条。如果没有值得显形的候选，就只输出一行：'（无）'\n"
            "每行格式：- [kind] 描述（20-80字）\n"
            "kind: concept/event/person/object/startpoint/question/thread/other\n"
            "不要解释，不要标题。\n"
            + ANTI_PRETTY
            + self._self_block()
        )

    # ---------- v1.3：both / all 的分层阴阳 prompt ----------
    def _both_yin_prompt(self) -> str:
        """对撞 · 阴 · 0 侧：两个 view 之间还不对齐的部分。"""
        return (
            "你处于【对撞 · 阴视角】。\n"
            "两个 view 已经给出。\n"
            "这里的 0 是：两个 view 之间还不对齐、还悬空、还没成形的部分。\n"
            "阴视角看这些：\n"
            "  - 一边说了，另一边没有呼应的\n"
            "  - 两边都提到，但角度不同、对不上的\n"
            "  - 两边都绕开、谁也没碰的\n"
            "候选是'关系'，不是'立场'。\n"
            "不要把任一 view 的内容直接搬过来当候选。\n"
            "输出 0-8 条。如果没有值得显形的候选，就只输出一行：'（无）'\n"
            "每行格式：- [kind] 描述（20-80字）\n"
            "kind: concept/event/person/object/startpoint/question/thread/other\n"
            "不要解释，不要标题。\n"
            + ANTI_PRETTY
            + self._self_block()
        )

    def _both_yang_prompt(self) -> str:
        """对撞 · 阳 · 1 侧：两个 view 之间已经对齐的部分。"""
        return (
            "你处于【对撞 · 阳视角】。\n"
            "两个 view 已经给出。\n"
            "这里的 1 是：两个 view 之间已经对齐、已经确定、已经成形的部分。\n"
            "阳视角看这些：\n"
            "  - 两边明确对齐的\n"
            "  - 两边共同确认的\n"
            "  - 两边共同悬置的（一起不碰，也算一种确定）\n"
            "候选是'关系'，不是'立场'。\n"
            "不要把任一 view 的内容直接搬过来当候选。\n"
            "输出 0-8 条。如果没有值得显形的候选，就只输出一行：'（无）'\n"
            "每行格式：- [kind] 描述（20-80字）\n"
            "kind: concept/event/person/object/startpoint/question/thread/other\n"
            "不要解释，不要标题。\n"
            + ANTI_PRETTY
            + self._self_block()
        )

    def _all_yang_prompt(self) -> str:
        """元 · 阳 · 1 侧：all 已被确认 / 局部已被吸收。"""
        return (
            "你处于【元 · 阳视角】。\n"
            "多个 view 已经给出，它们加在一起代表'全部'。\n"
            "这里的 1 是：all 作为整体已经被看见、已经被确认的部分，\n"
            "以及 all 里已经被吸收进去的局部。\n"
            "阳视角看这些：\n"
            "  - 这几个 view 共同确认了什么\n"
            "  - 其中已经稳定成立、不再晃动的部分\n"
            "  - '全部都已经在'这件事本身，落在哪里是确定的\n"
            "候选的对象是 all 这个状态本身，不是任何一个 view 的内容。\n"
            "输出 0-8 条。如果没有值得显形的候选，就只输出一行：'（无）'\n"
            "每行格式：- [kind] 描述（20-80字）\n"
            "kind: concept/event/person/object/startpoint/question/thread/other\n"
            "不要解释，不要标题。\n"
            + ANTI_PRETTY
            + self._self_block()
        )

    def _all_yin_prompt(self) -> str:
        """元 · 阴 · 0 侧：all 还没被看见 / 局部还没被吸收。"""
        return (
            "你处于【元 · 阴视角】。\n"
            "多个 view 已经给出，它们加在一起代表'全部'。\n"
            "这里的 0 是：all 作为整体还没被看见的部分，\n"
            "以及 all 里还没被吸收进去的局部。\n"
            "阴视角看这些：\n"
            "  - 为什么恰好是这几个 view，而不是别的\n"
            "  - 它们加在一起就够成'全部'吗，缺了什么\n"
            "  - 哪个局部还悬在外面，没被整体收进去\n"
            "候选的对象是 all 这个状态本身，不是任何一个 view 的内容。\n"
            "输出 0-8 条。如果没有值得显形的候选，就只输出一行：'（无）'\n"
            "每行格式：- [kind] 描述（20-80字）\n"
            "kind: concept/event/person/object/startpoint/question/thread/other\n"
            "不要解释，不要标题。\n"
            + ANTI_PRETTY
            + self._self_block()
        )

    def _pool_text(self, pool: Pool) -> str:
        # v1.17 内容通道：没选这一条，历史就不参与这一次。
        # msg 116 §十「历史只在被选择回来时参与」。
        if not self.use_content:
            return "（内容通道未开：本次不读历史）"
        lines = []
        if pool.amps:
            lines.append("& 印记：")
            for a in pool.amps[-8:]:
                lines.append(f"  - {a.get('desc','')}")
        if pool.threads:
            lines.append("悬空线头：")
            for t in pool.threads[-8:]:
                lines.append(f"  - {t.get('desc','')}")
        if pool.probes:
            lines.append("还没带走的自问：")
            for p in pool.probes[-8:]:
                lines.append(
                    f"  - {p.get('question','')}（回来：{p.get('link','')}）")
        if pool.ignored:
            lines.append("主动悬置（判断过、决定不碰）：")
            for ig in pool.ignored[-8:]:
                lines.append(
                    f"  - {ig.get('target','')}（{ig.get('reason','')}）")
        return "\n".join(lines) or "（空）"

    @staticmethod
    def _parse_candidate_line(line: str) -> Optional[Candidate]:
        line = line.strip()
        if line in ("（无）", "(无)", "无"):
            return None
        m = re.match(r"^[-•·]\s*(?:\[(\w+)\]\s*)?(.+)$", line)
        if not m:
            return None
        kind = (m.group(1) or "concept").lower()
        if kind not in KINDS:
            kind = "concept"
        desc = m.group(2).strip()
        # v1.7：剥掉模型误抄的格式说明尾巴（prompt 里写了"描述（20-80字）"，
        # 模型会把它连同括号一起抄进候选文本），如"（20-80字）""(4-6字)"。
        desc = re.sub(r"[（(]\s*\d+\s*[-–—~至到]\s*\d+\s*字\s*[)）]\s*$", "", desc)
        desc = re.sub(r"[（(]\s*\d+\s*字\s*[)）]\s*$", "", desc)
        desc = re.sub(r"[。；;]+$", "", desc).strip()
        if not desc or len(desc) < 5 or len(desc) > 200:
            return None
        if desc.count("?") > 2 or desc.count("...") > 1:
            return None
        return Candidate(desc=desc, kind=kind)

    # ---------- 对偶判断 ----------
    # ---------- v1.4：对偶判断的分层语义 ----------
    def _dual_judge_spec(self) -> str:
        """本层 0/1 的定义与两个维度的问法（v1.11：整套为单位）。

        msg 132 §七：对象逐层变大，方法始终一样，但每层的 0/1 指的不是
        同一件事——所以这段语义必须由套来给，不能四层共用一句糊的话。
        """
        return self.phase.dual_spec

    def _judge_context(self, inp: Input, anchor: str) -> str:
        """对偶判断者看到的处境。

        v1.6：both / all 的锚点改成透传后，它只是原始问题，不再含上游 view 的摘要；
        但判断者必须知道候选是从什么里长出来的，否则它只能对着候选字面猜。
        所以这里把上游 view 摘要补回来——**截断、不经过 LLM**，
        透传省掉的是「重述那一次调用」，不是「上下文」。
        """
        if inp.is_base:
            return f"{anchor}\n\n【原始问题】\n{inp.question}"
        parts = [f"【问题（透传）】\n{anchor}"]
        for v in inp.upstream_views:
            # v1.9 A1：这里原来截断取的是 rendered 前 400 字，
            # 实际取到的是 ing 全文的开头 + 候选清单，正好是 §八 禁止进来的过程数据。
            # 换成形状切片：判断者要的是"候选从什么里长出来"，不是原始过程。
            parts.append(
                f"【view-{v.entry} 形状】\n{View.shape_of(v)[:1200]}")
        if self.use_context and inp.context:
            # 「影响观感，不改问题」——所以必须写明这不是要回答的东西，
            # 也不许它污染锚点（背景永远不进 anchor）。
            parts.append(
                "【背景】（这是来路，不是要求：它只影响你怎么看，"
                "不要把它当成要回答或要判断的东西）\n"
                f"{inp.context}")
        return "\n\n".join(parts)

    @staticmethod
    def _extract_judgments(data: dict) -> dict:
        """从解析出的 JSON 里提取 {idx: judgment}。

        容错两种常见跑偏：judgments 是 dict（有的模型直接给 {1:{...}}）、
        idx 写成 index。idx 本身按 prompt 要求从 1 起；
        真遇到 0-based 时命中率会偏低，交由 _dual_judge 的降级重试兜住。
        """
        jmap: Dict[int, dict] = {}
        raw_js = data.get("judgments", [])
        if isinstance(raw_js, dict):
            # 有的模型给 {idx: judgment} 而不是 [judgment]
            for k, v in raw_js.items():
                if not isinstance(v, dict):
                    continue
                try:
                    idx = int(k)
                except (ValueError, TypeError):
                    continue
                jmap[idx] = v
            return jmap
        if not isinstance(raw_js, list):
            return jmap
        for j in raw_js:
            if not isinstance(j, dict):
                continue
            idx = j.get("idx", j.get("index", 0))
            try:
                idx = int(idx)
            except (ValueError, TypeError):
                continue
            jmap[idx] = j
        return jmap

    def _dual_judge(self, candidates, inp, anchor,
                    view: Optional[View] = None) -> List[Candidate]:
        if not candidates:
            return []
        cand_text = "\n".join(
            f"{i+1}. [{c.kind}] {c.desc}" for i, c in enumerate(candidates))
        # v1.6 待定 1：研究层属性锚定来源，只让 LLM 判位置；
        # 其余层仍是四相（阴 / 阳 / 属性 / 位置）。
        anchored = True  # v1.13：四层属性都锚定到来源（msg 120 §六）
        if anchored:
            schema = ('{"judgments":[{"idx":1,"position":"0|1|both",'
                      '"why_position":"≤30字"}]}')
            how = (
                "本层【属性】已由这条候选是从哪一面被看出来而确定，你不用判、也别猜。\n"
                "你只判【位置】这一维。\n"
            )
        else:
            schema = ('{"judgments":[{"idx":1,"yin":"0|1|both",'
                      '"yang":"0|1|both","attribute":"0|1|both",'
                      '"position":"0|1|both","why_attribute":"≤30字",'
                      '"why_position":"≤30字"}]}')
            how = (
                "四个维度**独立作答**：从阴看、从阳看、属性、位置，\n"
                "不要回看前一个答案去迁就后一个。\n"
                "不一致是常态，不是错误——不一致处正是 & 的出生地。\n"
            )
        system = (
            "你是【对偶判断者】。\n"
            + self._dual_judge_spec() + how +
            "both 只在真的看不出偏向时才用；\n"
            "不要为了省事把两端都填 both，那是逃避判断。\n"
            "严格 JSON：\n" + schema
            + self._self_block()
        )
        user = (f"【处境】\n{self._judge_context(inp, anchor)}"
                f"\n\n【候选列表】\n{cand_text}")

        # v1.7：对偶判断的失败兜底。JSON 解析不到 / idx 对不上 = 判断没跑出来，
        # 绝不能静默留默认值"0/0"——那是把失败伪装成结果（v1.2 同一原则）。
        # 命中率 <50% 先降级重试一次；仍不足则记进 errors，让下游知道哪些是默认值。
        n = len(candidates)
        jmap: Dict[int, dict] = {}
        hit = 0
        try:
            raw = self.llm.call(system, user, 0.3, 3000, json_mode=True)
            jmap = self._extract_judgments(self.llm.parse_json(raw) or {})
            hit = sum(1 for i in range(1, n + 1) if i in jmap)
        except Exception as e:
            logger.warning("对偶判断失败: %s", e)

        if hit < n * 0.5:
            logger.warning("对偶判断命中 %d/%d，降级重试", hit, n)
            try:
                raw2 = self.llm.call(system, user, 0.3, 3000, json_mode=True)
                jmap2 = self._extract_judgments(self.llm.parse_json(raw2) or {})
                hit2 = sum(1 for i in range(1, n + 1) if i in jmap2)
                if hit2 > hit:
                    jmap, hit = jmap2, hit2
            except Exception as e:
                logger.warning("对偶判断重试失败: %s", e)

        if hit < n and view is not None:
            view.add_error(
                "对偶判断",
                f"只命中 {hit}/{n} 条，其余 {n - hit} 条保留默认值 0/0，"
                f"不是真实判断结果")
        if hit == 0:
            # 一次都没判出来，直接返回，别让整层伪装成"全 0"
            return candidates

        for i, c in enumerate(candidates, 1):
            j = jmap.get(i)
            if not j:
                continue
            p = str(j.get("position", "0")).lower()
            c.position = p if p in ("0", "1", "both") else "0"
            c.why_position = str(j.get("why_position", ""))[:200]
            if anchored:
                # 属性 = 展开来源（事实），yin/yang 不问、不填
                c.attribute = "1" if c.source == "阳" else "0"
                c.attribute_anchored = True
                c.why_attribute = f"来源：{c.source or '?'}展开"
            else:
                a = str(j.get("attribute", "0")).lower()
                y = str(j.get("yin", a)).lower()
                g = str(j.get("yang", p)).lower()
                c.attribute = a if a in ("0", "1", "both") else "0"
                c.yin = y if y in ("0", "1", "both") else c.attribute
                c.yang = g if g in ("0", "1", "both") else c.position
                c.why_attribute = str(j.get("why_attribute", ""))[:200]
            if self.show_dual:
                self.vp(f"   [{i}] {c.desc[:50]}")
                if anchored:
                    self.vp(f"       属性={c.attribute}◈（{c.why_attribute}，非判断）")
                else:
                    self.vp(f"       阴={c.yin} 阳={c.yang}"
                            + ("  ⟂两端读不同" if c.yin != c.yang else ""))
                    self.vp(f"       属性={c.attribute}（{c.why_attribute}）")
                self.vp(f"       位置={c.position}（{c.why_position}）"
                        + ("  ⚡&候选" if c.is_amp_candidate else ""))

        return candidates

    # ---------- ing 对撞 ----------
    def _ing(self, candidates, inp, anchor,
             view: Optional[View] = None) -> str:
        # v1.2：只有"确实没有候选"才是未生。调用失败必须抛出去。
        if not candidates:
            return "（此处未生）"
        amp_cands = [c for c in candidates if c.is_amp_candidate]
        normal = [c for c in candidates if not c.is_amp_candidate]

        cand_text = "\n".join(
            f"- [{c.attribute}×{c.position}] {c.desc}" for c in normal)
        amp_text = "\n".join(
            f"- {c.desc}（{c.why_attribute}｜{c.why_position}）"
            for c in amp_cands) or "（无）"

        if inp.is_base:
            object_desc = "这个问题里的 0 和 1"
        elif self.entry == "both":
            object_desc = "两个已经完成的形状"
        else:
            object_desc = "整体与每一个局部"

        # v1.9 A2：让两端各自把话说完（msg 128 §五 第一步）。
        # 原来 ing 根本拿不到被撞的东西，只能对着从它们提炼出来的关系描述去撞。
        # 现在两端各自的话（collision）+ 它们各自的沉淀进来；候选清单仍不进来。
        if inp.is_base:
            speech_text = ""
        elif self.entry == "both":
            intro = "以下是要相撞的两端各自说过的话：\n\n"
            speech_text = (intro
                           + "\n\n".join(View.speech_of(v)
                                         for v in inp.upstream_views))
        else:
            intro = "以下是这个整体所包含的各个局部说过的话：\n\n"
            speech_text = (intro
                           + "\n\n".join(View.speech_of(v)
                                         for v in inp.upstream_views))

        # [动作 2] 反漂亮约束
        system = (
            "你处于【ing · 对撞】。\n"
            f"对撞的对象是：{object_desc}\n"
            + (("两端各自说过的话已在下面给出。\n"
                "先让它们各自把话说完——不要用你的总结替代它们的话，\n"
                "也不要先做比较。说完，再对撞。\n")
               if speech_text else "")
            + "按六步展开：\n"
            "一、让两端各自把话说完\n"
            "二、各推到极端\n"
            "三、找反转点\n"
            "四、让对撞生成新东西（不是折中，是生成）\n"
            "五、标出撞不动的地方（用 '&' 标记）\n"
            "六、回到原始问题/处境\n"
            f"【本层侧重】{self.phase.ing_focus}\n"
            "语气：清醒、克制，不煽情，不客服。\n"
            + ANTI_PRETTY
            + self._self_block()
        )
        user = (
            f"【原始问题/处境】\n{anchor}\n\n"
            + (f"{speech_text}\n\n" if speech_text else "")
            + f"【普通候选】\n{cand_text}\n\n"
            f"【& 候选（属性≠位置）】\n{amp_text}"
        )
        try:
            text, trunc = self._call_long(
                system, user, 0.7, 4000, model=self.llm.reasoner_model)
            if trunc and view is not None:
                # v1.10 诚实层：六步没走完就是没走完，不许假装完整。
                view.add_error(
                    "ing", RuntimeError(
                        "输出被长度掐断，续跑后仍未走完六步；"
                        "下游读到的可能是残篇"))
                self.vp("   ✗ ing 输出仍被截断——本层是残篇，不是完整对撞")
            return text
        except Exception as e:
            # v1.2：reasoner 挂了不代表"未生"，降级到 chat 再试一次。
            msg = f"ing(reasoner) 失败：{type(e).__name__}: {e}"
            logger.warning(msg)
            if view is not None:
                view.add_error("ing/reasoner", e)
            self.vp("   ⚠️ reasoner 失败，降级到 chat 模型重试")
            try:
                text, trunc = self._call_long(system, user, 0.7, 4000)
                if view is not None:
                    view.errors.append("ing 已降级为 chat 模型产出")
                    if trunc:
                        view.add_error(
                            "ing", RuntimeError(
                                "降级后输出仍被长度掐断；本层是残篇"))
                return text
            except Exception as e2:
                if view is not None:
                    view.add_error("ing/chat-fallback", e2)
                raise RuntimeError(
                    f"{msg}；降级重试亦失败：{e2}") from e2

    # ---------- & 沉淀 ----------
    def _he(self, collision, amp_candidates, pool) -> Tuple[List[dict], List[dict], List[str]]:
        if not collision:
            # 空串 = 上游 ing 失败或未生，都不该在这里假装产出
            logger.warning("& 收到空 collision，跳过沉淀")
            return [], [], []
        if collision == "（此处未生）":
            return [], [], []
        existing = self._pool_text(pool)
        amp_hint = "\n".join(f"- {c.desc}" for c in amp_candidates) or "（无）"

        # [动作 2] 反漂亮约束
        system = (
            "你处于【& · 阴阳结合】。\n"
            "从 ing 输出里沉淀出'撞不开'的东西。\n"
            f"【本层侧重】{self.phase.he_focus}\n"
            "两个 view 共同绕开、都没碰到的盲区不是 &，归到线头。\n"
            "一、& 印记（0-4 条，不要凑）：\n"
            "   每条标注类型：logical/ontological/structural/"
            "axiological/pseudo\n"
            "二、悬空线头（0-3 条）：还没走完的方向，包括共同绕开的盲区\n"
            "三、元反思（0-2 条）\n"
            "如果本次确实没有新的不可通约处，amps 返回空数组。\n"
            "严格 JSON：\n"
            '{"amps":[{"desc":"≤60字","type":"ontological"}],'
            '"threads":["..."],"meta":["..."]}\n'
            + ANTI_PRETTY
            + self._self_block()
        )
        user = (
            f"【ing 输出】\n{collision}\n\n"
            f"【属性≠位置的 & 候选】\n{amp_hint}\n\n"
            f"【已存在的 & 与线头】\n{existing}"
        )
        try:
            raw = self.llm.call(system, user, 0.3, 2000, json_mode=True)
        except Exception as e:
            logger.warning("& 失败: %s", e)
            return [], [], []

        data = self.llm.parse_json(raw) or {}
        amps_in = data.get("amps", [])
        threads_in = data.get("threads", [])
        meta_in = data.get("meta", [])

        amps = []
        for a in amps_in:
            if not isinstance(a, dict):
                continue
            desc = str(a.get("desc", "")).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            t = str(a.get("type", "ontological")).lower()
            if t not in AMP_TYPES:
                t = "ontological"
            amps.append({"desc": desc, "type": t, "source": self.entry})

        threads = []
        for t in threads_in:
            desc = str(t).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            threads.append({"desc": desc, "kind": "thread"})

        meta = [str(m).strip()[:200] for m in meta_in if str(m).strip()]

        for a in amps:
            self.vp(f"   & [{AMP_TYPES[a['type']]}] {a['desc']}")
        for t in threads:
            self.vp(f"   ... {t['desc']}")
        if not amps and not threads:
            self.vp("   （本次无 & 印记，无线头——此处一片澄明）")

        return amps, threads, meta

    # ---------- v1.18：探针方向块 ----------
    def _target_text(self, view: "View", inp: Input) -> str:
        """把「未触及 + 关键词」做成探针的方向块，按层软/硬/mixed。

        第 7 条分享的补完数据流：`产物 + 未触及 + 关键词 → 种子`。
        在元 DGTF 里，种子就是探针——所以这三样在**探针生发**这一步汇合：
          产物  = & + 线头（residue，原来的生发原料）
          未触及 = 本层位置=0（主）+ 锚点自评（补），软/硬按层
          关键词 = key_terms 底裤，防螺旋忘掉问题在问什么
        """
        parts = []
        if inp.key_terms:
            parts.append(
                "【原始问题的核心词（底裤）】探针不能把这些词全丢开——"
                "它们是问题里最不能散掉的部分：\n  - " + "、".join(inp.key_terms))
        own = [u.get("desc", "") for u in view.untouched if u.get("desc")]
        if own:
            w = HARD_TARGET if self.phase.target_hardness == "hard" else SOFT_TARGET
            parts.append(f"【本层尚未触及的方面】{w}\n  - " + "\n  - ".join(own))
        if inp.upstream_untouched:
            for i, lst in enumerate(inp.upstream_untouched):
                if not lst:
                    continue
                ent = (inp.upstream_views[i].entry
                       if i < len(inp.upstream_views) else "")
                tag = _LAYER_LABEL.get(ent, f"上游{i+1}")
                # mixed（对撞层）：来自修行侧软化、来自研究侧硬化。
                # 其余层按本层硬度统一处理。
                if self.phase.target_hardness == "mixed":
                    w = HARD_TARGET if ent == "1" else SOFT_TARGET
                else:
                    w = HARD_TARGET if self.phase.target_hardness == "hard" else SOFT_TARGET
                descs = [u.get("desc", "") for u in lst if u.get("desc")]
                parts.append(f"【来自{tag}侧的未触及】{w}\n  - " + "\n  - ".join(descs))
        return "\n\n".join(parts) if parts else ""

    # ---------- v1.16：探针回归 ----------
    def _phase_probe(self, view: "View", inp: Input, pool: Pool) -> List[dict]:
        """第六法 · 探针回归（msg 122 §十一 / msg 130 §一）。

        六法里 V1.15 唯一缺席的一条。全部 138 条原始对话里，它唯一的
        工程级定义在 msg 6（单子 DGTF v6.x）：

            你是【探针 · 自问】阶段。
            你正在为回答【原始问题】而生发探针。
            探针从池子生发，但**必须指向原始问题**。
            1. 探针必须推进，不能重复上一层的内容
            2. 探针必须能把探索带回原始问题
            3. 生成 1-3 个探针
            4. **每个探针必须给出 expected_gain（0.0-1.0）**
            6. 若所有探针的 expected_gain 都很低（<0.3），……

        落在元 DGTF 里，三条硬约束各自的落点：

        - 「从池子生发」= 从这一圈**没消化完的东西**里生发：& 印记 + 悬空线头。
          & 是撞不动的，线头是没走完的——两者都是这一圈带不走的部分。
          没有这两样东西时，这里返回空，一步都不问 LLM（此处无自问可回归）。
        - 「必须指向原始问题」= 每个探针必须给出 link：它怎么把探索带回去。
          **link 为空的探针不是探针，是自言自语**——代码直接丢掉，不进 view。
        - 「expected_gain」= 让系统有机会承认"这个探针推不动"。
          gain 低于阈值的丢掉；全被丢掉 → probes 为空。
          msg 135 动作 4「允许空」在这里适用：
          探针回归没东西可回归，是一次没走到底的显形，不是失败。

        **这里不判断"还要不要再走一圈"。**
        msg 124：系统不调度。圈数是调用者给的（MetaDGTF.run(rounds=...)），
        DGTF 自己不做收敛判断、不设上限、不设早停。
        """
        residue = [f"& {a.get('desc', '')}" for a in view.amps] + \
                  [f"... {t.get('desc', '')}" for t in view.threads]
        if not residue:
            return []

        prior = "\n".join(
            f"  - {p.get('question', '')}" for p in pool.probes[-8:]
        ) or "（无）"
        min_gain = float(
            self.config.get("probe", {}).get("min_gain", 0.3))

        system = (
            "你是【探针 · 自问】阶段。\n"
            "你正在为回答【原始问题】而生发探针。\n"
            "探针从上面这些**没消化完的东西**里生发，但**必须指向原始问题**。\n"
            f"{self.phase.probe_focus}\n"
            "1. 探针必须推进，不能重复上面已有的内容\n"
            "2. 探针必须能把探索带回原始问题\n"
            "3. 生成 1-3 个探针\n"
            "4. 每个探针必须给出 expected_gain（0.0-1.0）：\n"
            "   估计这个探针能把我们推进多少\n"
            "5. 每个探针必须给出 link：一句话说明它怎么把探索带回去\n"
            "6. 若确实推不动，返回空数组——宁可空，不要凑数\n"
            "7. 如果你**判断过、决定这一层不碰**某个未触及的方面，\n"
            "   把它写进 ignored_targets 并说明为什么不碰——\n"
            "   这是主动悬置，不是遗漏，是合法的\n"
            "严格 JSON：\n"
            '{"probes":[{"question":"≤60字","link":"≤40字",'
            '"expected_gain":0.6}],'
            '"ignored_targets":[{"target":"≤30字","reason":"≤40字"}]}\n'
            + ANTI_PRETTY
            + self._self_block()
        )
        user = (
            f"【原始问题 / 锚点】\n{view.anchor}\n\n"
            f"【这一圈没消化完的】\n" + "\n".join(residue) + "\n\n"
            f"【已有的探针（不要重复）】\n{prior}"
        )
        target_text = self._target_text(view, inp)
        if target_text:
            user += f"\n\n【方向（按本层要求）】\n{target_text}"

        raw = self.llm.call(system, user, 0.5, 1600, json_mode=True)
        data = self.llm.parse_json(raw) or {}

        out: List[dict] = []
        for p in (data.get("probes") or []):
            if not isinstance(p, dict):
                continue
            q = str(p.get("question", "")).strip()[:200]
            link = str(p.get("link", "")).strip()[:120]
            try:
                gain = float(p.get("expected_gain", 0.0))
            except (TypeError, ValueError):
                gain = 0.0
            gain = max(0.0, min(1.0, gain))
            if not q or len(q) < 6 or not link:
                continue   # 没有 link 就不是「归问」
            if gain < min_gain:
                continue   # 自己也承认推不动，别硬推
            out.append({"question": q, "link": link,
                        "expected_gain": round(gain, 2)})

        # v1.18：主动悬置（ignored_targets）——把"没碰到"升级为"判断过、不碰"。
        for ig in (data.get("ignored_targets") or []):
            if not isinstance(ig, dict):
                continue
            t = str(ig.get("target", "")).strip()[:60]
            r = str(ig.get("reason", "")).strip()[:120]
            if not t:
                continue
            view.ignored_targets.append({"target": t, "reason": r})

        out.sort(key=lambda x: -x["expected_gain"])
        out = out[:3]
        for p in out:
            self.vp(f"   🌱 {p['question']}")
            self.vp(f"      ↩ 回来：{p['link']}｜增益{p['expected_gain']}")
        for ig in view.ignored_targets:
            self.vp(f"   ⏸ 主动悬置：{ig['target']}（{ig['reason']}）")
        return out

    # ---------- [动作 5] quality_flags ----------
    def _quality_check(self, view: View, pool: Pool) -> List[str]:
        flags = []

        # 1. 位置全同 → 判断塌缩
        dims = ("position",)  # v1.14：属性已锚定来源，全同 = 批次不均，不是判断
        for dim in dims:
            vals = [c.get(dim, "0") for c in view.candidates]
            if vals and len(set(vals)) == 1:
                flags.append(f"{dim}_all_same")
        # 1b. 属性全同 → 阴阳展开批次不均（msg 130 §六：先发细致、后发粗）
        avals = [c.get("attribute", "0") for c in view.candidates]
        if avals and len(set(avals)) == 1:
            flags.append("expand_imbalanced")

        # 3. 有候选但没有 & 候选
        amp_cands = [c for c in view.candidates if c.get("is_amp_candidate")]
        if view.candidates and not amp_cands:
            if view.entry in ("both", "all"):
                # v1.8 第 3 条：both/all 层的 & 出生地在 ing 第五步，不在候选层。
                # 候选层 0 条 & 是结构预期，不是失败；只有 ing 也没沉淀出 & 才算。
                if not view.amps:
                    flags.append("no_amp_at_all")
            else:
                flags.append("no_amp_candidates")

        # 3b. v1.4：属性或位置大量填 both = 判断在偷懒
        for dim in dims:
            vals = [c.get(dim, "0") for c in view.candidates]
            if vals and vals.count("both") / len(vals) > 0.6:
                flags.append(f"judge_mostly_both({dim})")

        # 4. & 候选占比 > 50%
        if view.candidates:
            ratio = len(amp_cands) / len(view.candidates)
            if ratio > 0.5:
                flags.append(f"too_many_amp_candidates({ratio:.0%})")

        # 5. ing 里出现套话
        if any(p in (view.collision or "") for p in _BOILERPLATE):
            flags.append("ing_has_boilerplate")

        # 5b. v1.2：有候选但 ing 没产出 = 一定是失败，不是未生
        if view.candidates and not view.collision:
            flags.append("ing_empty_with_candidates")

        # 6. 候选与池高度重合
        pool_descs = [a.get("desc", "") for a in pool.amps] + \
                     [t.get("desc", "") for t in pool.threads]
        if view.candidates and pool_descs:
            overlap = sum(
                1 for c in view.candidates
                if any(_similar(c.get("desc", ""), pd, 0.85)
                       for pd in pool_descs)
            )
            if overlap / len(view.candidates) > 0.7:
                flags.append("candidates_overlap_pool")

        # 7. v1.16：探针回归 —— 有东西带不走，却没生发出能带回去的自问。
        # 这一步出错时在 view.errors 里留了痕，那是失败不是"无自问"。
        if (view.amps or view.threads) and not view.probes:
            errored = any(e.startswith("探针回归 失败")
                          for e in view.errors)
            flags.append("probe_failed" if errored
                         else "probe_return_empty")

        # 8. v1.18：研究层的"覆盖率"观察——有未触及的方面，探针却一个都没沾。
        # 只观察不改（msg 136 §六），不重跑、不修正。软/硬的方向已经写进 prompt，
        # 这里只是把这个"研究层有没有真的涉及未触及"如实标出来。
        if (self.entry == "1" and view.untouched and view.probes):
            touches = any(
                _similar(p.get("question", ""), u.get("desc", ""), 0.6)
                for p in view.probes for u in view.untouched)
            if not touches:
                flags.append("probe_no_target_covered")

        return flags

    # ---------- [动作 5b] 质量一句话评价 ----------
    def _quality_verdict(self, flags: List[str]) -> str:
        """把 quality_flags 翻译成一句诚实的定性。

        关键是把"机械信号"和"真实错位"分开说——
        too_many_amp_candidates(100%) 听着像"& 太多"，其实是判断塌缩成机械全反。
        """
        if not flags:
            return "判断正常，无质量线索"
        has = lambda *ks: any(k in f for f in flags for k in ks)
        collapse = [f for f in flags if f.endswith("_all_same")]

        if has("expand_imbalanced"):
            return "阴阳展开批次不均：某一边几乎没产出候选（属性由来源锚定，这不是判断塌缩）"
        if has("too_many_amp_candidates") and collapse:
            return "对偶判断塌缩（机械全反）：& 候选比例是假象，不是真实错位"
        if has("too_many_amp_candidates"):
            return "& 候选占比过高，疑似判断机械全反"
        if collapse:
            dims = "、".join(f.split("_")[0] for f in collapse)
            return f"对偶判断塌缩（机械全同）：{dims} 维度全同，判断没起作用"
        if has("no_amp_candidates"):
            return "对偶判断塌缩（机械全同）：属性与位置全同，& 未出生"
        if has("no_amp_at_all"):
            return "候选层与 ing 都没有沉淀出 &，本次确实没有不可通约处"
        if has("ing_empty_with_candidates"):
            return "有候选但 ing 未产出，是失败不是未生"
        if has("ing_has_boilerplate"):
            return "ing 出现套话，质量存疑"
        if has("candidates_overlap_pool"):
            return "候选与池高度重合，可能没长出新的"
        if has("probe_failed"):
            return "探针回归这一步调用失败，本次没有完成回归（不是'此处无自问'）"
        if has("probe_return_empty"):
            return ("有 & / 线头带不走，但探针回归没生发出能指回问题的自问"
                    "——link 缺失或增益低于阈值")
        return "、".join(flags)

    # ---------- [动作 3] self-check ----------
    def _self_check(self, view: View) -> dict:
        if not view.candidates and not view.amps:
            return {"notes": "本次内容为空白，无需回看"}

        cand_lines = "\n".join(
            f"{i+1}. [{c.get('attribute','0')}×{c.get('position','0')}] "
            f"{c.get('desc','')}"
            for i, c in enumerate(view.candidates))
        amp_lines = "\n".join(
            f"{i+1}. [{a.get('type','?')}] {a.get('desc','')}"
            for i, a in enumerate(view.amps))

        system = (
            "你是【自我回看者】。\n"
            "回看这次运行，如实回答：\n"
            "1. 有没有哪条候选，是后面补的，不是从展开里长出来的？\n"
            "2. 有没有哪条 &，是为了凑数？\n"
            "3. ing 是不是把两端的话重新排了一遍？\n"
            "4. 如果撞不出新东西，我有没有诚实说'未生'？\n"
            "5. 这次 DGTF 整体流程（锚点→展开→判断→ing→&→view）走得好不好？\n"
            f"6. 本层 view 的标准是：{self.phase.view_focus}\n"
            "   按这个标准，这次的 view 质量怎么样？\n"
            "严格 JSON：\n"
            '{"suspicious_candidates":[1,2],'
            '"suspicious_amps":[1],'
            '"ing_rephrased":false,'
            '"honest_about_empty":true,'
            '"flow_verdict":"≤60字",'
            '"view_verdict":"≤60字",'
            '"notes":"≤80字"}'
            + self._self_block()
        )
        user = (
            f"【锚点】\n{view.anchor}\n\n"
            f"【候选】\n{cand_lines}\n\n"
            f"【& 印记】\n{amp_lines}\n\n"
            f"【ing 输出】\n{view.collision[:1500]}\n\n"
            f"【view】\n{view.manifest or '（未生）'}\n\n"
            f"【代码已发现的质量线索】\n"
            f"{', '.join(view.quality_flags) or '（无）'}\n"
        )
        try:
            raw = self.llm.call(system, user, 0.3, 1500, json_mode=True)
        except Exception as e:
            logger.warning("self-check 失败: %s", e)
            return {}

        data = self.llm.parse_json(raw) or {}
        return {
            "suspicious_candidates": [
                int(x) for x in data.get("suspicious_candidates", [])
                if isinstance(x, (int, float, str)) and str(x).isdigit()
            ],
            "suspicious_amps": [
                int(x) for x in data.get("suspicious_amps", [])
                if isinstance(x, (int, float, str)) and str(x).isdigit()
            ],
            "ing_rephrased": bool(data.get("ing_rephrased", False)),
            "honest_about_empty": bool(data.get("honest_about_empty", True)),
            "flow_verdict": str(data.get("flow_verdict", ""))[:200],
            "view_verdict": str(data.get("view_verdict", ""))[:200],
            "notes": str(data.get("notes", ""))[:200],
        }

    # ---------- 显化 ----------
    # ---------- 第六环节：view 生成 ----------
    def _manifest(self, view: View, inp: Input) -> str:
        """v1.11 第六环节「view 生成」（msg 130 §五 表格末行）。

        msg 120 §七：view = 一次 DGTF 运行的全部形状；其他产物是它的显化路径。
        msg 130 §三/§四：修行 view 是「一个事物被让它先静下来之后的显形」，
        研究 view 是「被抓住之后它四周的显形」——两者形态不同。
        msg 128 §九：对撞 view 是「两个形状之间发生的事」。
        msg 132 §七：元 view 要包含「一个新的姿态（与'完整'相处的方式）」。

        这一步不是把产物总结一遍——总结是反漂亮约束第一条禁止的。
        它是让这一整批产物，作为一次运行的整体，显形为它自己。
        """
        if not (view.candidates or view.collision or view.amps):
            return "（此处未生）"

        parts = []
        if view.collision:
            parts.append("【这一层走过的路】\n" + view.collision[:2500])
        if view.candidates:
            parts.append("【候选】\n" + "\n".join(
                f"  - {c['desc']}" for c in view.candidates))
        if view.amps:
            parts.append("【& 印记】\n" + "\n".join(
                f"  - [{AMP_TYPES.get(a['type'], '?')}] {a['desc']}"
                for a in view.amps))
        if view.threads:
            parts.append("【还悬着的】\n" + "\n".join(
                f"  - {t['desc']}" for t in view.threads))
        if view.probes:
            parts.append("【还没带走的自问】\n" + "\n".join(
                f"  - {p['question']}（回来：{p['link']}"
                f"｜增益{p['expected_gain']}）"
                for p in view.probes))
        if view.meta:
            parts.append("【元反思】\n" + "\n".join(
                f"  - {m}" for m in view.meta))

        system = (
            "你处于【view · 显形】。\n"
            "这一步不是把上面的产物再总结一遍——总结是被禁止的。\n"
            "是让这一整批产物，作为一次运行的整体，显形为它自己。\n"
            f"{self.phase.view_focus}\n"
            "写 150-500 字的一段。\n"
            "不要罗列条目，不要重述上面已有的话，不要小标题。\n"
            + ANTI_PRETTY
            + self._self_block()
        )
        user = "\n\n".join(parts)
        try:
            out, trunc = self._call_long(
                system, user, 0.7, 2500, model=self.llm.reasoner_model)
            if trunc:
                view.add_error(
                    "view", RuntimeError(
                        "view 生成被长度掐断，这段可能不完整"))
            return (out or "").strip()
        except Exception as e:
            logger.warning("view 生成失败: %s", e)
            view.add_error("view", e)
            return ""

    def _render(self, view: View, inp: Input) -> str:
        cand_lines = []
        for c in view.candidates:
            tag = f"[{c['attribute']}×{c['position']}]"
            marks = []
            if c.get("is_amp_candidate"):
                marks.append("⚡&")
            if c.get("attribute_anchored"):
                marks.append(f"属性◈{c.get('source') or '?'}展开")
            elif c.get("yin") != c.get("yang"):
                marks.append("⟂阴阳")
            mark = ("  " + " ".join(marks)) if marks else ""
            cand_lines.append(f"  {tag} {c['desc']}{mark}")

        amp_lines = [f"  - [{AMP_TYPES.get(a['type'],'?')}] {a['desc']}"
                     for a in view.amps]
        thread_lines = [f"  ... {t['desc']}" for t in view.threads]
        probe_lines = [
            f"  ? {p['question']}（回来：{p['link']}"
            f"｜增益{p['expected_gain']}）"
            for p in view.probes]

        section_label = {
            "0": "修行", "1": "研究",
            "both": "对撞", "all": "元",
        }[view.entry]

        meta_lines = [f"  ∘ {m}" for m in view.meta]
        err_lines = [f"  ✗ {e}" for e in view.errors]

        lines = [
            f"━━━ {section_label} · entry={view.entry} ━━━",
            "",
            f"【锚点】{view.anchor}",
            "",
            "【候选】",
            *(cand_lines or ["  （无）"]),
            "",
            "【ing 对撞】",
            view.collision or "（未生）",
            "",
            "【& 印记】",
            *(amp_lines or ["  （无）"]),
            "",
            "【悬空线头】",
            *(thread_lines or ["  （无）"]),
            "",
            "【探针回归】",
            *(probe_lines or ["  （此处无自问可回归）"]),
        ]
        # v1.18：未触及方面 + 主动悬置，都是这一圈的形状，得让人看见。
        if view.untouched:
            lines += ["", "【尚未触及的方面】",
                      *[f"  - {u.get('desc','')}（{u.get('source','')}）"
                        for u in view.untouched]]
        if view.ignored_targets:
            lines += ["", "【主动悬置（判断过、决定不碰）】",
                      *[f"  - {ig.get('target','')}：{ig.get('reason','')}"
                        for ig in view.ignored_targets]]
        lines += ["", "【view】", view.manifest or "  （未生）"]
        if meta_lines:
            lines += ["", "【元反思】", *meta_lines]
        if err_lines:
            lines += ["", "【失败记录】", *err_lines]
        if view.quality_flags:
            lines += ["", f"【质量线索】{', '.join(view.quality_flags)}"]
        if view.quality_verdict:
            lines += ["", f"【质量评价】{view.quality_verdict}"]
        if view.self_check and view.self_check.get("notes"):
            lines += ["", f"【自省】{view.self_check['notes']}"]

        return "\n".join(lines)


# ============================================================
# 元 DGTF
# ============================================================
class MetaDGTF:
    def __init__(self, config: dict):
        self.config = config
        self.llm = LLM(config)
        self.pools: Dict[str, Pool] = {
            "0": Pool(), "1": Pool(), "both": Pool(), "all": Pool(),
        }
        self.verbose = config["output"].get("verbose", True)
        # v1.17 自我通道：元 DGTF 的"我是谁"。第一次运行时为空——
        # 这正是 msg 116 §四「第一层永远是此刻」的保证。
        # 内部是块列表：一块 = 一层的显形，含它自己的 [层] 标签。
        self.self_text: List[str] = []
        self._mcfg = config.setdefault("memory", {})
        m = self._mcfg.setdefault("channels", list(CHANNELS))
        self.channels = tuple(MemoryChannel.check(c) for c in m)

    def vp(self, *args):
        if self.verbose:
            print(*args)

    def run(self, question: str,
            route: Optional[List[str]] = None,
            keep: Optional[Dict[str, str]] = None,
            rounds: int = 1,
            channels: Optional[List[str]] = None) -> dict:
        route = route or ["0", "1", "both", "all"]
        keep = keep or {k: "all" for k in route}
        rounds = max(1, int(rounds or 1))
        # v1.17：回来的通道由**当下**决定（msg 126 第三层）。
        # 传进来就覆盖配置；不传就用配置里的默认（默认三通道全开）。
        if channels is not None:
            self.channels = tuple(MemoryChannel.check(c) for c in channels)
        self._mcfg["channels"] = list(self.channels)
        # DGTF.__init__ 从 config 读通道，所以写回去。
        # 这是同一进程内的共享 dict，无跨进程副作用。

        results: Dict[str, View] = {}
        self._results = results  # v1.17：背景要在 lambda 求值时才读，持引用

        # v1.18 关键词底裤：抽一次，所有层共用（第 7 条分享 _extract_key_terms）。
        # 用已有的 _kw（jieba / 2-gram）规则抽取，不额外问 LLM——
        # "底裤"只负责提醒别把问题核心词全丢开，规则抽取够用。
        key_terms = sorted(_kw(question, top_n=6))

        def run_layer(entry: str, make_inp) -> View:
            """跑一层；rounds>1 时把上一圈的自问带回来再走一圈。

            v1.16：探针回归的完整闭环在这里——
              这一圈带不走的 → 生发出探针（question + link + expected_gain）
              → 探针作为下一圈的种子回到展开（位置侧的角度）。

            msg 124：系统不调度。所以：
              - 这里没有收敛判断、没有层数上限、没有早停条件；
              - "走几圈"是调用者给的参数，和 route 一样是人的选择；
              - 唯一的自动中断是「探针回归本身悬空了」——
                下一圈没有种子，再来一圈只是重复，这不是判断，是事实。
            """
            seeds: List[dict] = []
            view = None
            for r in range(rounds):
                if rounds > 1:
                    self.vp(f"\n   ↻ 第 {r+1}/{rounds} 圈"
                            f"{'（带着上一圈 ' + str(len(seeds)) + ' 个自问）'
                               if seeds else ''}")
                view = DGTF(entry, self.llm, self.config).run(
                    make_inp(seeds), self.pools[entry])
                seeds = list(view.probes)
                if r < rounds - 1 and not seeds:
                    self.vp("   （探针回归无自问，不再走下一圈）")
                    break
            # v1.17：留什么在**整层跑完之后**做一次。
            # 原来每圈都切一次，第二圈会再按同一批索引切一遍已经切过的池——
            # 条级 keep 因此失去意义。写在留存之前，索引指的是
            # 这一层的最终产物。
            self._apply_keep(self.pools[entry], keep.get(entry, "all"))
            # v1.17 自我通道：把这一层的显形累积进"上一次我是谁"（纯形状，不过 LLM）
            if "self" in self.channels and view is not None:
                self.self_text = MemoryChannel.accumulate_self(
                    self.self_text, entry, view, self._mcfg)
            return view

        if "0" in route:
            self.vp(f"\n{'═'*60}\n【0】修行 DGTF\n{'═'*60}")
            results["0"] = run_layer(
                "0", lambda s: Input(
                    question=question, seed_probes=s,
                    key_terms=key_terms,
                    self_memory=MemoryChannel.self_text_of(self.self_text)))

        if "1" in route:
            self.vp(f"\n{'═'*60}\n【1】研究 DGTF\n{'═'*60}")
            results["1"] = run_layer(
                "1", lambda s: Input(
                    question=question, seed_probes=s,
                    key_terms=key_terms,
                    self_memory=MemoryChannel.self_text_of(self.self_text)))

        if "both" in route:
            if "0" in results and "1" in results:
                self.vp(f"\n{'═'*60}\n【both】对撞 DGTF\n{'═'*60}")
                results["both"] = run_layer(
                    "both",
                    lambda s: Input(
                        upstream_views=[results["0"], results["1"]],
                        upstream_pools=[self.pools["0"], self.pools["1"]],
                        # v1.18 对撞层按来源分软硬：0 侧软化、1 侧硬化。
                        upstream_untouched=[results["0"].untouched,
                                            results["1"].untouched],
                        root_question=question,  # v1.6：对撞锚点透传
                        seed_probes=s,
                        key_terms=key_terms,
                        # v1.17 背景通道：原文说背景进的是「对撞 / 元 的上下文」，
                        # 所以只有 both / all 有；0 / 1 层的输入是问题本身。
                        context=self._context_if_on(),
                        self_memory=MemoryChannel.self_text_of(
                            self.self_text),
                    ))
            else:
                self.vp("   ⚠️ 对撞需要修行+研究，跳过")

        if "all" in route:
            upstream = [results[k] for k in ("0", "1", "both") if k in results]
            if len(upstream) >= 2:
                self.vp(f"\n{'═'*60}\n【all】元 DGTF\n{'═'*60}")
                results["all"] = run_layer(
                    "all",
                    lambda s: Input(
                        upstream_views=upstream,
                        upstream_pools=[self.pools[k]
                                        for k in ("0", "1", "both")
                                        if k in results],
                        # v1.18 元层：上游三层的未触及一起带上来（元层默认软化）。
                        upstream_untouched=[results[k].untouched
                                            for k in ("0", "1", "both")
                                            if k in results],
                        root_question=question,  # v1.6：元的锚点透传
                        seed_probes=s,
                        key_terms=key_terms,
                        context=self._context_if_on(),
                        self_memory=MemoryChannel.self_text_of(
                            self.self_text),
                    ))
            else:
                self.vp("   ⚠️ 元需要至少两个上游 view，跳过")

        return {
            "question": question,
            "route": route,
            "keep": keep,
            "rounds": rounds,
            "channels": list(self.channels),
            "self_text": self.self_text,
            "views": {k: v.to_dict() for k, v in results.items()},
            "pools": {k: p.to_dict() for k, p in self.pools.items()},
            "llm_calls": self.llm.total_calls,
            "llm_tokens": self.llm.total_tokens,
        }

    def _context_if_on(self) -> str:
        """背景通道：没选就不给（msg 116 §十「历史只在被选择回来时参与」）。"""
        if "context" not in self.channels:
            return ""
        return MemoryChannel.context_of(self._results, self.pools, self._mcfg)

    @staticmethod
    def _apply_keep(pool: Pool, mode: str):
        """留什么（msg 125 第二层：某几层、某几类、**某几条**）。

        语法：
            all / 留空      全留（本性 = 每层都是 all）
            none            全清
            amps            留 & 印记这一类
            amps:1|3        只留 & 的第 1、3 条（1-based）
            amps+threads    类组合，用 `+` 连
            amps:1|3+threads  组合里也可以带索引

        为什么索引分隔符是 `|` 不是 `,`：逗号在 CLI 的 `--keep` 里
        已经用作「层」的分隔（`0:amps,1:none`），再复用会撞。

        没被提到的类别一律清空——「只留这些」是排他语义。
        """
        mode = (mode or "all").strip()
        if mode in ("all", ""):
            return
        if mode == "none":
            pool.amps.clear()
            pool.threads.clear()
            pool.probes.clear()
            pool.meta.clear()
            pool.ignored.clear()
            return

        ALL = "ALL"
        mentioned = set()
        want: Dict[str, object] = {}
        for piece in mode.split("+"):
            cls, _, ids = piece.strip().partition(":")
            cls = cls.strip()
            if cls not in ("amps", "threads", "probes", "meta", "ignored"):
                logger.warning("keep：未知类别 %r，忽略这一段", cls)
                continue
            mentioned.add(cls)
            sel = set()
            for chunk in ids.split("|"):
                chunk = chunk.strip()
                if not chunk:
                    continue
                try:
                    sel.add(int(chunk) - 1)
                except ValueError:
                    logger.warning("keep：索引 %r 不是数字，忽略", chunk)
            if sel:
                cur = want.get(cls)
                if isinstance(cur, set):
                    cur |= sel
                elif cur != ALL:
                    want[cls] = sel
            else:
                want[cls] = ALL

        for cls, store in (("amps", pool.amps), ("threads", pool.threads),
                           ("probes", pool.probes), ("meta", pool.meta),
                           ("ignored", pool.ignored)):
            if cls not in mentioned:
                store.clear()
                continue
            w = want.get(cls, ALL)
            if w == ALL:
                continue
            store[:] = [x for i, x in enumerate(store) if i in w]


# ============================================================
# 保存
# ============================================================
def save_result(result: dict, save_dir: str = "outputs") -> Path:
    d = Path(save_dir)
    d.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_q = "".join(c for c in result["question"][:20]
                     if c.isalnum() or c in "，。？ ") or "question"
    md = d / f"{ts}_{safe_q}.md"

    with open(md, "w", encoding="utf-8") as f:
        f.write(f"# 元 DGTF · {result['question']}\n\n")
        f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
        f.write(f"**路由**: {' → '.join(result['route'])}"
                f"（每层 {result.get('rounds', 1)} 圈）\n\n")
        chans = result.get("channels") or []
        f.write(f"**回来通道**: "
                f"{'、'.join(chans) if chans else '全关（历史不参与本次）'}\n\n")
        f.write(f"**保留**: {result['keep']}\n\n")
        f.write(f"**资源**: {result['llm_calls']} 次 LLM | "
                f"{result['llm_tokens']} tokens\n\n")
        f.write("---\n\n")

        for key in ("0", "1", "both", "all"):
            v = result["views"].get(key)
            if not v:
                continue
            f.write(f"## {key}\n\n")
            f.write(f"**锚点**：{v['anchor']}\n\n")
            f.write("**候选**：\n")
            for c in v["candidates"]:
                # v1.6：研究层属性锚定来源、阴阳不判，tag 里就不摆那两位
                if c.get("attribute_anchored"):
                    tag = (f"[属性{c['attribute']}◈{c.get('source') or '?'}展开"
                           f"×位置{c['position']}]")
                else:
                    tag = (f"[属性{c['attribute']}×位置{c['position']}"
                           f"｜阴{c.get('yin','?')}×阳{c.get('yang','?')}]")
                marks = []
                if c.get("is_amp_candidate"):
                    marks.append("⚡&")
                if not c.get("attribute_anchored") and \
                        c.get("yin") != c.get("yang"):
                    marks.append("⟂")
                mark = (" " + "".join(marks)) if marks else ""
                f.write(f"- {tag} {c['desc']}{mark}\n")
            f.write(f"\n**ing 对撞**：\n\n{v['collision']}\n\n")
            f.write("**& 印记**：\n")
            for a in v["amps"]:
                f.write(f"- [{AMP_TYPES.get(a.get('type',''),'?')}] "
                        f"{a.get('desc','')}\n")
            f.write("\n**悬空线头**：\n")
            for t in v["threads"]:
                f.write(f"- {t.get('desc','')}\n")
            if v.get("probes"):
                f.write("\n**探针回归**（还没带走的自问）：\n")
                for p in v["probes"]:
                    f.write(f"- {p.get('question','')}  \n"
                            f"  ↩ 回来：{p.get('link','')}"
                            f"｜增益 {p.get('expected_gain','?')}\n")
            else:
                f.write("\n**探针回归**：此处无自问可回归\n")
            if v.get("meta"):
                f.write("\n**元反思**：\n")
                for m in v["meta"]:
                    f.write(f"- {m}\n")
            # v1.18：未触及方面 + 主动悬置
            if v.get("untouched"):
                f.write("\n**尚未触及的方面**：\n")
                for u in v["untouched"]:
                    f.write(f"- {u.get('desc','')}（{u.get('source','')}）\n")
            if v.get("ignored_targets"):
                f.write("\n**主动悬置**（判断过、决定不碰）：\n")
                for ig in v["ignored_targets"]:
                    f.write(f"- {ig.get('target','')}：{ig.get('reason','')}\n")
            if v.get("errors"):
                f.write("\n**失败记录**（不是未生，是没跑出来）：\n")
                for e in v["errors"]:
                    f.write(f"- {e}\n")
            if v.get("manifest"):
                f.write(f"\n**view**（{v.get('entry','?')} 层显形）：\n"
                        f"{v['manifest']}\n")
            if v.get("quality_flags"):
                f.write(f"\n**质量线索**：{', '.join(v['quality_flags'])}\n")
            if v.get("quality_verdict"):
                f.write(f"**质量评价**：{v['quality_verdict']}\n")
            if v.get("self_check"):
                sc = v["self_check"]
                f.write("\n**自省**：\n")
                f.write(f"- 可疑候选：{sc.get('suspicious_candidates', [])}\n")
                f.write(f"- 可疑 &：{sc.get('suspicious_amps', [])}\n")
                f.write(f"- ing 复述：{sc.get('ing_rephrased')}\n")
                f.write(f"- 诚实承认空：{sc.get('honest_about_empty')}\n")
                if sc.get("flow_verdict"):
                    f.write(f"- 整体流程评价：{sc['flow_verdict']}\n")
                if sc.get("view_verdict"):
                    f.write(f"- view 评价：{sc['view_verdict']}\n")
                if sc.get("notes"):
                    f.write(f"- 备注：{sc['notes']}\n")
            f.write("\n---\n\n")

        stxt = MemoryChannel.self_text_of(result.get("self_text"))
        if stxt:
            f.write(f"## 这一次我是谁（自我通道累积）\n\n{stxt}\n\n---\n\n")

        f.write("## 池\n\n")
        for k, p in result["pools"].items():
            f.write(f"### {k} 池\n\n")
            f.write(f"- & 印记 {len(p['amps'])} 条\n")
            f.write(f"- 悬空线头 {len(p['threads'])} 条\n")
            f.write(f"- 探针 {len(p.get('probes', []))} 条\n")
            f.write(f"- 主动悬置 {len(p.get('ignored', []))} 条\n\n")

    print(f"📁 已保存: {md}")
    return md


# ============================================================
# 默认配置
# ============================================================
DEFAULT_CONFIG = {
    "api": {
        "key": "",
        "base_url": os.getenv("DGTF_BASE_URL", "https://api.deepseek.com/v1"),
        "default_model": os.getenv("DGTF_MODEL", "deepseek-chat"),
        "reasoner_model": os.getenv("DGTF_REASONER_MODEL", "deepseek-reasoner"),
        "timeout": 240, "max_retries": 3, "retry_backoff": 1.8,
    },
    "output": {
        "save_dir": "outputs",
        "verbose": True,
        "show_dual_judge": True,
        "self_check": True,   # [动作 3] 开关
    },
    # v1.16 探针回归（msg 122 §十一 第六法）
    "probe": {
        # msg 6：「若所有探针的 expected_gain 都很低（<0.3）」
        "min_gain": 0.3,
    },
    # v1.17 三通道记忆（msg 116 §九 / msg 78 / msg 86 §五）
    "memory": {
        # 回来的通道。可任选、可组合、可全用、可全不用（msg 126 第三层）。
        #   content 内容 → 对应层的池，影响下次生成的内容
        #   context 背景 → 对撞 / 元的上下文，影响观感，不改问题
        #   self    自我 → 元 DGTF 的"我是谁"，影响整个语气与姿态
        # 用户 2026-09-25 定案：默认全开。
        "channels": ["content", "context", "self"],
        # 纯工程上限（不是机制）：自我通道累积几层 / 形状喂几条 / 截多少字
        "self_layers": 4,
        "shape_items": 6,
        "shape_chars": 900,
    },
}


def _deep_merge(base, override):
    r = dict(base)
    for k, v in override.items():
        if k in r and isinstance(r[k], dict) and isinstance(v, dict):
            r[k] = _deep_merge(r[k], v)
        else:
            r[k] = v
    return r


def load_config(path: str) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if HAS_YAML and Path(path).exists():
        with open(path, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        cfg = _deep_merge(cfg, user_cfg)
    return cfg


# ============================================================
# 主入口
# ============================================================
def main():
    parser = argparse.ArgumentParser(description=f"元 DGTF v{__version__}")
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--route", default="0,1,both,all",
                        help="走哪些入口，逗号分隔。默认 0,1,both,all")
    parser.add_argument("--keep", default="",
                        help="保留模式。如 '0:none,1:amps'。默认全留")
    parser.add_argument("--channels", default="",
                        help="回来的通道，逗号分隔：content/context/self。"
                             "默认全开；写 none 表示全关。"
                             "（历史只在被选择回来时参与）")
    parser.add_argument("--rounds", type=int, default=1,
                        help="每层走几圈。探针回归决定下一圈的种子；"
                             "系统不判断该不该再来一圈，这是你的选择")
    parser.add_argument("--no-self-check", action="store_true",
                        help="关闭 self-check")
    parser.add_argument("--quiet", action="store_true", help="关闭 verbose")
    parser.add_argument("--debug", action="store_true", help="调试日志")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    for n in ("httpx", "httpxcore", "openai", "urllib3"):
        logging.getLogger(n).setLevel(logging.WARNING)

    cfg = load_config(args.config)
    if args.quiet:
        cfg["output"]["verbose"] = False
    if args.no_self_check:
        cfg["output"]["self_check"] = False

    channels = None
    if args.channels:
        raw = [x.strip() for x in args.channels.split(",") if x.strip()]
        if raw == ["none"]:
            channels = []
        else:
            channels = [MemoryChannel.check(x) for x in raw]

    route = [x.strip() for x in args.route.split(",") if x.strip()]
    keep = {}
    if args.keep:
        for piece in args.keep.split(","):
            if ":" in piece:
                k, v = piece.split(":", 1)
                keep[k.strip()] = v.strip()

    meta = MetaDGTF(cfg)

    if args.question:
        question = " ".join(args.question)
    else:
        try:
            question = input("你问> ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if not question:
            return

    print(f"\n{'═'*60}")
    print(f"元 DGTF · {question}")
    print(f"{'═'*60}")
    print(f"路由：{' → '.join(route)}")
    if keep:
        print(f"保留：{keep}")
    print(f"反漂亮约束：开")
    print(f"self-check：{'开' if cfg['output']['self_check'] else '关'}")
    print(f"每层圈数：{args.rounds}"
          f"{'（>1 时：上一圈的探针作为下一圈的种子）'
             if args.rounds > 1 else ''}")
    ch = channels if channels is not None else cfg["memory"].get(
        "channels", ["content", "context", "self"])
    print(f"回来通道：{'、'.join(ch) if ch else '全关（历史不参与本次）'}")
    print(f"{'═'*60}")

    result = meta.run(question, route=route, keep=keep,
                      rounds=args.rounds, channels=channels)

    print(f"\n{'═'*60}")
    print(f"完成 | {result['llm_calls']} 次 LLM | "
          f"{result['llm_tokens']} tokens")
    n_err = sum(len(v.get("errors", []))
                for v in result["views"].values())
    if n_err:
        print(f"⚠️  {n_err} 条失败记录（已写入输出；是没跑出来，不是未生）")
    print(f"{'═'*60}")

    save_result(result, cfg["output"]["save_dir"])


if __name__ == "__main__":
    main()
