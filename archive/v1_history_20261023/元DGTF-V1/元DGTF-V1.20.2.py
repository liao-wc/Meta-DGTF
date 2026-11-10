#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF · v1.20.2

（本文件基线 = 元DGTF-V1.19.py，机制版本对齐 __version__ = 1.20.2。
  下面 v1.0→v1.5 的历史演进按原样保留，v1.16 之后的机制改动见 __version__ 处注释
  与 docs/元DGTF整体框架.md §零清单。）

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

v1.16 之后的主线（详见 __version__ 处注释与 docs/元DGTF整体框架.md）：
    v1.17  三通道记忆 + 锚点喂形状 + 选留到条
    v1.19  四入口并列（0/1/both/all）+ MetaDGTF 调度器
    v1.20  一次运行多轮：探针先生发再筛、hard_max=12、圈间停止（连续 2 轮无新 &
           或无线头，近似 ≥0.75 算无新增）、三轮角色（摊开/深入/收束）、跨圈合并
    v1.20.1 有新增 ≠ 有推进：新增与近 round_window 圈比（不与全池比）；
           翻回老地方 / 池在长判断没动；清算与停止分开（closure_reason）
    v1.20.2 翻回老地方下沉到 & 沉淀入池前（drop_rehashes，入池前就挡）；
           元层按层收紧（per_entry.all.stable_layers=2）；
           四象限未对齐 = unaligned（合法结果，不是故障）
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


__version__ = "1.20.2"  # v1.17 三通道记忆 + 锚点喂形状 + 选留到条
                      # v1.17.1 上游池真正进入 both / all 的展开（msg 98）
                      # v1.20.1 圈间停止两个补丁（2026-09-25 实测二暴露，用户定案"都上"）：
                      #   A. 新增判定与**近 round_window 圈**比，不与全池比
                      #      （旧判据被"每圈换个说法"骗过：研究层跑满 12 圈）
                      #   B. **有新增 ≠ 有推进**：① 翻回老地方（与窗口外老条目
                      #      ≥ rehash_similarity，阈值比"近似"低一档）
                      #      ② 池在长、判断没动（生命周期本圈无任何动作）
                      #   另：清算与停止**分开**——meta_unsettled /
                      #      soft_max_unsettled 不再占 `stop_reason`，单列
                      #      `closure_reason`（元层的停是"该不消解的都定了
                      #      不消解"，不是"吸收完了"）
                      # v1.20 多轮（用户 2026-09-25 定案，对照"一次运行多轮"设计）：
                      #   ① 探针**先生发再筛**：生发（msg 6）保留，再按三标准
                      #      （最有张力 / 最贴近问题 / 没被问过）**三入口各推一条**
                      #      筛出 ≤3 条作下一圈重点；不足不凑；纯规则不调 LLM
                      #   ② 默认跑到**停止条件触发**，hard_max 6 → 12（只兜底）
                      #   ③ 停止条件**两套并存**：圈间（连续 2 轮无新 & 或
                      #      无线头新增，近似也算无新增）+ 层末三条（产物相似 /
                      #      悬置稳定 / 空转·无新张力·无新元决策）
                      #   ④ 三轮各有形状：摊开 → 深入 → 收束（第 4 轮起仍"深入"）
                      #   ⑤ 最终 view = **全轮次**候选 / & / 线头合并去重
                      #   ⑥ 留痕补齐：跑满 hard_max 写「体力耗尽」；新增
                      #      `rounds_run`（实际圈数）与 `roles_run`（各圈角色）
                      # v1.18 探针强制目标软方向 + 未触及 + 关键词 + ignored_targets
                      # v1.19 三层递归蓝图（docs/三层递归蓝图.md）：
                      #   第一步 · 修行：主动悬置 suspensions（决定，可永久 active）
                      #             + 螺旋停止（产物相似 / 悬置稳定 / 连续空转）
                      #             + 硬约束「至少碰一个」
                      #   第二步 · 研究：延迟债务 deferrals（债务，必须清算）
                      #             + escalation 立刻挪单向 + 终局清算 + 覆盖率
                      #   第三步 · 对撞：张力悬置 duel_suspensions（quadrant）
                      #             + 四象限对齐 + 极性/悬置两独立字段 + 悬置总览
                      #   第四步 · 元：读三子层悬置 + all池=总池（推翻 msg 94 元池独有）
                      #   回改 · 四象限进对撞**展开**（不只进探针）
                      #        · 研究债务**必须有理由**（无理由不入池）
                      #        · 悬置稳定 = **连续 N 层同一批**决定
                      #          （confirmed_layers + _same_batch + _turn_stable，
                      #           修行/对撞共用）
                      #        · 极性判据语义层→决策层（推翻 msg 128 §二 的
                      #          「已对齐/未对齐」，降级为只用来找材料）
                      #   元层标准 ·「元层 = 三个子 DGTF 再做一次 DGTF」，所以它也要有
                      #          自己的一套：view 六段式（含独有的「与完整相处的
                      #          新姿态」）/ 悬置措辞「决定不消解」/ 停止第三条
                      #          「无新元决策」/ 闭环清算（未交代 → meta_unsettled）
                      #   输入锚定 · 对撞/元的输入都要**锚定问题**：锚点块在最前，
                      #          明写「上游 view / 四象限 / 上游池都是同一个问题的
                      #          不同切面，只提供角度，不改写问题」
                      #        · **对撞读修行和研究的池**（推翻蓝图 §十「不读池」）
                      #   调度 · 四个入口**并列**（同一个 DGTF 类的四个实例），
                      #          元 DGTF（MetaDGTF）是**调度器**不是第五层：
                      #          route 顺序被尊重 / 每层可单独给圈数 /
                      #          依赖是数据依赖（不满足→如实跳过并写原因）/
                      #          调度留痕进 result["dispatch"] 与落盘
                      # v1.20.2（用户 2026-09-25 定案）：
                      #   · 「翻回老地方」**下沉到 & 沉淀**（入池前就挡）——
                      #     `drop_rehashes`，被挡的进 `view.rehashed` 留痕；
                      #     原补丁 B① 删除（入池前那一挡完全覆盖它）
                      #   · **按层覆盖参数** `_spiral_for` + `spiral.per_entry`，
                      #     元层 stable_layers 3 → 2（元层要单独收紧）
                      #   · 四象限「**未对齐是合法结果**」——档位名 failed →
                      #     unaligned。实测最高配对 0.18，不是阈值问题，是
                      #     表征问题，且语义上就不该对齐（两种判断）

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

# v1.19 调度：四个入口**并列**——它们都是同一个 DGTF 类的实例，
# 各自一套标准、各自一条螺旋、各自一个池。没有谁凌驾于谁之上。
# 元 DGTF（MetaDGTF）不是第五层，是**调度器**：它决定跑哪些、按什么顺序、
# 各跑几圈、留什么、开哪些通道。
#
# 依赖是**数据依赖**，不是层级：对撞要读修行/研究的 view，所以那两个得先跑；
# 元层要读上游的 view+池，至少要两个上游。**顺序由调度定，不由层级定。**
_ENTRY_DEPS = {"0": (), "1": (), "both": ("0", "1"), "all": ()}
# 元层最少要几个上游 view（其余入口无此要求）
_ENTRY_MIN_UPSTREAM = {"0": 0, "1": 0, "both": 0, "all": 2}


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
        "结论可以是开放的——它停在哪里，就说到哪里。\n"
        "\n"
        "v1.19 四段式（docs/三层递归蓝图.md §一）：\n"
        "一、这一路看到了什么（3-5 句）\n"
        "二、哪些还没看清（3-5 条）——只写两类：\n"
        "   悬空线头（不知道下一步往哪走）、& 印记（碰到了但撞不动）。\n"
        "   不要写「决定不碰」的（那些在第三段）。\n"
        "三、★ 我决定不碰什么，为什么——逐条写主动悬置。\n"
        "   每条：不碰什么 + 为什么 + 保持了多久 + 状态(active/stable)。\n"
        "   如果某个悬置被撤回了，也要写：什么被撤回了 + 为什么撤回。\n"
        "   ★ 关键区分：「没看清」是不知道，「撞不动」是过不去，\n"
        "     「决定不碰」是看清了、可以碰、但选择不碰。第三段只写第三种。\n"
        "   ★ 语气：**这是一个决定，不是一个遗憾。**\n"
        "     不要写「我没能做到」「我遗憾没有碰」。\n"
        "四、与问题相处的姿态（一段话）"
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
        "【本层 0/1 的含义】\n"
        "【属性】已由展开来源确定，不用你判：\n"
        "  阴视角（没对上/张力）→ 0，阳视角（已对上/共鸣）→ 1。\n"
        "  真的各自成立、不可通约的情况，放到位置里用 both 表达。\n"
        "【位置】= 极性。判据在**决策层**，不在语义层（蓝图 §三）：\n"
        "  问的是「这条产物对它涉及的那条悬置分歧，是怎么裁决的」：\n"
        "    「不该碰」→ 偏 0\n"
        "    「必须碰」→ 偏 1\n"
        "    「视条件」→ 偏 both\n"
        "  也就是：该不该碰，不是对没对上。\n"
        "  ⚠️ msg 128 §二 的「已对齐 / 未对齐」是**语义层**判据，\n"
        "     蓝图 §三 已把它从对撞的极性上挪走——对撞的 0/1 是裁决，不是描述。\n"
        "     （语义层的「未对齐处」只用来**找材料**，归展开那一步；\n"
        "       不用来定极性。）\n"
        "【重要 · 两个独立的问题】\n"
        "- 属性说的是这条产物从哪一面长出来；位置说的是它怎么裁决。\n"
        "  本性共鸣（属性=1），完全可能被裁决为「不该碰」（位置=0）；\n"
        "  本性张力（属性=0），完全可能被裁决为「必须碰」（位置=1）。\n"
        "- 属性与位置一致是常态，不一致才是 &。\n"
        "both 只在真的「视条件」时才用，不是逃避判断。"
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


def _sim_ratio(a: str, b: str) -> float:
    """相似度**数值**（0.0–1.0）。v1.20 探针筛选要排序，布尔不够用。

    与 `_similar` 同一套口径（关键词交集 / 较大一方），只是不砍阈值。
    """
    a = (a or "").strip()
    b = (b or "").strip()
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if min(len(a), len(b)) <= 8:
        return 1.0 if (a in b or b in a) else 0.0
    ka, kb = _kw(a), _kw(b)
    if not ka or not kb:
        return 0.0
    return len(ka & kb) / max(len(ka), len(kb))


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
# v1.19 主动悬置：生命周期（docs/三层递归蓝图.md §一 / §五）
# ============================================================
SUSPENSION_STATUS = ("active", "stable", "resolved", "revoked")
SUSPENSION_REASON_TYPES = ("explicit", "intuitive")


def _same_batch(a: List[str], b: List[str], thr: float) -> bool:
    """两批悬置决定是否"同一批"（蓝图 §一 停止条件 2 的"同一批"）。

    不是逐条比，是**批与批**比：重合条数 / 两批中较大的一批 ≥ thr。
    """
    if not a or not b:
        return False
    m = sum(1 for t in a if any(_similar(t, u, 0.85) for u in b))
    return m / max(len(a), len(b)) >= thr


def drop_rehashes(items: List[dict], existing: List[dict],
                  cfg: dict) -> Tuple[List[dict], List[dict]]:
    """入池前挡「翻回老地方」（v1.20.2，用户 2026-09-25 定案）。

    与池里**已有**条目相似 ≥ `rehash_similarity`（默认 0.6）的，算
    「换个说法再说一遍同一件事」——不入池，也不进跨圈合并。

    为什么阈值比"近似"（`new_item_similarity` 0.75）**低**、也比池内去重
    （0.9）低：那两个挡的是"几乎一样"。0.6~0.9 这段是漏网的——
    换了说法、躲过近似判定，但同源。实测三：研究层只跑 3 圈，8 条 & 里
    仍有 4 条是这种（50% 冗余）；而那 3 圈是圈间停止**已经拦过**的。

    原来的做法（补丁 B①）是圈末拿"已经进了池的"条目与老条目比，
    那时东西已经在池里了，只能事后判"这一圈不算推进"。现在挪到入池前。

    返回 `(kept, dropped)`；dropped 每项带 `same_as` 指向池里那条原话。
    """
    thr = float(cfg.get("rehash_similarity", 0.6))
    if thr <= 0:
        return list(items), []
    seen = [str(x.get("desc", "")) for x in existing]
    kept: List[dict] = []
    dropped: List[dict] = []
    for it in items:
        d = str(it.get("desc", "")).strip()
        if not d:
            continue
        hit = next((x for x in seen if _similar(d, x, thr)), "")
        if hit:
            dropped.append({"desc": d, "same_as": hit})
        else:
            kept.append(it)
            seen.append(d)   # 本圈内也按同一口径去重
    return kept, dropped


def _spiral_for(config: dict, entry: str) -> dict:
    """某一层的**有效** spiral 配置 = 全局 spiral ⊕ per_entry[entry]。

    v1.20.2（用户 2026-09-25 定案「元层要收紧」）：四层并列，参数没理由
    完全一样——但覆盖的只是**数值**，三条停止条件与判据口径一律不变。

    元层（all）为什么单独收紧：它面对的"悬置面"比对撞窄（"哪类张力不消解"
    就那么几类），同一批决定稳定得更快，却和修行共用 `stable_layers=3`，
    结果实测跑到 8 圈（V1.20 是 5 圈）——上游池变小反而更长，多跑的都是
    在等一个本来早就成立的状态。
    """
    sp = dict(config.get("spiral") or {})
    over = (sp.get("per_entry") or {}).get(entry) or {}
    sp.update(over)
    sp.pop("per_entry", None)
    return sp


def _turn_stable(items: List[dict], layer: int, cfg: dict) -> int:
    """转稳：**连续 N 层同一批 target 相似的悬置决定**（蓝图 §一 停止条件 2）。

    ⚠️ 不是"一条悬置活够 N 层"。蓝图说的是**每层都重新做出了同一批决定**：
      - 这条悬置在连续 N 层的每一层都被提出或主动确认（`confirmed_layers`
        连续覆盖 [layer-N+1, layer]）；
      - 且这 N 层各自的"这批决定"彼此相似（同一批，不是零散重合）。

    修行的悬置是"决定"，要每层重新做一次才算数——沉默不算保持。
    """
    need = int(cfg.get("stable_layers", 3))
    thr = float(cfg.get("batch_similarity", 0.6))
    span = list(range(layer - need + 1, layer + 1))
    if span[0] < 1:
        return 0

    def batch_of(l: int) -> List[str]:
        return [x.get("target", "") for x in items
                if l in (x.get("confirmed_layers") or [])]

    cur = batch_of(layer)
    if not cur:
        # 这一层没有任何决定被重新做出 → 姿态不算静止
        return 0
    for l in span[:-1]:
        if not _same_batch(batch_of(l), cur, thr):
            return 0

    n = 0
    for x in items:
        if x.get("status") != "active":
            continue
        cl = x.get("confirmed_layers") or []
        if all(l in cl for l in span):
            x["status"] = "stable"
            x["stable_since"] = layer
            n += 1
    return n


def update_suspensions(pool, view, layer: int, cfg: dict) -> dict:
    """一层跑完后，按蓝图 §五 更新 `pool.suspensions` 的生命周期。

    五种流转：
      新增   view.suspensions      → active（去重：同一 target 已有未结束的悬置则跳过）
      保持   view.reconfirmations  → 更新 last_confirmed_layer
      撤回   view.revocations      → status=revoked + revoke_reason
      解决   view.engagements 碰到的 active/stable → status=resolved
      转稳   提出后 ≥ stable_layers 且每层都被确认 → status=stable

    ⚠️ 蓝图 §六 底线：**悬置不打分**。这里只有状态流转，没有任何"质量分"。
    ⚠️ 悬置可永久 active（修行的悬置是决定，不是债务——和研究 deferrals 不同）。
    """
    stats = {"new": 0, "confirmed": 0, "revoked": 0,
             "resolved": 0, "stable": 0}
    need = int(cfg.get("stable_layers", 3))

    # 1. 新增
    for s in (view.suspensions or []):
        target = str(s.get("target", "")).strip()
        if not target or len(target) < 4:
            continue
        if any(_similar(target, x.get("target", ""), 0.85)
               and x.get("status") in ("active", "stable")
               for x in pool.suspensions):
            continue
        rt = str(s.get("reason_type", "explicit")).lower()
        if rt not in SUSPENSION_REASON_TYPES:
            rt = "explicit"
        pool.suspensions.append({
            "id": f"s_{len(pool.suspensions) + 1:03d}",
            "target": target[:200],
            "reason": str(s.get("reason", ""))[:200],
            "reason_type": rt,
            "layer": layer,
            "last_confirmed_layer": layer,
            # 蓝图 §一 停止条件 2：转稳看的是**连续哪几层**重新做了这个决定
            "confirmed_layers": [layer],
            "status": "active",
            "revoked_at": None,
            "revoke_reason": "",
            "resolved_at": None,
            "stable_since": None,
            "needs_review": False,
        })
        stats["new"] += 1

    # 2. 确认（沉默不是保持，主动确认才是保持）
    ok_ids = {str(r.get("suspension_id", "")) for r in (view.reconfirmations or [])}
    ok_targets = [str(r.get("target", "")) for r in (view.reconfirmations or [])]
    for x in pool.suspensions:
        if x["status"] not in ("active", "stable"):
            continue
        if x["id"] in ok_ids or any(_similar(x["target"], t, 0.85)
                                    for t in ok_targets if t):
            x["last_confirmed_layer"] = layer
            cl = x.setdefault("confirmed_layers", [])
            if layer not in cl:
                cl.append(layer)
            stats["confirmed"] += 1

    # 3. 撤回
    for r in (view.revocations or []):
        sid = str(r.get("suspension_id", ""))
        tgt = str(r.get("target", ""))
        for x in pool.suspensions:
            if x["status"] not in ("active", "stable"):
                continue
            if x["id"] == sid or (tgt and _similar(x["target"], tgt, 0.85)):
                x["status"] = "revoked"
                x["revoked_at"] = layer
                x["revoke_reason"] = str(r.get("reason", ""))[:200]
                stats["revoked"] += 1

    # 4. 解决：本层 engagements 碰到了某个未结束的悬置
    eng = [str(e.get("target", "")) for e in (view.engagements or [])]
    for x in pool.suspensions:
        if x["status"] not in ("active", "stable"):
            continue
        if any(_similar(x["target"], e, 0.8) for e in eng if e):
            x["status"] = "resolved"
            x["resolved_at"] = layer
            stats["resolved"] += 1

    # 5. 转稳：连续 N 层同一批 target 相似的悬置决定（蓝图 §一 停止条件 2）
    stats["stable"] = _turn_stable(pool.suspensions, layer, cfg)

    # 6. 长期未确认 → 软标记（不改 status，只提醒下一层复核）
    for x in pool.suspensions:
        if x["status"] == "active" and (layer - x["last_confirmed_layer"]) >= need:
            x["needs_review"] = True

    return stats


