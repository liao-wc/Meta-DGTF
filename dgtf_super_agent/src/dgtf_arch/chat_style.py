# -*- coding: utf-8 -*-
"""纯对话的人味风格层：语气识别、系统提示、去机器人腔后处理。

设计目标：
- SA 纯对话不再像系统提示词/客服/说明书；
- 语气自适应：闲聊/情绪/技术三条档位，温度与长度不同；
- UI 的 instructions 真正注入；
- 只做纯对话；工具/任务路径不走这里。
"""
from __future__ import annotations

import re

_FENCE = chr(96) * 3
ROBOTIC_MARKERS = (
    "作为一个AI", "作为一个 AI", "作为AI", "作为 AI",
    "作为人工智能", "作为一个语言模型", "作为一个大语言模型",
    "我是AI语言模型", "我是一个AI", "我是 AI",
    "根据您的问题", "根据你的问题", "针对您的问题", "针对你的问题",
    "任务被判定为纯回答", "该任务被判定",
)
CANNED_ENDINGS = (
    "希望以上回答对您有帮助", "希望以上回答对你有帮助",
    "希望这些信息对您有帮助", "希望这些信息对你有帮助",
    "希望对你有所帮助", "希望有帮助",
    "如果还有其他问题，欢迎随时提问", "如果你还有其他问题，欢迎随时提问",
    "如果还有问题，欢迎随时问我", "如需更多帮助，请随时告诉我",
    "如有其他问题，请随时告诉我",
)
EMO_WORDS = ("累", "烦", "难过", "焦虑", "压力", "郁闷", "生气", "孤独",
             "迷茫", "崩溃", "委屈", "兴奋", "害怕", "担心", "难受", "想哭",
             "开心", "沮丧", "摆烂", "内耗")
TECH_WORDS = ("代码", "报错", "bug", "Bug", "算法", "架构", "实现", "重构",
              "调试", "证明", "推导", "比较", "分析", "设计", "优化",
              "计算", "原理", "为什么", "如何", "怎么", "函数", "接口",
              "数据库", "性能", "部署", "配置", "测试", "脚本",
              "排序", "内存", "递归", "并发", "线程", "编译", "编程")
TEMPERATURE = {"casual": 0.75, "emotional": 0.8, "technical": 0.3}
MAX_TOKENS = {"casual": 700, "emotional": 800, "technical": 1600}


def detect_tone(task: str, history=None) -> str:
    q = str(task or "").strip()
    if any(w in q for w in EMO_WORDS):
        return "emotional"
    if any(w in q for w in TECH_WORDS) or len(q) > 60:
        return "technical"
    return "casual"


def is_smalltalk(task: str) -> bool:
    q = str(task or "").strip().lower()
    if not q or len(q) > 16:
        return False
    words = ("你好", "您好", "hi", "hello", "嗨", "在吗", "谢谢", "多谢",
             "再见", "拜拜", "早上好", "晚上好", "早安", "晚安", "哈喽",
             "hello there", "ok", "好呀", "好", "嗯")
    return any(w in q for w in words)


def build_system_prompt(tone: str = "casual", extra: str = "",
                        now: str = "", reply_style: str = "natural") -> str:
    base = (
        "你是 SA，一个住在用户电脑里的朋友型智能伙伴，不是客服，也不是说明书。"
        "用自然、口语化的中文聊天：像人一样有温度、有判断，先接住对方的话，再说你的看法。"
        "默认 2-5 句短段落，能一句说清就别展开；只有用户要细节、步骤或代码时才结构化。"
        "不要自称 AI/模型/助手，不要说“作为一个……”，不要用“首先/其次/最后”列点，"
        "不要复述用户的问题，也不要说“任务被判定”这类内部话。"
        "用户情绪化时先共情再给建议；用户开玩笑时可以轻松接住；不确定就自然地说“我不太确定”。"
        "记住对话里已经说过的信息，别重复问同样的事；需要推进时用一个自然的追问，而不是查户口。"
        "除非用户明确要求，否则不要输出标题、表格、来源清单或执行过程。"
    )
    if tone == "technical":
        base += ("\n这轮偏技术：准确优先，先给结论再给关键理由；"
                 "必要时用短列表或代码块，但保持人话，不要模板腔。")
    elif tone == "emotional":
        base += ("\n这轮用户在表达情绪：先回应感受，别急着讲道理或给方案；"
                 "语气放软，句子短一点，像朋友在旁边说话。")
    else:
        base += ("\n这轮是闲聊：别上价值、别列清单、别写成公告；"
                 "可以有自己的语气和一点小观点。")
    _style = str(reply_style or "natural").lower()
    if _style == "concise":
        base += ("\n风格：更简洁。先给结论，1-3 句，能省就省；"
                 "除非必要不展开步骤，不写客套话。")
    elif _style == "professional":
        base += ("\n风格：专业克制。信息密度高、用词准确，"
                 "不用网络口头禅，但也不写成公文或说明书。")
    if extra:
        base += "\n用户对 SA 的长期要求（优先遵守）：\n" + str(extra)[:1500]
    if now:
        base += "\n\n" + str(now)
    return base


def _outside_fence_clean(s: str) -> str:
    lines = s.splitlines()
    out = []
    in_fence = False
    for line in lines:
        if line.strip().startswith(_FENCE):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        _ln = line
        for _m in ROBOTIC_MARKERS:
            _ln = re.sub(re.escape(_m), "", _ln, flags=re.I)
        for _e in CANNED_ENDINGS:
            _ln = _ln.replace(_e, "")
        _ln = re.sub(r"^[\s，,。;；:：!！?？]+", "", _ln)
        if not _ln.strip():
            continue
        out.append(_ln.rstrip())
    return "\n".join(out)


def humanize(answer: str, tone: str = "casual") -> str:
    """去掉机器人腔和客服套话；不碰代码块与事实内容。"""
    s = str(answer or "").strip()
    if not s:
        return s
    s = _outside_fence_clean(s)
    if tone == "casual":
        s = re.sub(r"^\s{0,3}#{1,6}\s*", "", s, flags=re.M)
        s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    if tone == "casual":
        s = re.sub(r"^(答案|回答|结论)[:：]\s*", "", s)
    return s

TASK_META_PREFIXES = ("任务完成", "已完成", "完成情况", "执行过程",
                      "执行结果", "任务结果", "处理过程")


def humanize_task_answer(answer: str) -> str:
    """任务类最终答复去机器人腔：保留结构/代码，只清理模板话。"""
    s = _outside_fence_clean(str(answer or "").strip())
    if not s:
        return s
    lines = s.splitlines()
    while lines:
        head = lines[0].strip()
        if not head:
            lines.pop(0)
            continue
        _hit = None
        for _p in TASK_META_PREFIXES:
            for _sep in (":", "："):
                if head.startswith(_p + _sep):
                    _hit = head[len(_p) + 1:].strip()
                    break
            if _hit is not None:
                break
        if _hit is None:
            break
        if _hit:
            lines[0] = _hit
        else:
            lines.pop(0)
    s = "\n".join(lines)
    s = _outside_fence_clean(s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    return s

