# -*- coding: utf-8 -*-
"""Human-like, first-person learning messages for the SA chat inbox.

The messages are functional self-report, not claims of subjective experience.
They vary phrasing, mention what was learned, and occasionally invite direction.
"""
from __future__ import annotations

import random
import time


def _time_phrase() -> str:
    h = time.localtime().tm_hour
    if h < 6:
        return "这会儿"
    if h < 12:
        return "今天上午"
    if h < 18:
        return "今天下午"
    return "今晚"


def learning_message(topic: str = "", summary: str = "", facts=None,
                     next_title: str = "", run: int = 0,
                     advanced: str = "", scope_label: str = "") -> str:
    facts = [str(x) for x in (facts or []) if x]
    fact_txt = "、".join(facts[:6]) if facts else ""
    next_bit = ("接下来我想去" + str(next_title) + "。") if next_title else "我会继续找下一个缺口。"
    advance_bit = ("这一步也让我从「" + advanced.replace(" → ", "」推进到了「") + "」。"
                   if advanced else "")
    summary = str(summary or "").strip()
    short = summary[:500]
    openers = [
        _time_phrase() + "我把" + (topic or "这块内容") + "认真看了一遍。",
        "我刚刚把" + (topic or "这个主题") + "重新梳理了一下。",
        "我又往" + (topic or "这个方向") + "里走了一步。",
        "这次我重点补的是" + (topic or "一个知识缺口") + "。",
    ]
    tails = [
        "如果你更想让我先钻某一块，直接回我一句就行。",
        "我先按这个节奏往下走，有需要你随时打断我。",
        "我觉得下一步的方向已经比较清楚了。",
        "你要是看到我走偏了，提醒我一下。",
    ]
    rnd = random.Random(str(run) + topic)
    parts = [rnd.choice(openers)]
    if fact_txt:
        fact_phrase = rnd.choice([
            "之前缺的几项我补上了，比如" + fact_txt + "。",
            "之前空着的地方也补上了：" + fact_txt + "。",
            "我把几个关键点核对了：" + fact_txt + "。",
            "这一块我多确认了几项：" + fact_txt + "。",
        ])
        parts.append(fact_phrase)
    if short:
        # avoid dumping a whole report, keep it conversational
        intro = rnd.choice(["我看到的情况是：", "比较关键的是：",
                            "我现在比较确定的是：", "一个具体的发现是："])
        parts.append(intro + short[:350])
    if advance_bit:
        parts.append(advance_bit)
    parts.append(rnd.choice([next_bit,
                             "接下来我想去" + (next_title or "找下一个缺口") + "看看。",
                             "下一步我打算去" + (next_title or "继续补空白") + "。"]))
    if run and run % 3 == 0:
        parts.append(rnd.choice(tails))
    return chr(10).join(parts)


def guard_message(summary: str, kind: str = "巡检") -> str:
    s = str(summary or "").strip()
    return ("我刚做完一轮" + str(kind) + "。" + s
            + "\n如果发现需要你决定的事，我会单独再说明。")


def ask_message(question: str, context: str = "") -> str:
    q = str(question or "").strip()
    ctx = ("我最近在学" + str(context) + "。") if context else ""
    return ctx + "我想问你一下：" + q


__all__ = ["learning_message", "guard_message", "ask_message"]