# ------------------------------------------------------------
# v1.19 研究层：延迟债务（docs/三层递归蓝图.md §二）
# ------------------------------------------------------------
DEFERRAL_STATUS = ("deferred", "handled", "escalated", "dropped")
# revisit_condition 的无效词：这些等于"没有回访条件"（蓝图 §二）
_BAD_REVISIT = ("以后", "适当时机", "待定", "稍后", "再说", "看情况")


def _valid_revisit(cond: str) -> bool:
    c = (cond or "").strip()
    if len(c) < 4:
        return False
    return not any(b in c for b in _BAD_REVISIT)


def coverage_of(pool, cfg: dict) -> float:
    """可判定子问题的覆盖率（蓝图 §二）。

    answered → 全额；deferred → 0.2 部分分（"识别到"≠"没意识到"）；
    其余 → 0。分母只算 decidability == "decidable" 的子问题。
    """
    subs = [s for s in pool.sub_questions
            if s.get("decidability") == "decidable"]
    if not subs:
        return 1.0
    tot = sum(float(s.get("weight", 1.0)) for s in subs)
    if tot <= 0:
        return 1.0
    cov = 0.0
    deferred_ids = {d.get("sub_id") for d in pool.deferrals
                    if d.get("status") == "deferred"}
    for s in subs:
        w = float(s.get("weight", 1.0))
        if s.get("status") == "answered":
            cov += w
        elif s.get("id") in deferred_ids:
            cov += w * 0.2
    return cov / tot


def deferred_ratio_of(pool) -> float:
    """延迟债务占比（蓝图 §二 反躺平：>0.6 → 强制下层处理一个）。

    分母 = decidability == "decidable" 的子问题数；
    分子 = 其中被 deferred（status=="deferred"）的个数。
    """
    subs = [s for s in pool.sub_questions
            if s.get("decidability") == "decidable"]
    if not subs:
        return 0.0
    deferred_ids = {d.get("sub_id") for d in pool.deferrals
                    if d.get("status") == "deferred"}
    n = sum(1 for s in subs if s.get("id") in deferred_ids)
    return n / len(subs)


def update_deferrals(pool, view, layer: int, cfg: dict) -> dict:
    """一层跑完后更新 `pool.deferrals`（蓝图 §二）。

    和研究模式绑定：**必须有 revisit_condition**，且**不能永久 deferred**。
      新增   view.deferrals      → deferred（无有效回访条件 → 丢弃）
      保持   view.reconfirmations → 更新 last_reconfirmed_layer
      清偿   view.resolutions     → handled
      升级   view.escalations     → 该 sub 从 decidable 挪到 undecidable（单向！），
                                  其名下 deferred → escalated，并留痕
      回答   view.engagements     → 对应 sub_question.status = answered
    """
    stats = {"new": 0, "confirmed": 0, "handled": 0,
             "escalated": 0, "answered": 0, "invalid": 0}
    sub_by_id = {s.get("id"): s for s in pool.sub_questions}

    # 0. 先处理 escalation（立刻挪、单向）——它会影响后面的归属判断
    for e in (view.escalations or []):
        sid = e.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is None or sq.get("decidability") == "undecidable":
            continue
        frm = sq.get("decidability", "decidable")
        sq["decidability"] = "undecidable"
        pool.escalations.append({
            "sub_id": sid, "question": sq.get("question", ""),
            "from": frm, "to": "undecidable", "layer": layer,
            "reason": str(e.get("reason", ""))[:200],
            "note": "立刻挪、单向不可逆（蓝图 §二）",
        })
        stats["escalated"] += 1
        # 该 sub 名下的 deferred 一起升级
        for d in pool.deferrals:
            if d.get("sub_id") == sid and d.get("status") == "deferred":
                d["status"] = "escalated"
                d["resolved_at"] = layer
                d["resolution_reason"] = "因分类变更（escalation）"

    # 1. 新增（必须有有效 revisit_condition）
    for d in (view.deferrals or []):
        sid = d.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is None:
            continue
        cond = str(d.get("revisit_condition", "")).strip()
        if not _valid_revisit(cond):
            # "以后""稍后"这种 = 没有回访条件 → 不是债务，是甩锅，丢弃
            stats["invalid"] += 1
            continue
        # 蓝图 §二 硬分界：研究 **必须有理由**（修行才允许 intuitive 无理由）。
        # 没理由的延迟不是"欠着"，是没想清楚——不欠账就不入池。
        reason = str(d.get("reason", "")).strip()
        if len(reason) < 4:
            stats["invalid"] += 1
            continue
        if any(x.get("sub_id") == sid and x.get("status") == "deferred"
               for x in pool.deferrals):
            continue
        pool.deferrals.append({
            "id": f"d_{len(pool.deferrals) + 1:03d}",
            "sub_id": sid,
            "sub_question": sq.get("question", "")[:200],
            "reason": str(d.get("reason", ""))[:200],
            "revisit_condition": cond[:120],
            "layer": layer,
            "last_reconfirmed_layer": layer,
            "status": "deferred",
            "resolved_at": None,
            "resolution_reason": "",
        })
        stats["new"] += 1

    # 2. 保持（沉默不是保持，主动确认才是）
    ok = {str(r.get("deferral_id", "")) for r in (view.reconfirmations or [])}
    for x in pool.deferrals:
        if x["status"] == "deferred" and x["id"] in ok:
            x["last_reconfirmed_layer"] = layer
            stats["confirmed"] += 1

    # 3. 清偿
    done = {str(r.get("deferral_id", "")): str(r.get("how", "")).strip()
            for r in (view.resolutions or [])}
    for x in pool.deferrals:
        if x["status"] == "deferred" and x["id"] in done:
            x["status"] = "handled"
            x["resolved_at"] = layer
            x["resolution_reason"] = done[x["id"]] or "已清偿"
            stats["handled"] += 1

    # 4. 回答（engagements 的 sub_id → answered）
    for e in (view.engagements or []):
        sid = e.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is not None and sq.get("status") != "answered":
            sq["status"] = "answered"
            stats["answered"] += 1
        # 被回答的 sub，其 deferred 视为清偿
        for x in pool.deferrals:
            if x.get("sub_id") == sid and x["status"] == "deferred":
                x["status"] = "handled"
                x["resolved_at"] = layer
                x["resolution_reason"] = "对应子问题被直接回答"
                stats["handled"] += 1

    return stats


def settle_deferrals(pool, layer: int) -> dict:
    """研究停止前的**终局清算**（蓝图 §二）。

    所有仍 deferred 的项必须变成 handled / escalated / dropped 之一，不能留悬案。
    ⚠️ 简化（可推翻）：这里用**确定性兜底**——剩余项一律标 `dropped`，
    理由如实写"研究停止时未清算"。蓝图原意是让 LLM 逐项给交代
    （handled / escalated / dropped 三选一），那需要额外一次调用，留待后续。
    """
    left = [d for d in pool.deferrals if d["status"] == "deferred"]
    for d in left:
        d["status"] = "dropped"
        d["resolved_at"] = layer
        d["resolution_reason"] = "研究停止时未清算（终局清算兜底）"
    return {"clean": not left, "leftover": len(left)}


# ------------------------------------------------------------
# v1.19 对撞层：悬置张力（docs/三层递归蓝图.md §三）
# ------------------------------------------------------------
DUEL_QUADRANT = {
    "both":   "① 都碰",
    "rhythm": "② 修行碰·研究拖",
    "stance": "③ 修行悬置·研究碰",
    "nature": "④ 都不碰",
}
# ③ 最尖锐（姿态张力）优先（蓝图 §三），其余按序
_QUADRANT_ORDER = ("stance", "nature", "rhythm", "both")


def _align_suspensions_and_deferrals(practice_pool, research_pool,
                                     cfg: Optional[dict] = None) -> dict:
    """四象限对齐（蓝图 §三）：修行 suspensions × 研究 deferrals 对齐。

    修行侧 disposition：碰（engagements 累积） vs 悬置（suspensions）
    研究侧 disposition：碰（sub_questions answered） vs 拖（deferrals）

      ① 都碰        → 共识，是背景，不是张力
      ② 修行碰 研究拖 → 节奏张力
      ③ 修行悬置 研究碰 → 姿态张力（最尖锐，优先）
      ④ 都不碰      → 性质张力（永久决定 vs 待清算债务）

    匹配阈值 0.7（蓝图 §三）。匹配率低 → `unaligned`，回退纯语义对撞。

    ⚠️ **未对齐是合法结果，不是失败**（用户 2026-09-25 定案）。
    原本这个档位叫 `failed`、措辞是"对齐失败"，那是把它当故障看。实测三次
    都是 0%，查下去才发现：两侧判的**根本不是同一件事**——
      修行侧判**性质**："不可观测 / 无法估计" → 永久不可判定
      研究侧判**条件**："须先确定 X 才谈得上 Y" → 暂缓，将来可定
    例：修行悬置「幸存者偏差不可估计」与研究债务「设计实验随机分配资源量」
    语义上强相关（一个想测、一个说测不了），但字面相似度 **0.00**
    （词袋数共现词，抓不到这种"断言—反驳"关系）。全局最高配对只有 0.18，
    降阈值到 0.3 也一样 0 命中——**这不是阈值问题，是表征问题，
    而且语义上就不该对齐**。
    所以：不给它开绿灯（不降阈值、不引入 LLM 判对齐），
    只把"未对齐"说成"未对齐"。
    """
    practice_susp = [s for s in practice_pool.suspensions
                     if s.get("status") in ("active", "stable", "resolved")]
    practice_eng = list(practice_pool.engagements)
    research_def = list(research_pool.deferrals)
    research_answered = [s for s in research_pool.sub_questions
                         if s.get("status") == "answered"]

    p_aspects = [(str(s.get("target", "")).strip(), "悬置")
                 for s in practice_susp] + \
                [(str(e.get("target", "")).strip(), "碰")
                 for e in practice_eng]
    r_aspects = [(str(d.get("sub_question", "")).strip(), "拖")
                 for d in research_def] + \
                [(str(s.get("question", "")).strip(), "碰")
                 for s in research_answered]

    quadrants = []
    used_r = set()
    for pt, pd in p_aspects:
        if not pt:
            continue
        for i, (rt, rd) in enumerate(r_aspects):
            if i in used_r or not rt:
                continue
            if _similar(pt, rt, 0.7):
                used_r.add(i)
                if pd == "碰" and rd == "碰":
                    q = "both"
                elif pd == "碰" and rd == "拖":
                    q = "rhythm"
                elif pd == "悬置" and rd == "碰":
                    q = "stance"
                else:  # 悬置 + 拖
                    q = "nature"
                quadrants.append({
                    "aspect": pt[:120],
                    "quadrant": q,
                    "practice": pd,
                    "research": rd,
                    "practice_target": pt[:120],
                    "research_target": rt[:120],
                })
                break

    p_n = len([1 for pt, _ in p_aspects if pt])
    r_n = len([1 for rt, _ in r_aspects if rt])
    denom = max(p_n, r_n, 1)
    match_rate = len(quadrants) / denom

    # v1.20.2："failed" → "unaligned"（用户 2026-09-25 定案：两种判断，
    #   未对齐是合法结果）。见函数 docstring。
    if match_rate < 0.1:
        quality = "unaligned"
    elif match_rate < 0.3:
        quality = "low"
    else:
        quality = "ok"

    quadrants.sort(key=lambda x: _QUADRANT_ORDER.index(x["quadrant"]))

    return {"quality": quality, "match_rate": round(match_rate, 3),
            "quadrants": quadrants}


def _quadrant_text(alignment: dict) -> str:
    """四象限对齐 → 文本（蓝图 §三 / §四：对撞**第 1 轮**的输入之一）。

    - 空的 / 已消费（consumed=True，第 1 轮之后）→ 空串
      （蓝图 §三「后续轮不再机械对齐」）
    - 未对齐 → 明说"两侧没有同一件事可对"，不硬凑假分歧
    """
    if not alignment or alignment.get("consumed"):
        return ""
    quadrants = alignment.get("quadrants", [])
    if not quadrants:
        return ""
    text = "\n".join(
        f"  - [{DUEL_QUADRANT.get(q['quadrant'], '?')}] {q['aspect']}"
        f"（修行{q['practice']} · 研究{q['research']}）"
        for q in quadrants)
    if alignment.get("quality") in ("unaligned", "failed"):
        text = ("（四象限未对齐：两侧没有同一件事可对（不是故障，是两种判断）"
                "——直接做纯语义对撞，不硬凑假分歧）\n" + text)
    return text


def update_duel_suspensions(pool, view, layer: int, cfg: dict) -> dict:
    """对撞悬置张力的生命周期（蓝图 §三，结构同修行 suspensions + quadrant）。

    与 `update_suspensions` 相同的五种流转，多两点：
      - 新悬置带 `quadrant`（四象限标签）
      - "解决"的触发源是 `adjudications`（裁决了这个张力 = 消解了它）
    """
    stats = {"new": 0, "confirmed": 0, "revoked": 0,
             "resolved": 0, "stable": 0, "adjudicated": 0}
    need = int(cfg.get("stable_layers", 3))

    # 1. 新增
    for s in (view.duel_suspensions or []):
        target = str(s.get("tension", "")).strip()
        if not target or len(target) < 4:
            continue
        if any(_similar(target, x.get("target", ""), 0.85)
               and x.get("status") in ("active", "stable")
               for x in pool.duel_suspensions):
            continue
        rt = str(s.get("reason_type", "explicit")).lower()
        if rt not in SUSPENSION_REASON_TYPES:
            rt = "explicit"
        q = str(s.get("quadrant", "")).strip()
        if q not in ("①", "②", "③", "④"):
            q = ""
        pool.duel_suspensions.append({
            "id": f"t_{len(pool.duel_suspensions) + 1:03d}",
            "target": target[:200],
            "reason": str(s.get("reason", ""))[:200],
            "reason_type": rt,
            "quadrant": q,
            "layer": layer,
            "last_confirmed_layer": layer,
            "confirmed_layers": [layer],
            "status": "active",
            "revoked_at": None,
            "revoke_reason": "",
            "resolved_at": None,
            "stable_since": None,
            "needs_review": False,
        })
        stats["new"] += 1

    # 2. 确认
    ok_ids = {str(r.get("suspension_id", ""))
              for r in (view.reconfirmations or [])}
    for x in pool.duel_suspensions:
        if x["status"] in ("active", "stable") and x["id"] in ok_ids:
            x["last_confirmed_layer"] = layer
            cl = x.setdefault("confirmed_layers", [])
            if layer not in cl:
                cl.append(layer)
            stats["confirmed"] += 1

    # 3. 撤回
    for r in (view.revocations or []):
        sid = str(r.get("suspension_id", ""))
        tgt = str(r.get("target", ""))
        for x in pool.duel_suspensions:
            if x["status"] not in ("active", "stable"):
                continue
            if x["id"] == sid or (tgt and _similar(x["target"], tgt, 0.85)):
                x["status"] = "revoked"
                x["revoked_at"] = layer
                x["revoke_reason"] = str(r.get("reason", ""))[:200]
                stats["revoked"] += 1

    # 4. 解决：本层裁决了某个张力（极性 = 裁决，回溯）
    adj = [str(a.get("tension", "")) for a in (view.adjudications or [])]
    for x in pool.duel_suspensions:
        if x["status"] not in ("active", "stable"):
            continue
        if any(_similar(x["target"], a, 0.8) for a in adj if a):
            x["status"] = "resolved"
            x["resolved_at"] = layer
            stats["resolved"] += 1

    # 5. 转稳（同修行：连续 N 层同一批决定，蓝图 §一 判据，§三 沿用）
    stats["stable"] = _turn_stable(pool.duel_suspensions, layer, cfg)

    # 6. 长期未确认
    for x in pool.duel_suspensions:
        if x["status"] == "active" and (layer - x["last_confirmed_layer"]) >= need:
            x["needs_review"] = True

    stats["adjudicated"] = len(view.adjudications or [])
    return stats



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
    # v1.19 升级：本层的悬置决定，带生命周期字段（见 Pool.suspensions）。
    suspensions: List[dict] = field(default_factory=list)
    # v1.19 本层碰了什么（蓝图 §一：硬约束"至少碰一个"，engagements 非空）。
    # 每项 {"target": "...", "how": "..."}
    engagements: List[dict] = field(default_factory=list)
    # v1.19 本层对上游悬置的确认 / 撤回（供 update_suspensions 用）
    reconfirmations: List[dict] = field(default_factory=list)
    revocations: List[dict] = field(default_factory=list)
    # v1.19 研究层：本层新提的延迟债务 / 升级 / 清偿（供 update_deferrals 用）
    deferrals: List[dict] = field(default_factory=list)
    resolutions: List[dict] = field(default_factory=list)
    escalations: List[dict] = field(default_factory=list)
    # v1.19 研究层：终局清算结果（clean / leftover）
    settlement: dict = field(default_factory=dict)
    # v1.19 对撞层：本层裁决的张力（极性） / 悬置的张力（quadrant）
    #   极性 = 对既有分歧的**裁决**（回溯）；悬置 = 对下一步的**决定**（前瞻）。
    #   两个独立字段——一个产物可同时判 0 且悬置某张力（蓝图 §三）。
    #   adjudications: [{tension, polarity(0|1|both), how}]
    #   duel_suspensions: [{tension, quadrant, reason, reason_type}]
    adjudications: List[dict] = field(default_factory=list)
    duel_suspensions: List[dict] = field(default_factory=list)
    # v1.19 元层：**闭环清算**结果（clean / unsettled）
    #   元层是终点，它对自己的要求是：对撞没消解的每一类张力，
    #   元层都要给出交代（裁决消解 / 决定不消解）——不允许静默挂起。
    meta_closure: dict = field(default_factory=dict)
    # v1.19 螺旋停止（蓝图 §一 三条路径）；空 = 未判
    stop_reason: str = ""
    # v1.20 **实际**跑了几圈（2026-09-25 实测发现的缺口：dispatch 只记"上限圈数"，
    #   事后看不出这一层到底走了几圈。停止理由 + 实际圈数才是一份完整留痕。）
    rounds_run: int = 0
    # v1.20 各圈的角色（摊开 / 深入 / 收束…），供落盘回看这一层是怎么走完的
    roles_run: List[str] = field(default_factory=list)
    # v1.20.1 **闭环 / 终局清算**的结果，**不进 stop_reason**。
    #   用户 2026-09-25 定案：元层机制是「整体 ≠ 局部之和，消解即取消 all」——
    #   所以元层**本来就不以"吸收完"停止**，闭环清算也不是三条螺旋停止条件之一。
    #   把 `meta_unsettled` 写进 stop_reason 会让"没吸收完"看起来像"走不动了"，
    #   两件事被混成一个词。各归各位：停止是停止，清算交代是清算交代。
    closure_reason: str = ""
    # v1.20.1 每圈的推进留痕（新增了几条、连续几轮没长、卡在哪一头）。
    #   只看 stop_reason 无法复现"它是怎么停的"——这是事后对账唯一的依据。
    round_log: List[dict] = field(default_factory=list)
    # v1.20.2 本圈**被挡在池外**的条目（翻回老地方：换个说法再说一遍）。
    #   每项 {desc, same_as, kind}。它们**不在** view.amps / view.threads 里，
    #   所以不会进池、不会进跨圈合并——留痕是为了看得见"这一圈想说什么、
    #   被谁挡住了"，否则读者会以为这圈真的什么都没长。
    rehashed: List[dict] = field(default_factory=list)
    idle: bool = False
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
        if v.engagements:
            lines.append("本层碰了的：")
            for e in v.engagements:
                lines.append(f"  - {e.get('target', '')}（{e.get('how', '')}）")
        if v.suspensions:
            lines.append("主动悬置（判断过、决定不碰）：")
            for s in v.suspensions:
                lines.append(
                    f"  - {s.get('target', '')}（{s.get('reason', '')}）"
                    f"[{s.get('status', '')}]")
        if v.deferrals:
            lines.append("延迟债务（暂缓，非悬置）：")
            for d in v.deferrals:
                lines.append(
                    f"  - {d.get('sub_question', '')}"
                    f"（回访：{d.get('revisit_condition', '')}）"
                    f"[{d.get('status', '')}]")
        if v.adjudications:
            lines.append("裁决的张力（极性，回溯）：")
            for a in v.adjudications:
                lines.append(
                    f"  - {a.get('tension', '')} → {a.get('polarity', '')}")
        if v.duel_suspensions:
            lines.append("悬置的张力（不解决什么分歧）：")
            for s in v.duel_suspensions:
                lines.append(
                    f"  - {s.get('target', '')}（{s.get('quadrant', '')}）"
                    f"[{s.get('status', '')}]")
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


