# -*- coding: utf-8 -*-
"""Model-assisted intent router.

Rules handle obvious chat/research/write tasks fast; only ambiguous tasks
pay one short LLM call to decide answer / tools / research.  This is how the
model can use its own judgement when keywords miss an action.
"""
from __future__ import annotations

import json
import time

_CACHE = {}
_CACHE_TTL = 600.0
_WRITE = ("修改", "改成", "改为", "替换", "调整", "创建", "删除", "运行",
          "执行", "测试", "写入", "更新", "统一", "对齐", "重构", "修复",
          "实现", "install", "write", "edit", "run", "fix", "update")
_READ = ("读取", "查看", "检查", "审查", "分析", "搜索", "列出", "项目里",
         "文件", "代码", "仓库", "read", "inspect", "search")
_DEEP = ("研究", "调研", "论证", "比较", "全面", "深度", "证据", "为什么",
         "architecture", "research", "analyze")
_GREET = ("你好", "您好", "hi", "hello", "嗨", "在吗", "谢谢", "再见")


def _llm(ctx):
    try:
        from dgtf_super_agent.src.dgtf_native.executor import _llm_from_ctx
        return _llm_from_ctx(ctx)
    except Exception:
        return None


def _parse(text: str) -> str:
    raw = str(text or "").strip()
    i, j = raw.find("{"), raw.rfind("}")
    if i >= 0 and j > i:
        raw = raw[i:j + 1]
    try:
        obj = json.loads(raw)
    except Exception:
        return ""
    c = str(obj.get("capability_class") or obj.get("intent") or "").lower()
    if c in ("tools", "tool", "write", "action", "execute"):
        return "tools"
    if c in ("research", "deep", "deep_research"):
        return "research"
    if c in ("answer", "chat", "qa", "question"):
        return "answer"
    return ""


def classify(task: str, ctx: dict = None) -> dict:
    c = dict(ctx or {})
    low = str(task or "").lower()
    if c.get("intent_router") in ("off", "0", "false"):
        return {"capability_class": "", "source": "disabled"}
    if any(w in low for w in _GREET) and len(low) <= 16:
        return {"capability_class": "answer", "source": "rule_greeting"}
    if any(w in low for w in _WRITE):
        return {"capability_class": "tools", "source": "rule_write"}
    if any(w in low for w in _DEEP):
        return {"capability_class": "research", "source": "rule_deep"}
    if any(w in low for w in _READ):
        return {"capability_class": "tools", "source": "rule_read"}
    if (any(w in low for w in ("日期", "时间", "几点", "今天", "现在",
                               "多少号", "星期", "date", "time"))
            and len(low) <= 40):
        return {"capability_class": "answer", "source": "rule_time"}
    key = low[:200]
    now = time.time()
    hit = _CACHE.get(key)
    if hit and now - hit[0] < _CACHE_TTL:
        return dict(hit[1], cached=True)
    llm = _llm(c)
    if llm is None:
        try:
            from dgtf_engine.sa.external_api import chat as _ext_chat
            _er = _ext_chat(
                "判断以下任务需要 answer/tools/research 哪类执行，只输出 JSON："
                + (chr(10) * 2) + str(task or "")[:2000],
                max_tokens=160)
            _ec = _parse(_er.get("content") or "")
            if _ec:
                return {"capability_class": _ec, "source": "external_model"}
        except Exception:
            pass
        return {"capability_class": "answer", "source": "no_llm"}
    prompt = (chr(10) * 2).join([
        "你是 Super Agent 的意图路由器。判断用户任务需要哪类执行：",
        "- answer：纯知识/对话/解释，不需要访问工作区或执行副作用",
        "- tools：需要读取/修改文件、运行命令、操作项目、改代码/UI/配置",
        "- research：需要深度研究、检索、多源证据、比较论证",
        '只输出 JSON：{"capability_class":"answer|tools|research",'
        '"need_tools":true|false,"reason":"简短"}',
        "任务：" + str(task or "")[:2000],
    ])
    try:
        msg = llm.chat([{"role": "user", "content": prompt}],
                       temperature=0.0, max_tokens=160)
        content = (msg.get("content") if isinstance(msg, dict)
                   else getattr(msg, "content", ""))
        cls = _parse(content)
    except Exception:
        cls = ""
    out = {"capability_class": cls or "answer",
           "source": "model" if cls else "model_fallback"}
    _CACHE[key] = (now, dict(out))
    return out