def select_probe_focus(pool: "Pool", new_probes: List[dict],
                       new_threads: List[dict], key_terms: List[str],
                       anchor: str, cfg: dict) -> List[dict]:
    """v1.20 探针：**先生发，再筛**（用户 2026-09-25 定案）。

    生发那一半（msg 6「探针从池子生发」）原样保留；筛是后面新增的一步。

    三个入口各推一条，凑齐 `probe.select_n`（默认 3）。**不是加权求和**——
    加权会把三条标准磨平，最后选出来的三条长得一样。三个入口 = 三种视角各推一条：

      ① 最有张力 —— 与本层 & 印记关键词重合最多（& 是撞不动的，贴它最紧的最有张力）
      ② 最贴近问题 —— 与原始问题关键词（key_terms + 锚点）重合最多
      ③ 没被问过 —— 与池里**历史**条目的最大相似度最小（最新鲜的）

    不足 select_n 条**不凑**——「（无）」是合法结果（msg 135 动作四 允许空）。
    `select_n <= 0` = 不筛，全部探针进下一圈（回到 v1.19 行为）。

    ⚠️ 我的判断（可推翻）：筛选是**纯规则**，不调 LLM。三标准都能用
    `_kw` / `_sim_ratio` 算出来；让 LLM 再判一次，等于让它替系统决定
    「哪条更重要」——那是判断，不该由它做。
    """
    n = int((cfg.get("probe") or {}).get("select_n", 3))
    probes = [p for p in (new_probes or [])
              if str(p.get("question", "")).strip()]
    if n <= 0:
        return list(probes)

    items = []
    for p in probes:
        items.append({"text": str(p.get("question", "")).strip(),
                      "raw": p, "kind": "probe"})
    for t in (new_threads or []):
        d = str(t.get("desc", "")).strip()
        if d:
            # 池里的线头也能当重点——它是"没走完的方向"，不是自问。
            # link 如实标出来，expected_gain **不编**（编了就是替它打分）。
            items.append({"text": d, "kind": "thread",
                          "raw": {"question": d,
                                  "link": "（池里的线头）"}})
    if not items:
        return []

    amp_kw = set()
    for a in (pool.amps or []):
        amp_kw |= _kw(a.get("desc", ""), 6)
    q_kw = set(key_terms or []) | _kw(anchor or "", 8)

    # 历史 = 池里**本圈之前**就有的（本圈新生的跟自己比是 1.0，必须排除）
    hist = []
    for p in (pool.probes or []):
        q = str(p.get("question", "")).strip()
        if q and not any(_similar(q, str(x.get("question", "")), 0.9)
                         for x in probes):
            hist.append(q)
    for t in (pool.threads or []):
        d = str(t.get("desc", "")).strip()
        if d and not any(_similar(d, str(x.get("desc", "")), 0.9)
                         for x in (new_threads or [])):
            hist.append(d)

    def fresh(text):
        if not hist:
            return 1.0
        return 1.0 - max(_sim_ratio(text, h) for h in hist)

    picked: List[dict] = []
    picked_texts: List[str] = []

    def take(score_fn):
        """从还没被选走的里取该标准最高的一条；**分数为 0 就空着**，不凑。"""
        best, best_s = None, 0.0
        for it in items:
            if any(_similar(it["text"], t, 0.75) for t in picked_texts):
                continue
            s = float(score_fn(it) or 0)
            if best is None or s > best_s:
                best, best_s = it, s
        if best is not None and best_s > 0:
            picked.append(best)
            picked_texts.append(best["text"])

    # 顺序 = 三标准的优先级：先张力，再贴问题，再新鲜
    take(lambda it: len(_kw(it["text"], 12) & amp_kw))
    take(lambda it: len(_kw(it["text"], 12) & q_kw))
    take(lambda it: fresh(it["text"]))
    return [p["raw"] for p in picked[:n]]


@dataclass
class Pool:
    amps: List[dict] = field(default_factory=list)
    threads: List[dict] = field(default_factory=list)
    probes: List[dict] = field(default_factory=list)  # v1.16
    meta: List[str] = field(default_factory=list)
    # v1.19 主动悬置（docs/三层递归蓝图.md §一）。
    # 和线头（没走完）、&（撞不动）都不同：这是"看清了、可以碰、决定不碰"。
    # 每项：
    #   {id, target, reason, reason_type(explicit|intuitive), layer,
    #    last_confirmed_layer, status(active|stable|resolved|revoked),
    #    revoked_at, revoke_reason, resolved_at, stable_since}
    # ⚠️ 底线：悬置不打分、不被系统优化（蓝图 §六）。
    # v1.18 的 ignored 是它的简化前身，v1.19 升级为带生命周期的 suspensions。
    suspensions: List[dict] = field(default_factory=list)
    # v1.19 研究层（docs/三层递归蓝图.md §二）：
    #   sub_questions 螺旋开始前把问题分解成的可判定子问题
    #     [{id, question, weight, decidability(decidable|partial|undecidable),
    #       status(open|answered)}]
    #   deferrals 延迟债务（与修行 suspensions 不同：必须有 revisit_condition，
    #     且**不能永久 deferred**，停止前必须终局清算）
    #     [{id, sub_id, sub_question, reason, revisit_condition, layer,
    #       last_reconfirmed_layer, status(deferred|handled|escalated|dropped),
    #       resolved_at, resolution_reason}]
    #   escalations escalation 留痕（立刻挪、单向，蓝图 §二）
    sub_questions: List[dict] = field(default_factory=list)
    deferrals: List[dict] = field(default_factory=list)
    escalations: List[dict] = field(default_factory=list)
    # v1.19 对撞层（docs/三层递归蓝图.md §三）：
    #   duel_suspensions 对撞悬置的张力（结构同 suspensions，多 quadrant 字段）
    #     [{id, target, reason, reason_type, quadrant(①|②|③|④), layer,
    #       last_confirmed_layer, status(active|stable|resolved|revoked),
    #       revoked_at, revoke_reason, resolved_at, stable_since}]
    #   duel_alignment 四象限对齐留痕（第一轮算一次）
    #     {quality(ok|low|unaligned), match_rate, quadrants:[{aspect, quadrant,
    #       practice(碰|悬置), research(碰|拖), practice_target, research_target}]}
    duel_suspensions: List[dict] = field(default_factory=list)
    duel_alignment: dict = field(default_factory=dict)
    # v1.19 本层碰过的累积（供对撞层四象限对齐 / 悬置总览判断"碰 vs 悬置"）。
    #   每项 {target, how}（与 view.engagements 同构，但跨圈累积、去重）。
    engagements: List[dict] = field(default_factory=list)

    def merge(self, amps, threads, meta, probes=None, suspensions=None):
        # v1.16 第 4 个参数：探针入池（msg 2 L38「产物、&、线头、探针入池」）。
        # 探针和 & / 线头不是同一件事：& 是撞不动的，线头是没走完的，
        # 探针是这一圈带不走、但下一圈还能被拾起来的那句自问。
        # v1.19 第 5 个参数：**新增**的悬置入池。
        #   注意：悬置的生命周期（确认/撤回/解决/转 stable）不在这里改，
        #   那是 `_update_suspensions` 的活。这里只管"新来的，且 target 没重复"。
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
        for s in (suspensions or []):
            t = str(s.get("target", "")).strip()
            if not t:
                continue
            # 同一 target 已有未结束的悬置 → 不重复添加（蓝图 §五 去重 0.85）
            if any(_similar(t, x.get("target", ""), 0.85)
                   and x.get("status") in ("active", "stable")
                   for x in self.suspensions):
                continue
            self.suspensions.append(s)

    def to_dict(self) -> dict:
        return {"amps": self.amps, "threads": self.threads,
                "probes": self.probes, "meta": self.meta,
                "suspensions": self.suspensions,
                "sub_questions": self.sub_questions,
                "deferrals": self.deferrals,
                "escalations": self.escalations,
                "duel_suspensions": self.duel_suspensions,
                "duel_alignment": self.duel_alignment,
                "engagements": self.engagements}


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
    # v1.20 多轮的**角色**（用户定案：三轮不是同一个东西走三遍）。
    #   "摊开" / "深入" / "收束" —— 由调度器按圈号给，子 DGTF 只读。
    #   第 1 轮摊开（铺面）、第 2 轮深入（带筛出的重点往里）、第 3 轮收束（不再开新面）。
    #   ⚠️ 我的判断（可推翻）：第 4 轮起仍给"深入"——第 3 轮之后还没停，
    #   说明还有东西可走，那它就不是收束轮。
    round_role: str = ""
    round_no: int = 0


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
        bits += [f"  ⏸ {s.get('target', '')}"
                 for s in pool.suspensions[-limit:]
                 if s.get("status") in ("active", "stable")]
        # v1.19 元层：三个子层的悬置都要读得到（蓝图 §五 悬置总览的原料）。
        bits += [f"  ⏳ {d.get('sub_question', '')}（回访：{d.get('revisit_condition', '')}）"
                 for d in pool.deferrals[-limit:]
                 if d.get("status") == "deferred"]
        bits += [f"  ⚔️ {s.get('target', '')}（{s.get('quadrant', '')}）"
                 for s in pool.duel_suspensions[-limit:]
                 if s.get("status") in ("active", "stable")]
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

        # v1.20.2 入池前挡「翻回老地方」（用户 2026-09-25 定案：
        #   把补丁 B① 的判据**下沉到沉淀这一步**，入池前就挡）。
        #   被挡的**不进 view.amps / view.threads**——只在 view.rehashed 留痕。
        #   这样池、跨圈合并、落盘三处自动一致，不用在每个下游补一次排除。
        sp_he = _spiral_for(self.config, self.entry)
        amps, drop_a = drop_rehashes(amps, pool.amps, sp_he)
        threads, drop_t = drop_rehashes(threads, pool.threads, sp_he)
        view.rehashed = [dict(d, kind="&") for d in drop_a] + \
                        [dict(d, kind="线头") for d in drop_t]
        if view.rehashed:
            self.vp(f"   🚫 翻回老地方 {len(view.rehashed)} 条"
                    f"（换个说法再说一遍，入池前就挡）")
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
        # v1.19：悬置不走这里——它由 `update_suspensions(pool, view, layer, cfg)`
        # 统一管生命周期（新增/确认/撤回/解决/转稳），在 run_layer 里调用。
        pool.merge(amps, threads, meta, view.probes)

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
        # v1.20 多轮角色：摊开 / 深入 / 收束（由调度器按圈号给）
        role, rno = inp.round_role, inp.round_no
        if inp.is_base:
            return self._expand_from_question(
                inp.question, pool, anchor, seeds, role, rno)
        # v1.17.1：`upstream_pools` 在这里被真正消费（msg 98「三个 view + 三池」）。
        return self._expand_from_views(
            inp.upstream_views, pool, anchor, seeds, inp.context,
            inp.upstream_pools, role, rno)

    @staticmethod
    def _role_text(role: str, round_no: int = 0) -> str:
        """v1.20 多轮的角色提示（用户定案：三轮各有形状）。

        摊开 → 深入 → 收束。这不是"重复走三遍"，是三种不同的姿势：
        铺面 / 往里 / 收拢。角色**只提示姿势**，不规定内容、不限制条数。
        """
        if not role:
            return ""
        body = {
            "摊开": "这是本层的**第 1 轮 · 摊开**：先别急着深入，把能看见的面铺开。"
                    "广度优先——能摆出来的都摆出来，不必每条都追到底。",
            "深入": "这是本层的**深入轮**：面已经铺过，这一轮往里走。"
                    "带着上面给出的重点往深里去，不要重铺一遍已经铺过的面。",
            "收束": "这是本层的**收束轮**：不再开新面。把已经走到的收拢成形，"
                    "能定下来的定下来，开不了的就如实说此处未生。",
        }.get(role, "")
        if not body:
            return ""
        return (f"\n\n【本轮形状 · 第 {round_no} 轮 · {role}】\n{body}")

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
                              seeds=(), role="", round_no=0) -> List[Candidate]:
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
                f"【锚点重述】\n{anchor}\n"
                f"{self._role_text(role, round_no)}\n\n"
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
                           upstream_pools=(), role="",
                           round_no=0) -> List[Candidate]:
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
        # v1.19 上游的**池**（msg 98 + 用户 2026-09-25 定案）：
        #    all  输入 = 三个 view + 三池（msg 98 反复四次：元层读三池）
        #    both 输入 = 修行view + 研究view + 四象限 + **修行池 + 研究池**
        #      —— 用户推翻了蓝图 §十「对撞不读池」那一条。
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
                bits.append(self._pool_shape(p, f"[{tag}层针对本问题的沉淀]"))
            up_block = ("\n\n【上游层的池 · 同一问题下的各自沉淀】"
                        "（这些是上游各自留下的东西，是本层的输入；"
                        "它们是**同一个问题**的不同切面，不是新话题）\n"
                        + "\n\n".join(bits))

        # v1.19 蓝图 §三 / §四：对撞第 1 轮的**输入**里明确包含四象限
        #   「读 = 原始问题 + 修行view + 研究view + 四象限」
        # 四象限由**系统**预先算好（读 0/1 池），不是让对撞去读上游池——
        # 所以对撞仍然满足「只读 view、不读池」。只在首轮给（consumed 之后不给）。
        # 之前只喂给了探针，展开阶段看不到张力——这是漏的那一半。
        q_block = ""
        if self.entry == "both" and self.use_content:
            q_text = _quadrant_text(getattr(pool, "duel_alignment", None) or {})
            if q_text:
                q_block = ("\n\n【四象限对齐】（修行悬置 × 研究延迟债务："
                           "这是本轮的输入之一，不是要你复述的背景）\n"
                           + q_text)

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
            # v1.19 用户定案：「对撞 DGTF 和元 DGTF 的**输入都要锚定问题**」。
            # 这两层的输入不再是问题本身，而是上游一大堆材料（view / 四象限 / 池），
            # 很容易变成"顺着上游走"。所以锚点必须摆在最前，且明写：
            # 所有上游材料都是**同一个问题**的切面，只提供角度，不改写问题。
            anchor_block = (
                "【原始问题 · 本层锚点（透传，不重写）】\n"
                f"{anchor}\n"
                "（下面每一项——上游 view / 四象限 / 上游池——都是**这同一个问题**"
                "的不同切面。它们只提供角度，不改写问题；"
                "展开始终回到上面的这个问题。）\n"
            )
            user = (
                f"{anchor_block}\n"
                f"{self._role_text(role, round_no)}\n\n"
                f"【上游的 view · 同一问题下的各自显形】\n{views_text}\n\n"
                f"【上一圈没带走的自问】\n{seed_text}\n"
                f"{q_block}"
                f"{up_block}"
                f"{ctx_block}\n\n【本层的池】\n{pool_text}"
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
        alive = [s for s in pool.suspensions
                 if s.get("status") in ("active", "stable")]
        if alive:
            lines.append("主动悬置（判断过、决定不碰）：")
            for s in alive[-8:]:
                lines.append(
                    f"  - {s.get('target','')}"
                    f"（{s.get('reason') or '直觉，无理由'}）"
                    f"[{s.get('status','')}]")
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

    # ---------- v1.19 研究层：问题分解 ----------
    def _decompose_question(self, question: str) -> List[dict]:
        """研究层螺旋开始前，把问题分解成可判定子问题（蓝图 §二 前置）。

        产出 `pool.sub_questions`：{id, question, weight, decidability, status}。
        `decidability` 三态是 msg 134 删过的东西，用户 2026-09-25 依据蓝图恢复。
        """
        system = (
            "你是【问题分解者】。\n"
            "把这个问题分解成若干**子问题**，并判断每个子问题的可判定性：\n"
            "  decidable  现在就能查证/回答的\n"
            "  partial    部分可判定的\n"
            "  undecidable 本质上不可判定、只能揭示结构的\n"
            "weight 是它对这个问题的分量（0.1-1.0）。\n"
            "3-6 条，不要凑数。\n"
            "严格 JSON：\n"
            '{"sub_questions":[{"question":"≤50字","weight":0.5,'
            '"decidability":"decidable|partial|undecidable"}]}\n'
            + ANTI_PRETTY
            + self._self_block()
        )
        try:
            raw = self.llm.call(system, question, 0.3, 1200, json_mode=True)
            data = self.llm.parse_json(raw) or {}
        except Exception as e:
            logger.warning("问题分解失败: %s", e)
            return []
        out = []
        for s in (data.get("sub_questions") or []):
            if not isinstance(s, dict):
                continue
            q = str(s.get("question", "")).strip()[:200]
            if not q:
                continue
            try:
                w = float(s.get("weight", 0.5))
            except (TypeError, ValueError):
                w = 0.5
            d = str(s.get("decidability", "partial")).lower()
            if d not in ("decidable", "partial", "undecidable"):
                d = "partial"
            out.append({"id": len(out) + 1, "question": q,
                        "weight": max(0.1, min(1.0, w)),
                        "decidability": d, "status": "open"})
        return out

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

    # ---------- v1.19：研究层探针（延迟债务版，蓝图 §二） ----------
    def _probe_research(self, view: "View", inp: Input, pool: Pool) -> List[dict]:
        """研究层的探针 + 决策阶段。

        与修行版的关键差别（蓝图 §二 对照表）：
          对象   = 可判定子问题（sub_id，精确），不是模糊的"未触及方面"
          动作   = 延迟（deferred），不是"决定不碰"（active）
          必须有 revisit_condition（"以后""稍后"无效）
          硬约束 = 每层至少推进一件（碰一个子问题 / 新结构 & / 提一个延迟）
          独有   = escalations（发现某子问题其实不可判定，立刻挪、单向）
        """
        residue = [f"& {a.get('desc', '')}" for a in view.amps] + \
                  [f"... {t.get('desc', '')}" for t in view.threads]
        target_text = self._target_text(view, inp)

        subs = [s for s in pool.sub_questions
                if s.get("decidability") in ("decidable", "partial")]
        subs_text = "\n".join(
            f"  - [{s.get('id')}] {s.get('question')}"
            f"（{s.get('decidability')}，权重 {s.get('weight')}"
            f"｜{s.get('status', 'open')}）"
            for s in subs) or "（无）"
        open_def = [d for d in pool.deferrals if d.get("status") == "deferred"]
        def_text = "\n".join(
            f"  - [{d.get('id')}] 子问题 [{d.get('sub_id')}]"
            f"：{d.get('sub_question', '')}\n"
            f"      延迟理由：{d.get('reason', '')}\n"
            f"      回访条件：{d.get('revisit_condition', '')}"
            f"\n      → 本层请判断：回访条件满足了吗？"
            for d in open_def) or "（无）"

        if not residue and not subs_text.strip("（无）") and not open_def:
            return []

        prior = "\n".join(
            f"  - {p.get('question', '')}" for p in pool.probes[-8:]
        ) or "（无）"
        min_gain = float(
            self.config.get("probe", {}).get("min_gain", 0.3))

        system = (
            "你是【探针 · 自问】阶段（研究层）。\n"
            "你正在为回答【原始问题】而生发探针，并决定这一层「先处理什么、暂缓什么」。\n"
            "探针从上面**没消化完的东西**里生发，但**必须指向原始问题**。\n"
            f"{self.phase.probe_focus}\n"
            "1. 生成 1-3 个探针，每个给 expected_gain（0.0-1.0）和 link（怎么带回去）\n"
            "2. 推不动就让 probes 返回空数组——宁可空，不要凑数\n"
            "3. engagements：**至少推进一件**。写你这层真正处理的子问题（用 sub_id）。\n"
            "   推进可以是三选一：碰一个子问题（engagements）/ 本层在 & 沉淀里\n"
            "   产出了新的结构性 &（structural）/ 提一条延迟债务（deferrals）。\n"
            "4. deferrals：暂缓的子问题。**必须给 revisit_condition**——\n"
            "   「当 X 发生后」这种可检查的条件；「以后」「稍后」「适当时机」无效。\n"
            "5. reconfirmations / resolutions：对【上一层的延迟债务】——\n"
            "   回访条件仍未满足就确认；本层清偿了就写 resolutions。\n"
            "6. escalations：如果发现某个子问题**其实不可判定**，写在这里——\n"
            "   它会立刻从可判定挪到不可判定（单向，不可逆），要慎重。\n"
            "严格 JSON：\n"
            '{"probes":[{"question":"≤60字","link":"≤40字","expected_gain":0.6}],'
            '"engagements":[{"sub_id":1,"how":"≤40字"}],'
            '"deferrals":[{"sub_id":3,"reason":"≤40字",'
            '"revisit_condition":"≤30字"}],'
            '"reconfirmations":[{"deferral_id":"d_001","reason":"≤30字"}],'
            '"resolutions":[{"deferral_id":"d_002","how":"≤40字"}],'
            '"escalations":[{"sub_id":5,"reason":"≤40字"}]}\n'
            + ANTI_PRETTY
            + self._self_block()
        )
        user = (
            f"【原始问题 / 锚点】\n{view.anchor}\n\n"
            f"【这一圈没消化完的】\n" + ("\n".join(residue) or "（无）") + "\n\n"
            f"【可判定子问题】\n{subs_text}\n\n"
            f"【上一层的延迟债务】\n{def_text}\n\n"
            f"【已有的探针（不要重复）】\n{prior}"
        )
        if target_text:
            user += f"\n\n【可以碰的点（研究层：至少涉及其中一项）】\n{target_text}"
        user += (
            "\n\n【本层选择】\n"
            "至少推进一件（碰一个子问题 / 新结构性 & / 提一条延迟）。\n"
            "延迟必须有回访条件；研究允许延迟，但不允许永远拖着。\n"
        )
        # v1.19 反躺平（蓝图 §二）：deferred 占比 > 0.6 → 本层强制清偿至少一个。
        if deferred_ratio_of(pool) > 0.6 and open_def:
            user += (
                "\n⚠️ 反躺平：当前延迟债务占比已超过 0.6，本层**必须**至少清偿\n"
                "一个延迟债务（写进 resolutions，或 engagements 回答对应子问题）。\n"
            )

        raw = self.llm.call(system, user, 0.5, 1900, json_mode=True)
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
            if not q or len(q) < 6 or not link or gain < min_gain:
                continue
            out.append({"question": q, "link": link,
                        "expected_gain": round(gain, 2)})

        sub_by_id = {s.get("id"): s for s in pool.sub_questions}

        def _sub_text(sid):
            sq = sub_by_id.get(sid)
            return sq.get("question", "") if sq else f"子问题{sid}"

        for e in (data.get("engagements") or []):
            if not isinstance(e, dict):
                continue
            sid = e.get("sub_id")
            if sid is None:
                continue
            try:
                sid = int(sid)
            except (TypeError, ValueError):
                continue
            view.engagements.append({
                "sub_id": sid, "target": _sub_text(sid)[:100],
                "how": str(e.get("how", "")).strip()[:160]})

        for d in (data.get("deferrals") or []):
            if not isinstance(d, dict):
                continue
            try:
                sid = int(d.get("sub_id"))
            except (TypeError, ValueError):
                continue
            if sid not in sub_by_id:
                continue
            view.deferrals.append({
                "sub_id": sid,
                "reason": str(d.get("reason", "")).strip()[:200],
                "revisit_condition": str(d.get("revisit_condition", "")).strip()[:120]})

        for r in (data.get("reconfirmations") or []):
            if isinstance(r, dict):
                view.reconfirmations.append({
                    "deferral_id": str(r.get("deferral_id", "")).strip(),
                    "reason": str(r.get("reason", "")).strip()[:160]})
        for r in (data.get("resolutions") or []):
            if isinstance(r, dict):
                view.resolutions.append({
                    "deferral_id": str(r.get("deferral_id", "")).strip(),
                    "how": str(r.get("how", "")).strip()[:160]})

        for e in (data.get("escalations") or []):
            if not isinstance(e, dict):
                continue
            try:
                sid = int(e.get("sub_id"))
            except (TypeError, ValueError):
                continue
            if sid in sub_by_id:
                view.escalations.append({
                    "sub_id": sid,
                    "reason": str(e.get("reason", "")).strip()[:200]})

        out.sort(key=lambda x: -x["expected_gain"])
        out = out[:3]
        for p in out:
            self.vp(f"   🌱 {p['question']}")
            self.vp(f"      ↩ 回来：{p['link']}｜增益{p['expected_gain']}")
        for e in view.engagements:
            self.vp(f"   🤝 推进：子问题[{e['sub_id']}] {e['target'][:40]}（{e['how']}）")
        for d in view.deferrals:
            self.vp(f"   ⏳ 延迟：子问题[{d['sub_id']}]"
                    f"（回访条件：{d['revisit_condition']}）")
        for r in view.reconfirmations:
            self.vp(f"   ✓ 确认债务：{r['deferral_id']}")
        for r in view.resolutions:
            self.vp(f"   ✔ 清偿：{r['deferral_id']}")
        for e in view.escalations:
            self.vp(f"   ⬆ 升级为不可判定：子问题[{e['sub_id']}]（{e['reason']}）")

        # v1.19 硬约束补全（蓝图 §二）：新 structural_amp 也算"推进一件"。
        has_struct_amp = any(a.get("type") == "structural"
                             for a in view.amps)
        if (not view.engagements and not view.deferrals
                and not view.escalations and not has_struct_amp and not out):
            view.idle = True
            self.vp("   ⚠️ 本层空转（没推进、没延迟、没新结构&、没探针）")

        return out

    # ---------- v1.19：对撞层探针（张力裁决版，蓝图 §三） ----------
    def _probe_duel(self, view: "View", inp: Input, pool: Pool) -> List[dict]:
        """对撞层的探针 + 裁决阶段（蓝图 §三）。

        与修行/研究版的差别：
          对象   = 两个 view 之间的**具体张力**，不是"未触及"也不是"子问题"
          裁决   = adjudications：对既有张力的**极性裁决**（0/1/both）——回溯
          悬置   = duel_suspensions：对下一步的**决定**（悬置某张力）——前瞻
          独有   = 极性 vs 悬置是**两个独立字段**（一个产物可同时判 0 又悬置）
          硬约束 = 每轮至少裁决一个张力（adjudications 或 duel_suspensions 非空）
        """
        residue = [f"& {a.get('desc', '')}" for a in view.amps] + \
                  [f"... {t.get('desc', '')}" for t in view.threads]
        target_text = self._target_text(view, inp)

        # 四象限对齐（蓝图 §三 + 偏差#4：只在**首轮**展示，后续轮不再机械对齐）
        # 与展开共用 `_quadrant_text`：同一个输入，两处看到的是同一份东西。
        tensions_text = _quadrant_text(pool.duel_alignment or {})

        active_duel = [s for s in pool.duel_suspensions
                       if s.get("status") in ("active", "stable")]
        duel_text = "\n".join(
            f"  - [{s.get('id', '')}] 悬置了张力「{s.get('target', '')}」"
            f"（{s.get('quadrant', '') or '未归类'}）因为："
            f"{s.get('reason') or '（直觉，无理由）'}"
            + ("　← 已多轮未复核，请确认或撤回" if s.get("needs_review") else "")
            for s in active_duel) or "（无）"

        if not residue and not tensions_text and not active_duel:
            return []

        prior = "\n".join(
            f"  - {p.get('question', '')}" for p in pool.probes[-8:]
        ) or "（无）"
        min_gain = float(
            self.config.get("probe", {}).get("min_gain", 0.3))

        system = (
            "你是【探针 · 自问】阶段（对撞层）。\n"
            "你面对两个 view（修行 / 研究）之间的**具体张力**，"
            "并决定这一层「裁决哪个、悬置哪个」。\n"
            f"{self.phase.probe_focus}\n"
            "1. probes：1-3 个探针，各给 question/link/expected_gain；\n"
            "   对撞探针是一次「重排」，不是把两端的话再展开一遍。\n"
            "2. adjudications：对既有张力的**裁决**。polarity 三选：\n"
            "   0 = 这个分歧不该碰（偏修行侧）；1 = 必须碰（偏研究侧）；\n"
            "   both = 视条件而定，两侧各自成立。\n"
            "   ⚠️ 极性是「对既有分歧的裁决」，是回溯，不是下一步计划。\n"
            "3. duel_suspensions：把「暂时不解决的张力」悬置起来（前瞻决定），\n"
            "   尽量标 quadrant（① 都碰 / ② 修行碰研究拖 / ③ 修行悬置研究碰 / ④ 都不碰）。\n"
            "   ⚠️ 一个产物可以同时判 0 又悬置某张力——两个字段独立，别混。\n"
            "4. 硬约束：**每轮至少裁决一个张力**（adjudications 或 duel_suspensions 非空），\n"
            "   除非确实没有任何张力可裁决，那才给空（系统记「无新张力 / 材料耗尽」）。\n"
            "5. reconfirmations / revocations：对【上一层的张力悬置】的回应。\n"
            "严格 JSON：\n"
            '{"probes":[{"question":"≤60字","link":"≤40字","expected_gain":0.6}],'
            '"adjudications":[{"tension":"≤40字","polarity":"0|1|both",'
            '"how":"≤40字"}],'
            '"duel_suspensions":[{"tension":"≤40字","quadrant":"③",'
            '"reason":"≤40字","reason_type":"explicit|intuitive"}],'
            '"reconfirmations":[{"suspension_id":"t_001","reason":"≤30字"}],'
            '"revocations":[{"suspension_id":"t_002","reason":"≤40字"}]}\n'
            + ANTI_PRETTY
            + self._self_block()
        )
        user = (
            f"【原始问题 / 锚点】\n{view.anchor}\n\n"
            f"【这一圈没消化完的】\n" + ("\n".join(residue) or "（无）") + "\n\n"
            f"【四象限张力】\n" + (tensions_text or "（无）") + "\n\n"
            f"【上一层悬置的张力】\n{duel_text}\n\n"
            f"【已有的探针（不要重复）】\n{prior}"
        )
        if target_text:
            user += f"\n\n【可以碰的点】\n{target_text}"
        user += (
            "\n\n【本层选择】\n"
            "至少裁决一个张力（adjudications 或 duel_suspensions）。\n"
            "极性与悬置是两件事：裁决是回溯，悬置是前瞻。\n"
        )

        raw = self.llm.call(system, user, 0.5, 1900, json_mode=True)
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
            if not q or len(q) < 6 or not link or gain < min_gain:
                continue
            out.append({"question": q, "link": link,
                        "expected_gain": round(gain, 2)})

        for a in (data.get("adjudications") or []):
            if not isinstance(a, dict):
                continue
            tension = str(a.get("tension", "")).strip()[:120]
            pol = str(a.get("polarity", "")).strip()
            if pol not in ("0", "1", "both"):
                pol = "both"
            if not tension:
                continue
            view.adjudications.append({
                "tension": tension, "polarity": pol,
                "how": str(a.get("how", "")).strip()[:160]})

        for s in (data.get("duel_suspensions") or []):
            if not isinstance(s, dict):
                continue
            tension = str(s.get("tension", "")).strip()[:160]
            if not tension:
                continue
            view.duel_suspensions.append({
                "tension": tension,
                "quadrant": str(s.get("quadrant", "")).strip()[:2],
                "reason": str(s.get("reason", "")).strip()[:200],
                "reason_type": str(s.get("reason_type", "explicit")).lower()})

        for r in (data.get("reconfirmations") or []):
            if isinstance(r, dict):
                view.reconfirmations.append({
                    "suspension_id": str(r.get("suspension_id", "")).strip(),
                    "reason": str(r.get("reason", "")).strip()[:160]})
        for r in (data.get("revocations") or []):
            if isinstance(r, dict):
                view.revocations.append({
                    "suspension_id": str(r.get("suspension_id", "")).strip(),
                    "reason": str(r.get("reason", "")).strip()[:160]})

        out.sort(key=lambda x: -x["expected_gain"])
        out = out[:3]
        for p in out:
            self.vp(f"   🌱 {p['question']}")
            self.vp(f"      ↩ 回来：{p['link']}｜增益{p['expected_gain']}")
        for a in view.adjudications:
            self.vp(f"   ⚖️ 裁决张力：{a['tension']} → 极性 {a['polarity']}")
        for s in view.duel_suspensions:
            self.vp(f"   ⏸ 悬置张力：{s['tension']}（{s.get('quadrant', '?')}）")
        for r in view.reconfirmations:
            self.vp(f"   ✓ 确认张力悬置：{r['suspension_id']}")
        for r in view.revocations:
            self.vp(f"   ✗ 撤回张力悬置：{r['suspension_id']}")

        if (not view.adjudications and not view.duel_suspensions and not out):
            view.idle = True
            self.vp("   ⚠️ 本层无新张力（材料耗尽）")

        return out

    # ---------- v1.19：元层探针（次级张力悬置，蓝图 §三「次·元层」） ----------
    def _probe_meta(self, view: "View", inp: Input, pool: Pool) -> List[dict]:
        """元层的探针 + 元决策阶段（偏差#5，用户 2026-09-25 定案）。

        蓝图 §三：对撞悬置的对象 = 具体张力（主），「要不要消解某类张力」（次·元层）。
        所以元层的悬置对象**不是**"碰不碰具体东西"，而是"要不要消解某类张力"——
        这是对撞层悬置的具体张力之上的**元决策**。
        其余（probes/engagements/reconfirmations/revocations）与通用路径一致。
        """
        residue = [f"& {a.get('desc', '')}" for a in view.amps] + \
                  [f"... {t.get('desc', '')}" for t in view.threads]
        target_text = self._target_text(view, inp)

        # 读对撞层悬置的张力（未消解）——元层"要不要消解某类张力"的候选。
        # 蓝图 §十：元层读对撞（只读 view，不读池）。
        duel_tensions = []
        for v in (inp.upstream_views or []):
            if getattr(v, "entry", "") == "both":
                duel_tensions = [s for s in (v.duel_suspensions or [])
                                 if s.get("status") in ("active", "stable")]
                break
        tension_text = "\n".join(
            f"  - [{s.get('quadrant', '') or '?'}] {s.get('target', '')}"
            for s in duel_tensions) or "（无）"

        active_susp = [s for s in pool.suspensions
                       if s.get("status") in ("active", "stable")]
        susp_text = "\n".join(
            f"  - [{s.get('id', '')}] 决定不消解「{s.get('target', '')}」，因为："
            f"{s.get('reason') or '（直觉，无理由）'}"
            + ("　← 已多轮未复核" if s.get("needs_review") else "")
            for s in active_susp) or "（无）"

        if not residue and not tension_text and not active_susp:
            return []

        prior = "\n".join(
            f"  - {p.get('question', '')}" for p in pool.probes[-8:]
        ) or "（无）"
        min_gain = float(
            self.config.get("probe", {}).get("min_gain", 0.3))

        system = (
            "你是【探针 · 自问】阶段（元层）。\n"
            "你面对三个子层（修行/研究/对撞）已经各自处理完的东西，"
            "要做的是**元决策**：哪一类张力，我决定不消解。\n"
            f"{self.phase.probe_focus}\n"
            "1. probes：1-3 个探针，各给 question/link/expected_gain。\n"
            "2. engagements：**至少碰一个**。元层的「碰」= 对某类张力做出\n"
            "   消解 or 不消解的裁决。\n"
            "3. suspensions：把「决定不消解的张力类别」写在这里——\n"
            "   这是元层的决定：承认这类张力是结构性的，不尝试消解。\n"
            "   ⚠️ 元层不说「碰不碰具体东西」，说「消不消解某类张力」。\n"
            "   允许 reason_type=intuitive（没理由只是直觉，不逼你编）。\n"
            "4. reconfirmations / revocations：对【元层之前的悬置决定】的回应。\n"
            "严格 JSON：\n"
            '{"probes":[{"question":"≤60字","link":"≤40字","expected_gain":0.6}],'
            '"engagements":[{"target":"≤30字","how":"≤40字"}],'
            '"suspensions":[{"target":"≤30字","reason":"≤40字",'
            '"reason_type":"explicit|intuitive"}],'
            '"reconfirmations":[{"suspension_id":"s_001","reason":"≤30字"}],'
            '"revocations":[{"suspension_id":"s_002","reason":"≤40字"}]}\n'
            + ANTI_PRETTY
            + self._self_block()
        )
        user = (
            f"【原始问题 / 锚点】\n{view.anchor}\n\n"
            f"【这一圈没消化完的】\n" + ("\n".join(residue) or "（无）") + "\n\n"
            f"【对撞悬置的张力（要不要消解的候选）】\n{tension_text}\n\n"
            f"【元层之前的悬置决定】\n{susp_text}\n\n"
            f"【已有的探针（不要重复）】\n{prior}"
        )
        if target_text:
            user += f"\n\n【可以碰的点】\n{target_text}"
        user += (
            "\n\n【本层选择】\n"
            "至少对一类张力做出裁决（消解，或决定不消解写进 suspensions）。\n"
        )

        raw = self.llm.call(system, user, 0.5, 1900, json_mode=True)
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
            if not q or len(q) < 6 or not link or gain < min_gain:
                continue
            out.append({"question": q, "link": link,
                        "expected_gain": round(gain, 2)})

        for e in (data.get("engagements") or []):
            if not isinstance(e, dict):
                continue
            t = str(e.get("target", "")).strip()[:80]
            if not t:
                continue
            view.engagements.append(
                {"target": t, "how": str(e.get("how", "")).strip()[:160]})

        for s in (data.get("suspensions") or []):
            if not isinstance(s, dict):
                continue
            t = str(s.get("target", "")).strip()[:120]
            if not t:
                continue
            rt = str(s.get("reason_type", "explicit")).lower()
            if rt not in SUSPENSION_REASON_TYPES:
                rt = "explicit"
            view.suspensions.append({
                "target": t,
                "reason": str(s.get("reason", "")).strip()[:200],
                "reason_type": rt,
            })

        for r in (data.get("reconfirmations") or []):
            if not isinstance(r, dict):
                continue
            view.reconfirmations.append({
                "suspension_id": str(r.get("suspension_id", "")).strip(),
                "target": str(r.get("target", "")).strip(),
                "reason": str(r.get("reason", "")).strip()[:160]})
        for r in (data.get("revocations") or []):
            if not isinstance(r, dict):
                continue
            view.revocations.append({
                "suspension_id": str(r.get("suspension_id", "")).strip(),
                "target": str(r.get("target", "")).strip(),
                "reason": str(r.get("reason", "")).strip()[:160]})

        out.sort(key=lambda x: -x["expected_gain"])
        out = out[:3]
        for p in out:
            self.vp(f"   🌱 {p['question']}")
            self.vp(f"      ↩ 回来：{p['link']}｜增益{p['expected_gain']}")
        for e in view.engagements:
            self.vp(f"   🤝 元决策：{e['target']}（{e['how']}）")
        for s in view.suspensions:
            self.vp(f"   ⏸ 决定不消解：{s['target']}（{s['reason'] or '直觉，无理由'}）")
        for r in view.reconfirmations:
            self.vp(f"   ✓ 确认元层悬置：{r['suspension_id']}")
        for r in view.revocations:
            self.vp(f"   ✗ 撤回元层悬置：{r['suspension_id']}")

        if not view.engagements and not view.suspensions and not out:
            view.idle = True
            # v1.19 元层的空转有自己的名字：无新元决策。
            # 元层该裁决的都裁决了、该决定不消解的都决定了，材料就耗尽了——
            # 和修行「连续空转」是同一条静止判据，但语义是元层的。
            self.vp("   ⚠️ 无新元决策（没裁决、没决定不消解、没探针）")

        return out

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
        v1.19：停止判断搬到 `MetaDGTF.run_layer`（螺旋控制器），
        这里只负责"这一层怎么走"——探针、碰什么、悬置什么。
        依据 `docs/三层递归蓝图.md` §一。
        """
        # v1.19：研究层是**延迟债务**、对撞层是**张力裁决**、元层是**次级张力悬置**
        # ——分开走（蓝图 §二/§三）。用户定的方案 B（_probe_core + 各模式版），
        # 这里用四个方法实现（修行仍走下方通用路径）。
        if self.entry == "1":
            return self._probe_research(view, inp, pool)
        if self.entry == "both":
            return self._probe_duel(view, inp, pool)
        if self.entry == "all":
            return self._probe_meta(view, inp, pool)

        residue = [f"& {a.get('desc', '')}" for a in view.amps] + \
                  [f"... {t.get('desc', '')}" for t in view.threads]
        target_text = self._target_text(view, inp)
        active_susp = [s for s in pool.suspensions
                       if s.get("status") in ("active", "stable")]
        susp_text = "\n".join(
            f"  - [{s.get('id', '')}] 悬置了「{s.get('target', '')}」，因为："
            f"{s.get('reason') or '（直觉，无理由）'}"
            + ("　← 已多轮未复核，请确认或撤回" if s.get("needs_review") else "")
            for s in active_susp) or "（无）"

        # v1.19：决策阶段的门槛放宽——有 residue（没消化完的）**或**
        # 有方向（可以碰的点）**或** 有历史悬置待处理，就要走这一步。
        # （msg 6 原来只认 residue；蓝图把"可以碰的点"也做成了输入。）
        if not residue and not target_text and not active_susp:
            return []

        prior = "\n".join(
            f"  - {p.get('question', '')}" for p in pool.probes[-8:]
        ) or "（无）"
        min_gain = float(
            self.config.get("probe", {}).get("min_gain", 0.3))

        system = (
            "你是【探针 · 自问】阶段。\n"
            "你正在为回答【原始问题】而生发探针，并决定这一层「碰什么、不碰什么」。\n"
            "探针从上面这些**没消化完的东西**里生发，但**必须指向原始问题**。\n"
            f"{self.phase.probe_focus}\n"
            "1. 探针必须推进，不能重复上面已有的内容\n"
            "2. 探针必须能把探索带回原始问题\n"
            "3. 生成 1-3 个探针\n"
            "4. 每个探针必须给出 expected_gain（0.0-1.0）\n"
            "5. 每个探针必须给出 link：一句话说明它怎么把探索带回去\n"
            "6. 若确实推不动，probes 返回空数组——宁可空，不要凑数\n"
            "7. engagements：**至少碰一个**（除非这一层确实已无新东西可碰，\n"
            "   那就给出空数组，系统会记为「空转」）。碰哪个从【可以碰的点】里挑。\n"
            "8. suspensions：把「看清了、可以碰、但决定不碰」的点写在这里，\n"
            "   给出理由；**允许 reason_type=intuitive**（没理由只是直觉，不逼你编）。\n"
            "   ⚠️ 没看清就不碰，那是遗漏，不要写进来。\n"
            "9. reconfirmations / revocations：对【上一层的悬置决定】的回应——\n"
            "   理由仍成立就确认，不成立就撤回。\n"
            "严格 JSON：\n"
            '{"probes":[{"question":"≤60字","link":"≤40字","expected_gain":0.6}],'
            '"engagements":[{"target":"≤30字","how":"≤40字"}],'
            '"suspensions":[{"target":"≤30字","reason":"≤40字",'
            '"reason_type":"explicit|intuitive"}],'
            '"reconfirmations":[{"suspension_id":"s_001","reason":"≤30字"}],'
            '"revocations":[{"suspension_id":"s_002","reason":"≤40字"}]}\n'
            + ANTI_PRETTY
            + self._self_block()
        )
        user = (
            f"【原始问题 / 锚点】\n{view.anchor}\n\n"
            f"【这一圈没消化完的】\n" + ("\n".join(residue) or "（无）") + "\n\n"
            f"【上一层的悬置决定】\n{susp_text}\n\n"
            f"【已有的探针（不要重复）】\n{prior}"
        )
        if target_text:
            user += f"\n\n【可以碰的点（按本层要求）】\n{target_text}"
        user += (
            "\n\n【本层选择】\n"
            "你可以碰其中任意一个，也可以继续悬置，但要给出理由。\n"
            "至少碰一个（写进 engagements）。\n"
            "如果认为上层的某个悬置理由不成立，可以撤回它（revocations）。\n"
            "如果认为上层的某个悬置仍成立，请确认它（reconfirmations）。\n"
        )

        raw = self.llm.call(system, user, 0.5, 1900, json_mode=True)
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

        # v1.19 本层碰了什么（硬约束"至少碰一个"的依据）
        for e in (data.get("engagements") or []):
            if not isinstance(e, dict):
                continue
            t = str(e.get("target", "")).strip()[:80]
            if not t:
                continue
            view.engagements.append(
                {"target": t, "how": str(e.get("how", "")).strip()[:160]})

        # v1.19 本层新提出的悬置（生命周期在 update_suspensions 里走）
        for s in (data.get("suspensions") or []):
            if not isinstance(s, dict):
                continue
            t = str(s.get("target", "")).strip()[:120]
            if not t:
                continue
            rt = str(s.get("reason_type", "explicit")).lower()
            if rt not in SUSPENSION_REASON_TYPES:
                rt = "explicit"
            view.suspensions.append({
                "target": t,
                "reason": str(s.get("reason", "")).strip()[:200],
                "reason_type": rt,
            })

        # v1.19 对上层悬置的确认 / 撤回
        for r in (data.get("reconfirmations") or []):
            if not isinstance(r, dict):
                continue
            view.reconfirmations.append({
                "suspension_id": str(r.get("suspension_id", "")).strip(),
                "target": str(r.get("target", "")).strip(),
                "reason": str(r.get("reason", "")).strip()[:160]})
        for r in (data.get("revocations") or []):
            if not isinstance(r, dict):
                continue
            view.revocations.append({
                "suspension_id": str(r.get("suspension_id", "")).strip(),
                "target": str(r.get("target", "")).strip(),
                "reason": str(r.get("reason", "")).strip()[:160]})

        out.sort(key=lambda x: -x["expected_gain"])
        out = out[:3]
        for p in out:
            self.vp(f"   🌱 {p['question']}")
            self.vp(f"      ↩ 回来：{p['link']}｜增益{p['expected_gain']}")
        for e in view.engagements:
            self.vp(f"   🤝 碰了：{e['target']}（{e['how']}）")
        for s in view.suspensions:
            self.vp(f"   ⏸ 悬置：{s['target']}（{s['reason'] or '直觉，无理由'}）")
        for r in view.reconfirmations:
            self.vp(f"   ✓ 确认悬置：{r['suspension_id'] or r['target']}")
        for r in view.revocations:
            self.vp(f"   ✗ 撤回悬置：{r['suspension_id'] or r['target']}")

        # 空转判定：决策阶段走了，但既没碰、也没新悬置、也没探针
        if not view.engagements and not view.suspensions and not out:
            view.idle = True
            self.vp("   ⚠️ 本层空转（没碰、没新悬置、没探针）")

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
        # v1.19：碰了什么 / 决定不碰什么——view 第三段的原料（蓝图 §一）
        if view.engagements:
            parts.append("【这一层碰了】\n" + "\n".join(
                f"  - {e.get('target','')}（{e.get('how','')}）"
                for e in view.engagements))
        if view.suspensions:
            # v1.19 元层的悬置对象不是"碰不碰具体东西"，是"消不消解某类张力"
            # （蓝图 §三 + 用户 2026-09-25 定案）。措辞必须分开——
            # 修行说「决定不碰」，元层说「决定不消解」。
            head = ("【这一层决定不消解（元决策 · 承认这类张力是结构性的）】"
                    if self.entry == "all"
                    else "【这一层决定不碰（主动悬置）】")
            parts.append(head + "\n" + "\n".join(
                f"  - {s.get('target','')}（{s.get('reason') or '直觉，无理由'}"
                f"｜{s.get('reason_type','')}）"
                for s in view.suspensions))
        if view.revocations:
            parts.append("【这一层撤回的悬置】\n" + "\n".join(
                f"  - {r.get('suspension_id','') or r.get('target','')}"
                f"（{r.get('reason','')}）" for r in view.revocations))
        if view.probes:
            parts.append("【还没带走的自问】\n" + "\n".join(
                f"  - {p['question']}（回来：{p['link']}"
                f"｜增益{p['expected_gain']}）"
                for p in view.probes))
        if view.meta:
            parts.append("【元反思】\n" + "\n".join(
                f"  - {m}" for m in view.meta))

        # v1.19 研究层：延迟债务 / 升级 / 终局清算（供第五段）
        if view.deferrals:
            parts.append("【这一层新提的延迟】\n" + "\n".join(
                f"  - 子问题{d.get('sub_id')}：{d.get('reason','')}"
                f"（回访条件：{d.get('revisit_condition','')}）"
                for d in view.deferrals))
        if view.resolutions:
            parts.append("【这一层清偿的债务】\n" + "\n".join(
                f"  - {r.get('deferral_id','')}：{r.get('how','')}"
                for r in view.resolutions))
        if view.escalations:
            parts.append("【这一层升级为不可判定】\n" + "\n".join(
                f"  - 子问题{e.get('sub_id')}：{e.get('reason','')}"
                for e in view.escalations))
        if view.settlement:
            parts.append("【终局清算】\n"
                         f"  clean={view.settlement.get('clean')}，"
                         f"遗留 {view.settlement.get('leftover', 0)} 项")

        # v1.19 对撞层：裁决的张力（极性） / 悬置的张力（供第三段）
        if view.adjudications:
            parts.append("【这一层裁决的张力】\n" + "\n".join(
                f"  - {a.get('tension','')} → 极性 {a.get('polarity','?')}"
                f"（{a.get('how','')}）"
                for a in view.adjudications))
        if view.duel_suspensions:
            parts.append("【这一层悬置的张力】\n" + "\n".join(
                f"  - {s.get('tension','')}（{s.get('quadrant','?')}）"
                f"：{s.get('reason') or '直觉，无理由'}"
                for s in view.duel_suspensions))

        # v1.19 元层：**闭环清算**（元层是终点，不允许静默挂起未裁决的张力）
        if view.meta_closure:
            parts.append("【闭环清算】\n"
                         f"  clean={view.meta_closure.get('clean')}，"
                         f"未交代 {view.meta_closure.get('unsettled', 0)} 类张力"
                         + ("（这些张力既没被裁决消解，也没被决定不消解）"
                            if view.meta_closure.get("unsettled") else ""))

        # v1.19：每层都有自己的段式（蓝图 §一/§二/§三 + msg 132 §七 元层）。
        # 元层不是"汇总那三个"，它是**三个子 DGTF 再做一次 DGTF**——
        # 所以它也有自己的产物、自己的悬置段、螺旋轨迹、& 线头，
        # 外加它独有的「与'完整'相处的新姿态」。
        if self.entry == "0":
            style = (
                "严格按四段写，每段用 `## 一、…` 这样的标题：\n"
                "一、这一路看到了什么\n"
                "二、哪些还没看清（只写线头与 &，不写「决定不碰」）\n"
                "三、我决定不碰什么，为什么（只写主动悬置；这是决定，不是遗憾）\n"
                "四、与问题相处的姿态\n"
                "不要重述上面已有的原话，不要总结套话。\n"
            )
        elif self.entry == "1":
            style = (
                "严格按五段写，每段用 `## 一、…` 这样的标题：\n"
                "一、可判定部分 · 直接回答\n"
                "二、不可判定部分 · 结构揭示\n"
                "三、★ 暂缓处理的部分（延迟债务）——每条写：子问题是什么 / \n"
                "   为什么延迟 / 原本的回访条件 / 最终状态（已处理 / 已重新分类为\n"
                "   不可判定 / 已放弃并附理由）。若清算后有未清算项，明确标出。\n"
                "   ★ 语气：这不是「我忘了」，是「我选择先处理别的，最终有交代」——\n"
                "     是一笔账，不是一句遗憾。\n"
                "四、螺旋轨迹\n"
                "五、& 张力与悬空线头\n"
                "不要重述上面已有的原话，不要总结套话。\n"
            )
        elif self.entry == "both":
            style = (
                "严格按五段写，每段用 `## 一、…` 这样的标题：\n"
                "一、两个 view 撞出了什么（第三者）\n"
                "二、哪些分歧已经被裁决（写极性 0/1/both 及其理由）\n"
                "三、★ 我悬置了哪些张力，为什么——每条写：张力是什么 / 属于哪个\n"
                "   象限（① 都碰 / ② 修行碰研究拖 / ③ 修行悬置研究碰 / ④ 都不碰）/\n"
                "   为什么暂时不解决。\n"
                "   ★ 措辞：对撞不说「不碰什么」，说「不解决什么分歧」。\n"
                "   ★ 语气：这是「我选择先把分歧挂起来」，不是「我没能力解决」。\n"
                "四、螺旋轨迹\n"
                "五、& 张力与悬空线头\n"
                "不要重述上面已有的原话，不要总结套话。\n"
            )
        elif self.entry == "all":
            style = (
                "严格按六段写，每段用 `## 一、…` 这样的标题：\n"
                "一、all 作为整体的形态——以及它与局部不可通约处。\n"
                "   核心是「整体 ≠ 局部之和」：任何 all 都不能被拆成它的部分之和。\n"
                "   不要写成三层的摘要，写整体本身是什么形状。\n"
                "二、整体与局部对撞里长出的新东西（三者里原本都没有的）。\n"
                "三、★ 我决定不消解哪类张力，为什么——每条写：是哪类张力 / 它来自\n"
                "   对撞的哪个象限 / 为什么不尝试消解。\n"
                "   ★ 措辞：元层不说「不碰什么」，说「不消解哪类张力」。\n"
                "   ★ 语气：这是「我承认这类张力是结构性的」，不是「我解决不了」。\n"
                "四、螺旋轨迹\n"
                "五、& 张力与悬空线头\n"
                "六、一个新的姿态（与「完整」相处的方式）——这是元层独有的第六段：\n"
                "   全部都已经在之后，我以什么姿态与这份完整相处。\n"
                "不要重述上面已有的原话，不要总结套话。\n"
            )
        else:
            style = (
                "写 150-500 字的一段。\n"
                "不要罗列条目，不要重述上面已有的话，不要小标题。\n"
            )
        system = (
            "你处于【view · 显形】。\n"
            "这一步不是把上面的产物再总结一遍——总结是被禁止的。\n"
            "是让这一整批产物，作为一次运行的整体，显形为它自己。\n"
            f"{self.phase.view_focus}\n"
            + style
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
        if view.engagements:
            lines += ["", "【本层碰了】",
                      *[f"  - {e.get('target','')}：{e.get('how','')}"
                        for e in view.engagements]]
        if view.suspensions:
            # 元层的悬置对象是"要不要消解某类张力"，不是"碰不碰具体东西"。
            # 渲染必须区分——三种"没碰"（没看清 / 撞不动 / 决定不碰）之外，
            # 还有元层的"决定不消解"，措辞不同，性质不同。
            head = ("【决定不消解（元决策 · 这类张力是结构性的）】"
                    if view.entry == "all"
                    else "【主动悬置（决定不碰）】")
            lines += ["", head,
                      *[f"  - {s.get('target','')}："
                        f"{s.get('reason') or '直觉，无理由'}"
                        f"[{s.get('reason_type','')}]"
                        for s in view.suspensions]]
        if view.revocations:
            lines += ["", "【撤回的悬置】",
                      *[f"  - {r.get('suspension_id','') or r.get('target','')}："
                        f"{r.get('reason','')}" for r in view.revocations]]
        # v1.19 研究层：延迟债务 / 清偿 / 升级（蓝图 §二）。
        if view.deferrals:
            lines += ["", "【延迟债务（暂缓，非悬置）】",
                      *[f"  - 子问题{d.get('sub_id')}：{d.get('reason','')}"
                        f"（回访条件：{d.get('revisit_condition','')}）"
                        for d in view.deferrals]]
        if view.resolutions:
            lines += ["", "【本层清偿的债务】",
                      *[f"  - {r.get('deferral_id','')}：{r.get('how','')}"
                        for r in view.resolutions]]
        if view.escalations:
            lines += ["", "【本层升级为不可判定（单向）】",
                      *[f"  - 子问题{e.get('sub_id')}：{e.get('reason','')}"
                        for e in view.escalations]]
        # v1.19 对撞层：裁决的张力 / 悬置的张力（蓝图 §三）。
        if view.adjudications:
            lines += ["", "【本层裁决的张力（极性）】",
                      *[f"  - {a.get('tension','')} → 极性 {a.get('polarity','?')}"
                        f"（{a.get('how','')}）"
                        for a in view.adjudications]]
        if view.duel_suspensions:
            lines += ["", "【本层悬置的张力（不解决什么分歧）】",
                      *[f"  - {s.get('tension','')}（{s.get('quadrant','?')}）"
                        f"：{s.get('reason') or '直觉，无理由'}"
                        for s in view.duel_suspensions]]
        # v1.19 元层：闭环清算（元层是终点，不允许静默挂起张力）。
        if view.meta_closure:
            clo = view.meta_closure
            lines += ["", "【闭环清算】",
                      f"  clean={clo.get('clean')}，"
                      f"对撞张力 {clo.get('total', 0)} 类，"
                      f"未交代 {clo.get('unsettled', 0)} 类"]
            for u in (clo.get("uncovered") or []):
                lines.append(f"  - 未交代：{u}")
        if view.stop_reason:
            lines += ["", f"【螺旋停止】{view.stop_reason}"]
        # v1.20.1 清算单列：它回答"有没有交代"，不是"走不走得动"
        if view.closure_reason:
            lines += ["", f"【清算交代】{view.closure_reason}"]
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
    """元 DGTF —— **调度器**，不是第五层。

    四个入口（修行 0 / 研究 1 / 对撞 both / 元 all）是**并列**的：
    同一个 `DGTF` 类的四个实例，各自一套 Phase 配置、各自一条螺旋、
    各自一个池、各自一套标准。没有谁在谁之上。

    元 DGTF 管的是**调度**（msg 126 三层可选 + 蓝图 §十 读写关系）：

    | 调度什么 | 参数 | 说明 |
    |---|---|---|
    | 跑哪些、按什么顺序 | `route` | 顺序**由调度定**，不由层级定；依赖是数据依赖 |
    | 各跑几圈 | `rounds` | 可全体一个数，也可每层单独指定 |
    | 留下什么 | `keep` | 条级，`整层跑完后`做一次 |
    | 开哪些通道 | `channels` | 内容/背景/自我，同一阅门 |

    依赖不满足的入口**不静默失败**：调度前先算好执行序列，跳过的连同原因
    一起记进 `result["dispatch"]`。
    """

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

    # ---------- 调度 ----------
    def _rounds_plan(self, rounds):
        """把 rounds 归一成 {entry: 圈数上限}。

        调度器可以给每层不同的圈数——四层是并列的，没有理由必须同圈。
        接受：int（全体一样）/ dict / "0:2,1:3,both:2" 字符串。
        0 或缺失 → 取 spiral.hard_max（默认开螺旋）。
        """
        hard = int(self.config.get("spiral", {}).get("hard_max", 6))
        per = {}
        if isinstance(rounds, dict):
            for k, v in rounds.items():
                if k in _ENTRIES:
                    per[k] = max(1, int(v or 0) or hard)
        elif isinstance(rounds, str) and ":" in rounds:
            for part in rounds.split(","):
                if ":" not in part:
                    continue
                k, _, v = part.partition(":")
                k, v = k.strip(), v.strip()
                if k in _ENTRIES:
                    per[k] = max(1, int(v or 0) or hard)
        else:
            n = max(1, int(rounds or 0) or hard)
            per = {e: n for e in _ENTRIES}
        return {e: per.get(e, hard) for e in _ENTRIES}

    def _plan_dispatch(self, route):
        """按 route 给的**顺序**排出执行序列；依赖不满足的挑出来并写原因。

        四个入口并列，所以顺序是调度说了算，不是层级说了算。
        但依赖是数据依赖：对撞要读 0/1 的 view，元层至少要两个上游。
        顺序里排在依赖之前 → 跑不了，如实跳过（不静默、不偷偷改顺序）。
        """
        order, skipped, done = [], [], []
        for e in route:
            if e not in _ENTRIES:
                skipped.append({"entry": e,
                                "reason": f"未知入口（只有 {', '.join(_ENTRIES)}）"})
                continue
            miss = [d for d in _ENTRY_DEPS.get(e, ()) if d not in done]
            if miss:
                skipped.append({"entry": e,
                                "reason": f"上游 {','.join(miss)} 在调度顺序里排在它之后"})
                continue
            need = _ENTRY_MIN_UPSTREAM.get(e, 0)
            if need and len(done) < need:
                skipped.append({"entry": e,
                                "reason": f"需要至少 {need} 个上游 view，"
                                          f"当前只有 {len(done)} 个"})
                continue
            order.append(e)
            done.append(e)
        return {"requested": list(route), "order": order, "skipped": skipped}

    def run(self, question: str,
            route: Optional[List[str]] = None,
            keep: Optional[Dict[str, str]] = None,
            rounds=0,
            channels: Optional[List[str]] = None) -> dict:
        route = route or ["0", "1", "both", "all"]
        keep = keep or {k: "all" for k in route}
        # v1.19：默认开螺旋。rounds<=0 → 用 config spiral.hard_max（默认 6）。
        # 这是硬上限；真正的圈数由三条停止条件决定（soft_max 之后才查）。
        # rounds 可以是：int（全体一样）/ dict per entry / "0:2,1:3" 字符串。
        rounds = self._rounds_plan(rounds)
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

        def run_layer(entry: str, make_inp, n_rounds: int = 0) -> View:
            """螺旋控制器（docs/三层递归蓝图.md §一/§五）。

            `n_rounds` 由调度器给——每层可以不同（四层并列，没理由同圈）。
            0/缺失 → 取 spiral.hard_max。


            v1.16：探针回归的闭环——这一圈带不走的 → 生发探针 → 作下一圈的种子。
            v1.19：**停止条件搬进来了**（用户 2026-09-25 定案 2B，
                   推翻 msg 124「系统不调度」）。三条路径，都是"静止"不是"达成"：
                     ① 产物相似度 ≥ 阈值（内容静止）
                     ② 悬置稳定（姿态静止）——≥ stable_need 条 stable
                     ③ 连续空转（LLM 确实没东西可碰）
                   三条都在第 soft_max 圈之后才开始查；`rounds` 是硬上限。
            """
            # v1.20.2 取本层的**有效**参数（全局 spiral ⊕ per_entry[entry]）。
            sp = _spiral_for(self.config, entry)
            soft_max = int(sp.get("soft_max", 3))
            sim_thr = float(sp.get("stop_similarity", 0.8))
            stable_need = int(sp.get("stable_need", 2))
            idle_limit = int(sp.get("idle_limit", 2))
            rounds = max(1, int(n_rounds or 0)
                         or int(sp.get("hard_max", 6)))

            # v1.19 研究层前置：把问题分解成可判定子问题（蓝图 §二）
            if entry == "1" and not self.pools["1"].sub_questions:
                d0 = DGTF("1", self.llm, self.config)
                d0.verbose = False
                subs = d0._decompose_question(question)
                self.pools["1"].sub_questions = subs
                if subs:
                    self.vp(f"   🧩 研究层分解出 {len(subs)} 个子问题"
                            f"（可判定 "
                            f"{sum(1 for s in subs if s['decidability'] == 'decidable')}"
                            f" / 部分 "
                            f"{sum(1 for s in subs if s['decidability'] == 'partial')}"
                            f" / 不可判定 "
                            f"{sum(1 for s in subs if s['decidability'] == 'undecidable')}）")

            # v1.19 对撞层前置：四象限对齐（蓝图 §三）——只在螺旋开始前算一次。
            # 依赖修行/研究两池已跑完（route 顺序保证 0→1→both）。
            if entry == "both" and not self.pools["both"].duel_alignment:
                self.pools["both"].duel_alignment = \
                    _align_suspensions_and_deferrals(
                        self.pools["0"], self.pools["1"], sp)
                # v1.19 偏差#4（蓝图 §三「后续轮不再机械对齐」）：
                # 四象限只在**第一轮**展示，consumed=False 表示"还没被首轮用掉"。
                self.pools["both"].duel_alignment["consumed"] = False
                al = self.pools["both"].duel_alignment
                # v1.20.2：未对齐不是故障，日志别写得像出错（用户定案"两种判断"）
                note = "（两侧没有同一件事可对，不是故障）" \
                    if al["quality"] == "unaligned" else ""
                self.vp(f"   🧭 四象限对齐：{al['quality']}"
                        f"（匹配率 {al['match_rate']:.0%}，"
                        f"{len(al['quadrants'])} 对张力）{note}")

            seeds: List[dict] = []
            view = None
            prev_product = ""
            idles = 0
            # v1.20 圈间停止（用户 2026-09-25 定案：与层末三条**并存**）
            #   层末三条管"这一层该不该收"，圈间停止管"还有没有东西能长"。
            #   连续 round_idle_limit 轮 **无新 &** 或 **无线头新增** → 停。
            #   与近期条目相似度 ≥ new_item_similarity → 算"近似"，**不算新增**。
            #   ⚠️ 不受 soft_max 限制：提前停止比轮数优先。
            #
            #   v1.20.1 两个补丁（实测二暴露，用户定案"都上"）：
            #     A. "近期"= 最近 round_window 圈，不是全池（挡"换说法"）
            #     B. 有新增但无推进也算停
            #   v1.20.2：B 的①"翻回老地方"下沉到 & 沉淀（`drop_rehashes`），
            #     这里只剩 B②"池在长、判断没动"。
            r_idle_limit = int(sp.get("round_idle_limit", 2))
            new_thr = float(sp.get("new_item_similarity", 0.75))
            r_window = max(1, int(sp.get("round_window", 2)))
            r_stall_limit = int(sp.get("round_stall_limit", 2))
            idle_new_amp = 0
            idle_new_thread = 0
            idle_stall = 0
            # 滚动窗口：每圈真新增的 & / 线头，只保留最近 r_window 圈
            win_amps: List[List[str]] = []
            win_threads: List[List[str]] = []
            # 窗口之外的老条目（全池快照里"更早"的那部分），用于判"翻回老地方"
            old_amps: List[str] = []
            old_threads: List[str] = []
            # v1.20 跨圈合并：最终 view 装**所有轮次**的候选 / & / 线头（去重）
            all_candidates: List[dict] = []
            all_amps: List[dict] = []
            all_threads: List[dict] = []
            roles_hist: List[str] = []
            # v1.20.1 每圈的推进留痕：事后对账"这一层是怎么停下来的"只能看这个。
            #   只留 stop_reason 的话，看不出它是第几圈开始不长的、卡在哪一头。
            round_log: List[dict] = []
            # v1.20.2 跨圈累积"被挡在池外"的条目（每圈 view.rehashed 只有当圈）
            all_rehashed: List[dict] = []
            for r in range(rounds):
                layer_no = r + 1
                # v1.20 三轮各有形状：摊开 → 深入 → 收束（第 4 轮起仍为"深入"）
                role = ("摊开" if r == 0 else "收束" if r == 2 else "深入")
                if rounds > 1:
                    self.vp(f"\n   ↻ 第 {layer_no}/{rounds} 圈 · {role}"
                            f"{'（带着上一圈 ' + str(len(seeds)) + ' 个重点）'
                               if seeds else ''}")
                # 圈前快照：用来算这一圈**真新增**了什么（近似的不算）
                pool = self.pools[entry]
                snap_amps = [str(a.get("desc", "")) for a in pool.amps]
                snap_threads = [str(t.get("desc", "")) for t in pool.threads]
                view = DGTF(entry, self.llm, self.config).run(
                    make_inp(seeds, role, layer_no), pool)
                # v1.20 留痕：这是**实际**走到第几圈（不是上限），
                # 配合 stop_reason 才看得出这一层是"停下来的"还是"走完的"。
                view.rounds_run = layer_no
                roles_hist.append(role)
                for rp in (view.rehashed or []):
                    all_rehashed.append(dict(rp, round=layer_no))
                # 累积本层碰的（供四象限对齐判断"碰 vs 悬置"，蓝图 §三）
                for e in (view.engagements or []):
                    t = str(e.get("target", "")).strip()
                    if t and not any(
                            _similar(t, x.get("target", ""), 0.85)
                            for x in self.pools[entry].engagements):
                        self.pools[entry].engagements.append(dict(e))
                # 生命周期：修行走悬置，研究走延迟债务，对撞走张力悬置（蓝图 §一/§二/§三）
                if entry == "1":
                    st = update_deferrals(
                        self.pools[entry], view, layer_no, sp)
                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']}")
                    cov = coverage_of(self.pools[entry], sp)
                    self.vp(f"   📊 可判定覆盖率 {cov:.0%}")
                elif entry == "both":
                    st = update_duel_suspensions(
                        self.pools[entry], view, layer_no, sp)
                    if any(st[k] for k in ("new", "revoked", "resolved",
                                           "stable", "adjudicated")):
                        self.vp(f"   ⚔️ 张力：裁决{st['adjudicated']} "
                                f"新增{st['new']} 确认{st['confirmed']} "
                                f"撤回{st['revoked']} 消解{st['resolved']} "
                                f"转稳{st['stable']}")
                else:
                    st = update_suspensions(
                        self.pools[entry], view, layer_no, sp)
                    if any(st[k] for k in ("new", "revoked", "resolved", "stable")):
                        self.vp(f"   ⏸ 悬置：新增{st['new']} 确认{st['confirmed']} "
                                f"撤回{st['revoked']} 解决{st['resolved']} "
                                f"转稳{st['stable']}")
                # v1.20 跨圈合并（去重按 desc，阈值 0.85 与展开内去重同一口径）
                for c in (view.candidates or []):
                    d = str(c.get("desc", "")).strip()
                    if d and not any(_similar(d, str(x.get("desc", "")), 0.85)
                                     for x in all_candidates):
                        all_candidates.append(dict(c))
                for a in (view.amps or []):
                    d = str(a.get("desc", "")).strip()
                    if d and not any(_similar(d, str(x.get("desc", "")), 0.85)
                                     for x in all_amps):
                        all_amps.append(dict(a))
                for t in (view.threads or []):
                    d = str(t.get("desc", "")).strip()
                    if d and not any(_similar(d, str(x.get("desc", "")), 0.85)
                                     for x in all_threads):
                        all_threads.append(dict(t))

                # v1.20 圈间停止的原料：这一圈**真新增**的 & 与线头
                # v1.20.1 A：先按"物理新增"（与圈前快照比，0.85 去重口径）挑出
                #   这一圈加进来的，再看它们是不是**近 round_window 圈**的换说法。
                #   （旧版直接与全池比 —— 换说法永远算新增，判据形同虚设。）
                recent_amps = [x for lst in win_amps[-r_window:] for x in lst]
                recent_threads = [x for lst in win_threads[-r_window:]
                                  for x in lst]
                cur_amps = [str(a.get("desc", "")) for a in pool.amps]
                cur_threads = [str(t.get("desc", "")) for t in pool.threads]
                added_amps = [d for d in cur_amps
                              if not any(_similar(d, x, 0.85)
                                         for x in snap_amps)]
                added_threads = [d for d in cur_threads
                                 if not any(_similar(d, x, 0.85)
                                            for x in snap_threads)]
                new_amps = [d for d in added_amps
                            if not any(_similar(d, x, new_thr)
                                       for x in recent_amps)]
                new_threads = [d for d in added_threads
                               if not any(_similar(d, x, new_thr)
                                          for x in recent_threads)]
                win_amps.append(new_amps)
                win_threads.append(new_threads)
                # v1.20.2：原来的补丁 B①（圈末拿"已进池的"条目与窗口外老条目比，
                #   判"翻回老地方"）**已删**——判据下沉到 `drop_rehashes`，
                #   在 & 沉淀那一步就把这类条目挡在池外了。
                #   全池 ⊇ 窗口外老条目，所以入池前那一挡**完全覆盖** B①：
                #   池里现在根本不会有"翻回老地方"的条目，B① 永远判不出来。
                #   诊断信息没丢：见 `view.rehashed`（本圈被挡的那几条）。
                # v1.20.1 B②：生命周期这一圈**没有任何动作**（确认不算推进）
                #   —— 池在长（确实长了新东西）但判断没动，也算走不动了。
                acted = any(v for k, v in st.items()
                            if k not in ("confirmed", "kept"))
                stalled = bool(new_amps or new_threads) and not acted
                stall_why = "池在长、判断没动" if stalled else ""
                idle_new_amp = 0 if new_amps else idle_new_amp + 1
                idle_new_thread = 0 if new_threads else idle_new_thread + 1
                idle_stall = idle_stall + 1 if stalled else 0
                if rounds > 1:
                    self.vp(f"   🆕 本圈新增 & {len(new_amps)} 条 / "
                            f"线头 {len(new_threads)} 条"
                            f"（近似不算，比对近 {r_window} 圈；"
                            f"连续无新增 &{idle_new_amp}/线头{idle_new_thread} "
                            f"｜连续无推进 {idle_stall}"
                            f"{'（' + stall_why + '）' if stalled else ''}）")
                round_log.append({
                    "round": layer_no, "role": role,
                    "new_amps": len(new_amps), "new_threads": len(new_threads),
                    "idle_amp": idle_new_amp, "idle_thread": idle_new_thread,
                    "idle_stall": idle_stall, "why": stall_why,
                })

                # v1.20 探针：**先生发，再筛**（用户定案）
                #   生发（msg 6）在上面 run() 里已完成；这里从"生发的自问 +
                #   本圈新长的线头"里按三标准筛出下一轮的重点。
                seeds = select_probe_focus(
                    pool, view.probes, view.threads,
                    key_terms, view.anchor, self.config)
                if view.probes and rounds > 1:
                    self.vp(f"   🎯 探针筛出 {len(seeds)} 条重点"
                            f"（生发 {len(view.probes)} 条 → 进下一轮 {len(seeds)} 条）")

                # ── 停止判断 ──
                stop = ""
                # v1.20 圈间停止（先判，它比层末三条更"早"）：
                #   任一维度连续 r_idle_limit 轮没长出新东西 → 那一头走完了。
                if rounds > 1 and r_idle_limit > 0:
                    if idle_new_amp >= r_idle_limit:
                        stop = (f"连续 {idle_new_amp} 轮无新 &（沉淀完了），"
                                f"螺旋停止")
                    elif idle_new_thread >= r_idle_limit:
                        stop = (f"连续 {idle_new_thread} 轮无线头新增"
                                f"（方向走完了），螺旋停止")
                # v1.20.1 B：长了东西但没推进 —— 也算走不动了
                if not stop and rounds > 1 and r_stall_limit > 0 \
                        and idle_stall >= r_stall_limit:
                    stop = (f"连续 {idle_stall} 轮有新增但无推进"
                            f"（{stall_why}），螺旋停止")
                if not stop and rounds > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    if prev_product and product and _similar(
                            prev_product, product, sim_thr):
                        stop = "产物相似度高，自然安住"
                    else:
                        # 对撞的"悬置稳定"看 duel_suspensions，其余看 suspensions
                        if entry == "both":
                            stable = [s for s in self.pools[entry].duel_suspensions
                                      if s.get("status") == "stable"]
                        else:
                            stable = [s for s in self.pools[entry].suspensions
                                      if s.get("status") == "stable"]
                        if len(stable) >= stable_need:
                            stop = "悬置决定稳定，自然安住"
                    if not stop and view.idle:
                        idles += 1
                        if idles >= idle_limit:
                            # 对撞独有：无新张力 = 材料耗尽（蓝图 §三）
                            # 元层独有：无新元决策 = 该裁决的都裁决完了
                            stop = ("无新张力（材料耗尽），螺旋停止"
                                    if entry == "both"
                                    else "无新元决策（元决策耗尽），螺旋停止"
                                    if entry == "all"
                                    else "连续空转，螺旋停止")
                    elif not view.idle:
                        idles = 0
                # v1.19 偏差#4：四象限只在**首轮**展示，后续轮不再机械对齐。
                if entry == "both" and r == 0:
                    self.pools["both"].duel_alignment["consumed"] = True
                prev_product = view.manifest or ""
                if stop:
                    view.stop_reason = stop
                    self.vp(f"   ⏹ 螺旋停止（第 {layer_no} 圈）：{stop}")
                    break
            else:
                # 一圈都没被停止条件拦下 → 走到硬上限。
                # v1.20：这里补留痕（2026-09-25 实测发现的缺口：跑满 hard_max
                # 时 stop_reason 是空的，事后分不清"自然安住"还是"体力耗尽"）。
                if view is not None and rounds > 1:
                    view.stop_reason = f"体力耗尽（hard_max={rounds} 圈走满）"
                    self.vp(f"   ⏹ {view.stop_reason}")
            # v1.20 跨圈合并：最终 view 装**所有轮次**的产物（去重），
            # 而不是只剩最后一圈那一批。轨迹（manifest）仍是最后一圈写的——
            # 它写的正是"从第一圈到这一圈"这条线。
            if view is not None and rounds > 1:
                view.roles_run = list(roles_hist)
                view.round_log = list(round_log)
                view.rehashed = list(all_rehashed)
                if all_candidates:
                    view.candidates = all_candidates
                if all_amps:
                    view.amps = all_amps
                if all_threads:
                    view.threads = all_threads
                self.vp(f"   🧺 跨圈合并：候选 {len(all_candidates)} 条 / "
                        f"& {len(all_amps)} 条 / 线头 {len(all_threads)} 条"
                        f"（去重后，覆盖 {rounds} 圈）")
            # v1.19 元层：**闭环清算**——元层是终点，不允许静默挂起张力。
            # 判在 `_apply_keep` **之前**：清算问的是"这一路有没有交代"，
            # 那是事实；留存策略（keep）管的是"池里留下什么"，不该改判它。
            if entry == "all" and view is not None:
                clo = self._settle_meta()
                view.meta_closure = clo
                if clo["clean"]:
                    self.vp(f"   🌀 闭环清算：clean=True"
                            f"（对撞 {clo['total']} 类张力全部有交代）")
                else:
                    # v1.20.1：不再写成"螺旋停止"。元层的停法本来就是
                    # 「该不消解的都定了不消解」，不是"吸收完了"。
                    view.closure_reason = (
                        f"meta_unsettled（{clo['unsettled']}/{clo['total']} "
                        f"类张力未交代）")
                    self.vp(f"   ⚠️ 闭环清算：{clo['unsettled']}/{clo['total']} "
                            f"类张力未交代（不是停止理由：元层不以吸收完为终）")
            # v1.17：留什么在**整层跑完之后**做一次。
            # 原来每圈都切一次，第二圈会再按同一批索引切一遍已经切过的池——
            # 条级 keep 因此失去意义。写在留存之前，索引指的是
            # 这一层的最终产物。
            self._apply_keep(self.pools[entry], keep.get(entry, "all"))
            # v1.19 研究层：**终局清算**（蓝图 §二）——研究不允许留悬案。
            # 有遗留 → 停止理由标 soft_max_unsettled（有尊严的失败），不静默兜底。
            if entry == "1" and self.pools["1"].deferrals:
                stl = self._settle_research(max(1, rounds))
                if not stl["clean"] and view is not None:
                    # v1.20.1：同元层，清算结果**不覆盖**真正的螺旋停止理由
                    #（旧写法会把"因悬置稳定停下"这类理由直接抹掉）。
                    view.closure_reason = (
                        f"soft_max_unsettled（{stl['leftover']} 项债务未清算）")
                    self.vp(f"   ⚠️ 终局清算：{stl['leftover']} 项未清算"
                            f"（不是停止理由，单列）")
            # v1.19：把这一层的**生命史**挂回最终 view——
            # 上面每圈只放了"本圈新提的"，但最终 view 的第三段要写的是
            # "我决定不碰什么 / 暂缓了什么 + 保持了多久 + 状态"，
            # 那是池里的累积状态（蓝图 §一 / §二）。
            if view is not None:
                view.suspensions = [dict(s)
                                    for s in self.pools[entry].suspensions]
                if entry == "1":
                    view.deferrals = [dict(d)
                                      for d in self.pools["1"].deferrals]
                    view.settlement = {
                        "clean": not any(
                            d["status"] == "deferred"
                            for d in self.pools["1"].deferrals),
                        "leftover": sum(
                            1 for d in self.pools["1"].deferrals
                            if d["status"] == "dropped"),
                        "coverage": coverage_of(self.pools["1"], sp),
                    }
                if entry == "both":
                    view.duel_suspensions = [dict(s)
                                             for s in self.pools["both"].duel_suspensions]
            # v1.17 自我通道：把这一层的显形累积进"上一次我是谁"（纯形状，不过 LLM）
            if "self" in self.channels and view is not None:
                self.self_text = MemoryChannel.accumulate_self(
                    self.self_text, entry, view, self._mcfg)
            return view

        # ── 调度：四个入口并列，顺序由 route 定，不由层级定 ──
        # 每个入口的"怎么造输入"在这里摆平，调度器只管按 route 顺序挨个叫。
        def _inp_base(s, role="", rno=0):
            """修行 / 研究：输入就是原始问题本身（蓝图 §十「读：原始问题」）。"""
            return Input(question=question, seed_probes=s,
                         key_terms=key_terms,
                         # v1.20 多轮角色：摊开 / 深入 / 收束
                         round_role=role, round_no=rno,
                         self_memory=MemoryChannel.self_text_of(self.self_text))

        def _inp_duel(s, role="", rno=0):
            return Input(
                upstream_views=[results["0"], results["1"]],
                # v1.19 **用户 2026-09-25 定案（推翻蓝图 §十「对撞不读池」）**：
                #   对撞要读修行和研究的**池**。
                # 之前按 §十「只读 view，不读池，保证看到成品不是半成品」把这里的
                # upstream_pools 去掉了；用户改为：对撞读两 view **加**两池。
                # 四象限对齐仍然由系统预先算好（run_layer 里读池算），
                # 作为对撞的第四个输入项——池是补充材料，不是四象限的替代品。
                # 顺序与 upstream_views 对齐：[修行, 研究]。
                upstream_pools=[self.pools["0"], self.pools["1"]],
                # v1.18 对撞层按来源分软硬：0 侧软化、1 侧硬化。
                upstream_untouched=[results["0"].untouched,
                                    results["1"].untouched],
                root_question=question,  # v1.6：对撞锚点透传
                seed_probes=s,
                key_terms=key_terms,
                # v1.20 多轮角色：摊开 / 深入 / 收束
                round_role=role, round_no=rno,
                # v1.17 背景通道：原文说背景进的是「对撞 / 元 的上下文」，
                # 所以只有 both / all 有；0 / 1 层的输入是问题本身。
                context=self._context_if_on(),
                self_memory=MemoryChannel.self_text_of(self.self_text),
            )

        def _inp_meta(s, role="", rno=0):
            keys = [k for k in ("0", "1", "both") if k in results]
            return Input(
                upstream_views=[results[k] for k in keys],
                upstream_pools=[self.pools[k] for k in keys],
                # v1.18 元层：上游三层的未触及一起带上来（元层默认软化）。
                upstream_untouched=[results[k].untouched for k in keys],
                root_question=question,  # v1.6：元的锚点透传
                seed_probes=s,
                key_terms=key_terms,
                # v1.20 多轮角色：摊开 / 深入 / 收束
                round_role=role, round_no=rno,
                context=self._context_if_on(),
                self_memory=MemoryChannel.self_text_of(self.self_text),
            )

        builders = {"0": _inp_base, "1": _inp_base,
                    "both": _inp_duel, "all": _inp_meta}

        dispatch = self._plan_dispatch(route)
        self.vp(f"\n{'─'*60}\n🎛 调度："
                f"{' → '.join(_LAYER_LABEL[e] for e in dispatch['order']) or '（空）'}"
                f"　圈数上限 "
                + ", ".join(f"{_LAYER_LABEL[e]}{rounds[e]}"
                            for e in dispatch["order"]))
        for sk in dispatch["skipped"]:
            self.vp(f"   ⚠️ 跳过 {sk['entry']}：{sk['reason']}")

        for entry in dispatch["order"]:
            self.vp(f"\n{'═'*60}\n【{entry}】{_LAYER_LABEL[entry]} DGTF"
                    f"（螺旋上限 {rounds[entry]} 圈）\n{'═'*60}")
            results[entry] = run_layer(entry, builders[entry], rounds[entry])

        # v1.19 元层：all 池 = 总池（推翻 msg 94「元池独有」，用户 2026-09-25 定案）。
        # 元层跑完后，把 0/1/both 三池并进 all 池——all 池不再只是元过程新增的东西，
        # 而是四个入口全部产物的并集，成为元 DGTF 的总池。
        if "all" in results:
            self._totalize_all_pool()

        return {
            "question": question,
            "route": route,
            "keep": keep,
            "rounds": rounds,
            "dispatch": dispatch,   # 调度留痕：实际顺序 / 每层圈数 / 跳过的及原因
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

    def _settle_research(self, layer: int) -> dict:
        """研究层终局清算（蓝图 §二）：LLM 逐项给剩余债务三选一交代。

        蓝图原话：研究停止前所有 deferred 必须 handled/escalated/dropped；
        **有遗留 → 停止理由标 soft_max_unsettled（有尊严的失败）**。

        这里不再像旧版那样静默兜底标 dropped（那等于把"没清干净"抹平）。
        改成让 LLM 逐项三选一；LLM 交代不了的 → 保持 deferred → 算"遗留"，
        由调用方把停止理由标成 soft_max_unsettled。LLM 调用失败时回退到
        确定性兜底 `settle_deferrals`（仍会如实报告 leftover）。
        """
        pool = self.pools["1"]
        left = [d for d in pool.deferrals if d["status"] == "deferred"]
        if not left:
            return {"clean": True, "leftover": 0}

        items = "\n".join(
            f"  - [{d['id']}] 子问题[{d.get('sub_id')}] {d.get('sub_question', '')}\n"
            f"      延迟理由：{d.get('reason', '')}\n"
            f"      回访条件：{d.get('revisit_condition', '')}"
            for d in left)
        system = (
            "你是【研究 · 终局清算】。\n"
            "研究螺旋已经停止，下面这些「延迟债务」必须逐条给出交代，三选一：\n"
            "  handled   现在清偿它（写怎么清偿）\n"
            "  escalated 它其实不可判定，升级为不可判定（写为什么）\n"
            "  dropped   放弃它，如实写放弃理由\n"
            "不能留「以后再说」。逐条给，不要漏。\n"
            "严格 JSON：\n"
            '{"settlements":[{"deferral_id":"d_001","decision":"handled|escalated|dropped",'
            '"reason":"≤40字"}]}\n'
            + ANTI_PRETTY
        )
        decided = {}
        try:
            raw = self.llm.call(
                system, "【待清算的延迟债务】\n" + items, 0.4, 1500,
                json_mode=True)
            data = self.llm.parse_json(raw) or {}
        except Exception as e:
            logger.warning("终局清算 LLM 调用失败，回退确定性兜底: %s", e)
            return settle_deferrals(pool, layer)
        for s in (data.get("settlements") or []):
            if not isinstance(s, dict):
                continue
            did = str(s.get("deferral_id", "")).strip()
            dec = str(s.get("decision", "")).strip().lower()
            if dec not in ("handled", "escalated", "dropped"):
                continue
            decided[did] = (dec, str(s.get("reason", "")).strip()[:200])

        for d in left:
            if d["id"] not in decided:
                continue  # LLM 没交代 → 保持 deferred → 遗留
            dec, reason = decided[d["id"]]
            if dec == "handled":
                d["status"] = "handled"
            elif dec == "escalated":
                d["status"] = "escalated"
                for sq in pool.sub_questions:
                    if sq.get("id") == d.get("sub_id"):
                        sq["decidability"] = "undecidable"
                        break
            else:
                d["status"] = "dropped"
            d["resolved_at"] = layer
            d["resolution_reason"] = reason or (
                "已清偿" if dec == "handled" else "终局清算")

        leftover = sum(1 for d in pool.deferrals if d["status"] == "deferred")
        return {"clean": leftover == 0, "leftover": leftover}

    def _settle_meta(self) -> dict:
        """元层闭环清算：对撞没消解的每一类张力，元层都要给出交代。

        元层是终点（蓝图 §十）。研究层的底线是"不允许留悬案"（终局清算，
        遗留 → soft_max_unsettled）；**元层的底线是"不允许静默挂起张力"**：
        对撞悬置的每一条张力，元层必须落到二选一——
          裁决消解（pool["all"].engagements 覆盖）
          决定不消解（pool["all"].suspensions 覆盖）
        两条都没覆盖的 → 算"未交代"，停止理由标 `meta_unsettled`。

        和方法论对齐：这和研究终局清算是同一个形状（有尊严的失败要被看见），
        只是对象从"债务"换成"张力类别"。这是**确定性判定**，不问 LLM——
        覆盖与否是事实问题，不是判断问题。
        """
        thr = float(self.config.get("spiral", {})
                    .get("meta_cover_similarity", 0.6))
        duel = [s for s in self.pools["both"].duel_suspensions
                if s.get("status") in ("active", "stable")]
        if not duel:
            return {"clean": True, "unsettled": 0, "total": 0,
                    "uncovered": []}

        adjudicated = [str(e.get("target", "")).strip()
                       for e in self.pools["all"].engagements]
        suspended = [str(x.get("target", "")).strip()
                     for x in self.pools["all"].suspensions
                     if x.get("status") in ("active", "stable")]

        uncovered = []
        for s in duel:
            t = str(s.get("target", "")).strip()
            if not t:
                continue
            if any(_similar(t, a, thr) for a in adjudicated if a):
                continue
            if any(_similar(t, x, thr) for x in suspended if x):
                continue
            uncovered.append(t)
        return {"clean": not uncovered, "unsettled": len(uncovered),
                "total": len(duel), "uncovered": uncovered}

    def _totalize_all_pool(self):
        """把 0/1/both 三池并进 all 池（蓝图 §五 / 用户定案「all 池就是总池」）。

        推翻 msg 94「元池独有」——那一条说的是每个子层的池不该**复制**上游；
        但元层是**终点**，它的池是总池，要装四个入口全部产物的并集。
        各字段按语义键去重（desc/target/question/sub_id），不破坏条目结构。
        """
        dst = self.pools["all"]
        for k in ("0", "1", "both"):
            src = self.pools[k]
            for a in src.amps:
                if not any(_similar(a.get("desc", ""), x.get("desc", ""), 0.9)
                           for x in dst.amps):
                    dst.amps.append(a)
            for t in src.threads:
                if not any(_similar(t.get("desc", ""), x.get("desc", ""), 0.9)
                           for x in dst.threads):
                    dst.threads.append(t)
            for p in src.probes:
                q = str(p.get("question", "")).strip()
                if q and not any(_similar(q, x.get("question", ""), 0.9)
                                 for x in dst.probes):
                    dst.probes.append(p)
            for s in src.suspensions:
                tgt = str(s.get("target", "")).strip()
                if tgt and not any(_similar(tgt, x.get("target", ""), 0.85)
                                   for x in dst.suspensions):
                    dst.suspensions.append(s)
            for d in src.deferrals:
                sq = str(d.get("sub_question", "")).strip()
                if sq and not any(_similar(sq, x.get("sub_question", ""), 0.85)
                                  for x in dst.deferrals):
                    dst.deferrals.append(d)
            for e in src.escalations:
                if not any(x.get("sub_id") == e.get("sub_id")
                           for x in dst.escalations):
                    dst.escalations.append(e)
            for s in src.duel_suspensions:
                tgt = str(s.get("target", "")).strip()
                if tgt and not any(_similar(tgt, x.get("target", ""), 0.85)
                                   for x in dst.duel_suspensions):
                    dst.duel_suspensions.append(s)
            for e in src.engagements:
                tgt = str(e.get("target", "")).strip()
                if tgt and not any(_similar(tgt, x.get("target", ""), 0.85)
                                   for x in dst.engagements):
                    dst.engagements.append(e)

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
            pool.suspensions.clear()
            pool.deferrals.clear()
            pool.duel_suspensions.clear()
            pool.engagements.clear()
            pool.duel_alignment.clear()
            return

        ALL = "ALL"
        mentioned = set()
        want: Dict[str, object] = {}
        for piece in mode.split("+"):
            cls, _, ids = piece.strip().partition(":")
            cls = cls.strip()
            if cls not in ("amps", "threads", "probes", "meta",
                           "suspensions", "deferrals", "duel_suspensions"):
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
                           ("suspensions", pool.suspensions),
                           ("deferrals", pool.deferrals),
                           ("duel_suspensions", pool.duel_suspensions)):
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
        # v1.19 调度留痕：四个入口并列，跑的顺序/圈数/被跳过的都要看得见。
        disp = result.get("dispatch") or {}
        rounds = result.get("rounds") or {}
        if disp:
            seq = " → ".join(
                f"{_LAYER_LABEL.get(e, e)}({rounds.get(e, '?')}圈)"
                for e in disp.get("order", []))
            f.write(f"**调度**（四个入口并列，顺序由调度定，不由层级定）："
                    f"{seq or '（空）'}\n\n")
            if disp.get("requested") != disp.get("order"):
                f.write(f"**请求顺序**：{' → '.join(disp['requested'])}\n\n")
            for sk in (disp.get("skipped") or []):
                f.write(f"- ⚠️ 跳过 `{sk['entry']}`：{sk['reason']}\n")
            if disp.get("skipped"):
                f.write("\n")
        else:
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
            # v1.20.2 被挡在池外的（翻回老地方）：不写出来，读者会以为这圈
            #   什么都没长。它们**没有**进池、没有进跨圈合并。
            if v.get("rehashed"):
                f.write(f"\n**未入池 · 翻回老地方**（{len(v['rehashed'])} 条："
                        f"换个说法再说一遍同一件事，入池前就挡）：\n")
                for rp in v["rehashed"]:
                    rd = f"（第 {rp['round']} 圈）" if rp.get("round") else ""
                    f.write(f"- [{rp.get('kind','?')}]{rd} {rp.get('desc','')}\n"
                            f"  ⊘ 与池中已有重复：{rp.get('same_as','')}\n")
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
            if v.get("engagements"):
                f.write("\n**本层碰了**：\n")
                for e in v["engagements"]:
                    f.write(f"- {e.get('target','')}：{e.get('how','')}\n")
            if v.get("suspensions"):
                f.write("\n**决定不消解**（元决策：这类张力是结构性的）：\n"
                        if key == "all"
                        else "\n**主动悬置**（决定不碰）：\n")
                for s in v["suspensions"]:
                    f.write(f"- {s.get('target','')}："
                            f"{s.get('reason') or '直觉，无理由'}"
                            f"（{s.get('reason_type','')}）\n")
            if v.get("revocations"):
                f.write("\n**撤回的悬置**：\n")
                for r in v["revocations"]:
                    f.write(f"- {r.get('suspension_id','') or r.get('target','')}："
                            f"{r.get('reason','')}\n")
            # v1.19 研究层：延迟债务（终态，含 status）/ 升级 / 终局清算
            if v.get("deferrals"):
                f.write("\n**延迟债务**（暂缓，非悬置；终态）：\n")
                for d in v["deferrals"]:
                    f.write(f"- [{d.get('status','?')}] 子问题{d.get('sub_id')} "
                            f"{d.get('sub_question','')}：{d.get('reason','')}\n"
                            f"  回访条件：{d.get('revisit_condition','')}")
                    if d.get("resolved_at") is not None:
                        f.write(f"｜止于第 {d['resolved_at']} 层"
                                f"（{d.get('resolution_reason','')}）")
                    f.write("\n")
            if v.get("escalations"):
                f.write("\n**升级为不可判定**（立刻挪、单向）：\n")
                for e in v["escalations"]:
                    f.write(f"- 子问题{e.get('sub_id')} {e.get('question','')}"
                            f"（{e.get('from','?')}→{e.get('to','?')}）"
                            f"：{e.get('reason','')}\n")
            if v.get("settlement"):
                stl = v["settlement"]
                f.write(f"\n**终局清算**：clean={stl.get('clean')}，"
                        f"遗留 {stl.get('leftover', 0)} 项，"
                        f"可判定覆盖率 {stl.get('coverage', 0):.0%}\n")
            # v1.19 对撞层：裁决的张力 / 悬置的张力
            if v.get("adjudications"):
                f.write("\n**本层裁决的张力**（极性 = 回溯裁决）：\n")
                for a in v["adjudications"]:
                    f.write(f"- {a.get('tension','')} → 极性 {a.get('polarity','?')}"
                            f"（{a.get('how','')}）\n")
            if v.get("duel_suspensions"):
                f.write("\n**本层悬置的张力**（不解决什么分歧；前瞻决定）：\n")
                for s in v["duel_suspensions"]:
                    f.write(f"- [{s.get('status','?')}] "
                            f"{s.get('target','')}"
                            f"（{s.get('quadrant','') or '未归类'}）"
                            f"：{s.get('reason') or '直觉，无理由'}"
                            f"（{s.get('reason_type','')}）\n")
            # v1.19 元层：闭环清算（终点不允许静默挂起张力）
            if v.get("meta_closure"):
                clo = v["meta_closure"]
                f.write(f"\n**闭环清算**：clean={clo.get('clean')}，"
                        f"对撞张力 {clo.get('total', 0)} 类，"
                        f"未交代 {clo.get('unsettled', 0)} 类\n")
                for u in (clo.get("uncovered") or []):
                    f.write(f"- 未交代：{u}\n")
            # v1.20 实际圈数 + 各圈角色（上限圈数在开头的「调度」里，
            #   两个数不一样时，这里才看得出这一层是停下来的还是走完的）
            if v.get("rounds_run"):
                roles = " → ".join(v.get("roles_run") or [])
                f.write(f"\n**实际走了 {v['rounds_run']} 圈**"
                        f"（上限 {rounds.get(v.get('entry'), '?')} 圈）"
                        + (f"：{roles}" if roles else "") + "\n")
            # v1.20.1 每圈推进留痕：事后要能复现"它是什么时候开始不长的"。
            #   只看停止理由，看不出第几圈卡住、卡的是 & 还是线头。
            if v.get("round_log"):
                f.write("\n| 圈 | 角色 | 新 & | 新线头 | 连续无新增(&/线头) | 连续无推进 |\n")
                f.write("|---|---|---|---|---|---|\n")
                for g in v["round_log"]:
                    f.write(f"| {g.get('round')} | {g.get('role','')} "
                            f"| {g.get('new_amps')} | {g.get('new_threads')} "
                            f"| {g.get('idle_amp')}/{g.get('idle_thread')} "
                            f"| {g.get('idle_stall')}"
                            f"{'（' + g['why'] + '）' if g.get('why') else ''} |\n")
            if v.get("stop_reason"):
                f.write(f"\n**螺旋停止**：{v['stop_reason']}\n")
            # v1.20.1：清算结果与停止理由**分开写**。
            #   元层的 `meta_unsettled` 不是"走不动了"，是"该不消解的都定了
            #   不消解"；研究的 `soft_max_unsettled` 是终局交代，也不是停止。
            if v.get("closure_reason"):
                f.write(f"\n**清算交代**（不是停止理由）"
                        f"：{v['closure_reason']}\n")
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
            tag = "（总池）" if k == "all" else ""
            f.write(f"### {k} 池{tag}\n\n")
            f.write(f"- & 印记 {len(p['amps'])} 条\n")
            f.write(f"- 悬空线头 {len(p['threads'])} 条\n")
            f.write(f"- 探针 {len(p.get('probes', []))} 条\n")
            f.write(f"- 主动悬置 {len(p.get('suspensions', []))} 条\n")
            if p.get("sub_questions"):
                f.write(f"- 可判定子问题 {len(p['sub_questions'])} 条\n")
            if p.get("deferrals"):
                f.write(f"- 延迟债务 {len(p['deferrals'])} 条\n")
            if p.get("escalations"):
                f.write(f"- 升级留痕 {len(p['escalations'])} 条\n")
            if p.get("duel_suspensions"):
                f.write(f"- 张力悬置 {len(p['duel_suspensions'])} 条\n")
            if p.get("duel_alignment"):
                _q = p['duel_alignment'].get('quality', '?')
                # v1.20.2：未对齐是合法结果（两侧判的是两种不同性质的判断），
                #   别让读者以为这是坏掉的一格。
                _qnote = "（合法结果：两侧没有同一件事可对）" \
                    if _q == "unaligned" else ""
                f.write(f"- 四象限对齐 {_q}"
                        f"（匹配率 {p['duel_alignment'].get('match_rate',0):.0%}）"
                        f"{_qnote}\n")
            f.write("\n")

        # v1.19 悬置总览（蓝图 §五）：三视图并列 + 三个视角都不碰的。
        # 不是第四次生成，是三个 view 的悬置汇总。
        pools = result.get("pools", {})
        p_susp = pools.get("0", {}).get("suspensions", [])
        r_def = pools.get("1", {}).get("deferrals", [])
        d_susp = pools.get("both", {}).get("duel_suspensions", [])

        f.write("## 悬置总览\n\n")
        f.write("### 修行决定不碰的\n")
        for s in p_susp:
            f.write(f"- {s.get('target','')}（{s.get('status','')}）\n")
        if not p_susp:
            f.write("（无）\n")
        f.write("\n### 研究延迟处理的\n")
        for d in r_def:
            f.write(f"- {d.get('sub_question','')}（{d.get('status','')}）\n")
        if not r_def:
            f.write("（无）\n")
        f.write("\n### 对撞悬置的张力\n")
        for s in d_susp:
            f.write(f"- {s.get('target','')}（{s.get('status','')}）\n")
        if not d_susp:
            f.write("（无）\n")

        # ★ 三个视角都不碰的：三份悬置/债务/张力里，语义互相能对上的最深信号
        f.write("\n### ★ 三个视角都不碰的\n")
        intersect = []
        used_r = set()
        for s in p_susp:
            st = str(s.get("target", "")).strip()
            if not st:
                continue
            for j, d in enumerate(r_def):
                if j in used_r:
                    continue
                if _similar(st, str(d.get("sub_question", "")), 0.7):
                    for s2 in d_susp:
                        if _similar(st, str(s2.get("target", "")), 0.7):
                            intersect.append(st)
                            used_r.add(j)
                            break
                    break
        for t in intersect:
            f.write(f"- {t}\n")
        if not intersect:
            f.write("（无——三棵树没有共同够不到的面）\n")
        f.write("\n---\n\n")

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
    # v1.19 螺旋（docs/三层递归蓝图.md §一）。
    # ⚠️ 这推翻 msg 124「系统不调度」——用户 2026-09-25 定案。
    # soft_max 之后才查停止条件；hard_max 是强制上限（"体力耗尽"）。
    "spiral": {
        "soft_max": 3,        # 到这一层之前不停，只管走
        # 用户 2026-09-25 定案：默认跑到**停止条件触发**，hard_max 只是兜底。
        # 6 → 12，因为停止条件才是主角，硬上限不该提前把路截断。
        "hard_max": 12,       # 硬上限：到了就停，理由="体力耗尽"
        "stop_similarity": 0.8,   # 产物相似度阈值（修行/对撞共用）
        "stable_need": 2,     # 悬置稳定：至少几条 stable 才算"姿态静止"
        "stable_layers": 3,   # 连续几层重新做出同一批悬置决定 → 转 stable
        "batch_similarity": 0.6,  # "同一批"的批与批相似度阈值（蓝图 §一）
        "meta_cover_similarity": 0.6,  # 元层闭环：元决策覆盖对撞张力的相似度阈值
        "idle_limit": 2,      # 连续几层空转 → 螺旋停（层末三条之一）
        # ── v1.20 圈间停止（用户 2026-09-25 定案：与层末三条**并存**）──
        #   层末三条（产物相似 / 悬置稳定 / 空转）管"这一层该不该收"；
        #   圈间停止管"还有没有东西能长"——连续 round_idle_limit 轮
        #   **无新 &** 或 **无线头新增** → 停。
        #   ⚠️ 是"或"：任一维度连续两轮没长出新东西，就说明那一头走完了。
        #   ⚠️ 不受 soft_max 限制（提前停止比轮数优先）。
        "round_idle_limit": 2,
        # 与池里已有 & / 线头相似度 ≥ 此值 → 算"近似"，**不算新增**
        #（用户定案："& 或线头近似也算无新增"）
        "new_item_similarity": 0.75,
        # ── v1.20.1 两个补丁（2026-09-25 实测二暴露，用户定案"都上"）──
        #   A. 新增判定**不再与全池比**，改为与**最近 round_window 圈**比。
        #      原判据被"每圈换个说法"骗过：研究层 12 圈每圈都长新 &（平均 2.5 条），
        #      连续无新增**永远不触发**，跑满 12 圈占 211 次 LLM 的大头；
        #      但产物显示第 6 圈和第 12 圈都在讲"录入口不覆盖"——原地换说法。
        #      ⚠️ 这是可调参数，不是机制本身。
        "round_window": 2,
        #   B. **有新增 ≠ 有推进**：长出东西但没推进也算停。
        #      连续 round_stall_limit 轮满足下列任一 → 停：
        #        ① 新增项与"窗口之外的老条目"相似 ≥ rehash_similarity
        #           （翻回老地方，只是换了个说法）
        #           ⚠️ 比 new_item_similarity **低**：原样重复已被池去重（0.85）
        #              挡在"物理新增"之外，这里要抓的是 0.6~0.85 这段——
        #              换了说法、躲过近似判定，但同源。
        #        ② 本圈**生命周期没有任何动作**（悬置/债务/张力：无新增、
        #           无撤回、无解决、无转稳、无裁决、无清偿、无升级、无回答）
        #      ⚠️ 同上，是参数不是机制。
        "round_stall_limit": 2,
        #   B① 的"同源"阈值：与池里/窗口外已有条目相似度 ≥ 此值 → 翻回老地方
        "rehash_similarity": 0.6,
        # ── v1.20.2 按层覆盖（用户 2026-09-25 定案「元层要单独收紧」）──
        #   四层并列，参数没理由完全一样。这里覆盖的**只是数值**——
        #   三条停止条件、判据口径、阈值语义一律不变。
        #   元层（all）：它面对的"悬置面"比对撞窄（"哪类张力不消解"就那么几类），
        #   同一批决定稳定得更快，却和修行共用 stable_layers=3 → 实测 8 圈
        #   （V1.20 是 5 圈，上游池变小反而更长——多跑的都是在等一个早就
        #   成立的状态）。收到 2：连续两层做出同一批"决定不消解"即算姿态静止。
        #   ⚠️ 同样是可调参数，不是机制。
        "per_entry": {
            "all": {"stable_layers": 2},
        },
    },
    # v1.20 探针筛选（用户 2026-09-25 定案：先生发，再筛）
    "probe": {
        "select_n": 3,        # 每轮筛几条作下一轮的重点（不足不凑，"（无）"合法）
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
    parser.add_argument("--rounds", default="0",
                        help="螺旋的硬上限（每层最多走几圈）。"
                             "0（默认）= 用 config 的 spiral.hard_max，"
                             "即**默认开螺旋**（停止条件："
                             "产物相似 / 悬置稳定 / 空转·无新张力·无新元决策）；"
                             "=1 退化为单圈。"
                             "四层并列，可分别给：'0:2,1:3,both:2,all:1'。"
                             "顺序由 --route 定，不由层级定")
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
    print(f"调度（四个入口并列，顺序由这里定）：{' → '.join(route)}")
    if keep:
        print(f"保留：{keep}")
    print(f"反漂亮约束：开")
    print(f"self-check：{'开' if cfg['output']['self_check'] else '关'}")
    print(f"螺旋上限（每层圈数）：{args.rounds}")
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
