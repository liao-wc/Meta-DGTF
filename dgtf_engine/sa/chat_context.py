# -*- coding: utf-8 -*-
"""SA 对话上下文：跨会话用户档案、真实能力清单、任务产出回执。

目标：把“聊天、记忆、能力、产出”连成一条链，且不吹牛——
能力清单来自真实 TOOLS 注册表，产出回执照抄工具结果。
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE = Path(os.environ.get('SA_CHAT_PROFILE', '')) if os.environ.get('SA_CHAT_PROFILE') else (ROOT / 'dgtf_memory' / 'sa_chat_profile.json')

_NAME_RE = (
    re.compile(r'我叫([\u4e00-\u9fa5A-Za-z0-9_]{1,12})'),
    re.compile(r'叫我([\u4e00-\u9fa5A-Za-z0-9_]{1,12})'),
    re.compile(r'我的名字是([\u4e00-\u9fa5A-Za-z0-9_]{1,12})'),
    re.compile(r'你可以叫我([\u4e00-\u9fa5A-Za-z0-9_]{1,12})'),
)
_BAD_NAMES = {'什么', '啥', '什么名字', '谁', '名字', '一下', '小周吗'}
CAP_WORDS = ('你能做什么', '你会什么', '你有什么能力', '能帮我做什么',
             '会哪些', '有什么本事', '你能干啥', '你的能力')


def load_profile() -> dict:
    try:
        d = json.loads(PROFILE.read_text(encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_profile(d: dict) -> None:
    try:
        PROFILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = PROFILE.with_suffix('.tmp')
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                       encoding='utf-8')
        tmp.replace(PROFILE)
    except Exception:
        pass


def observe(task: str, answer: str = '') -> dict:
    '从用户原话里确定性抽取称呼；只认陈述句，避免把问句当名字。'
    t = str(task or '').strip()
    if not t or len(t) > 60 or ('?' in t or '？' in t):
        return {}
    name = ''
    for rx in _NAME_RE:
        m = rx.search(t)
        if m:
            name = m.group(1).strip()
            break
    if not name or name in _BAD_NAMES:
        return {}
    d = load_profile()
    d['name'] = name
    d['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    save_profile(d)
    return {'name': name}


def profile_block() -> str:
    d = load_profile()
    name = str(d.get('name') or '').strip()
    if not name:
        return ''
    return ('用户档案（跨会话，优先遵守）：用户希望被称呼为「%s」。'
            '如果对话里没有新信息，不要反复确认这个名字。' % name)


def is_capability_query(task: str) -> bool:
    q = str(task or '').strip()
    return any(w in q for w in CAP_WORDS)


_CATS = (
    ('文件与代码', ('read_file', 'write_file', 'append_file',
                   'replace_in_file', 'replace_in_files', 'move_function',
                   'read_function', 'run_tests', 'list_files',
                   'search_code', 'repo_status')),
    ('网页与浏览器', ('browser_fetch', 'web_search', 'browser_sequence',
                     'browser_probe', 'browser_visual_gate',
                     'browser_ocr_click', 'browser_deep_fetch')),
    ('视觉与桌面', ('desktop_ocr', 'vision_describe', 'vision_ground',
                   'vision_verify_bbox', 'desktop_uia_read',
                   'desktop_uia_click', 'desktop_uia_type',
                   'desktop_uia_open', 'desktop_uia_close')),
    ('目标与记忆', ('goal_create', 'goal_list', 'goal_update', 'goal_next',
                   'recall_episodes', 'agent_sessions', 'eval_status',
                   'system_status')),
    ('写锁与运维', ('lock_status', 'clean_lock')),
)


def capabilities_block() -> str:
    '从真实 TOOLS 生成能力摘要；工具缺失的类别不出现。'
    try:
        from dgtf_super_agent.src.agent_loop import TOOLS as _TOOLS
    except Exception:
        return ''
    names = set(_TOOLS or {})
    rows = []
    for label, keys in _CATS:
        hit = [k for k in keys if k in names]
        if hit:
            rows.append('- %s：%d 个可用工具（如 %s）'
                        % (label, len(hit), '、'.join(hit[:3])))
    if not rows:
        return ''
    return ('当前真实能力（来自工具注册表，不要编造未列出的能力）：\n'
            + '\n'.join(rows))


def capability_prompt(task: str) -> str:
    if not is_capability_query(task):
        return ''
    block = capabilities_block()
    if not block:
        return ''
    return (block + '\n\n用户问的是你的能力：用自然中文介绍 4-6 类，'
            '每类一句话，说明能帮用户做什么；不要报全部工具名，'
            '不要吹牛，最后可邀请用户给一个具体任务试一下。')


def augment_with_artifacts(answer: str, obs) -> str:
    '任务答复末尾补一条真实产出路径，让能力可见。'
    s = str(answer or '').rstrip()
    if not s:
        return s
    paths = []
    for o in (obs or []):
        if not isinstance(o, dict):
            continue
        tool = str(o.get('tool') or '')
        r = o.get('result') if isinstance(o.get('result'), dict) else {}
        if tool in ('write_file', 'append_file', 'replace_in_file',
                    'replace_in_files', 'move_function'):
            p = str(r.get('path') or '').strip()
            if p and p not in paths:
                paths.append(p)
    if not paths:
        return s
    paths = paths[:3]
    if any(p in s for p in paths):
        return s
    return s + '\n\n产出：' + '、'.join(paths)


__all__ = ["ROOT", "PROFILE", "load_profile", "save_profile",
           "observe", "profile_block",
           "is_capability_query", "capabilities_block",
           "capability_prompt", "capability_answer",
           "augment_with_artifacts", "unsafe_claim_guard",
           "finalize_answer"]

_EXAMPLES = {
    "文件与代码": "读写文件、精确替换、批量改、跑测试、搜代码、看仓库状态",
    "网页与浏览器": "抓网页、跑浏览器序列、多标签/iframe、视觉门控点击",
    "视觉与桌面": "截图 OCR、图像 grounding、bbox 校验、桌面控件读写点",
    "目标与记忆": "建/推进长期目标、召回过往轨迹、看 App 健康与评测",
    "写锁与运维": "查看/清理写锁，避免并发写冲突",
}


def capability_answer() -> str:
    """把真实工具集说成人话；不调 LLM，避免吹牛。"""
    try:
        from dgtf_super_agent.src.agent_loop import TOOLS as _TOOLS
    except Exception:
        _TOOLS = {}
    names = set(_TOOLS or {})
    total = len(names)
    rows = []
    for label, keys in _CATS:
        hit = [k for k in keys if k in names]
        if hit:
            rows.append("- %s：%s（%d 个工具）"
                        % (label, _EXAMPLES.get(label, "可用"), len(hit)))
    if not rows:
        return "我的工具注册表暂时没加载出来，稍后再问我一次。"
    lines = ["我现在有 %d 个真实工具可用，主要分这几块：" % total]
    lines += rows
    lines.append("")
    lines.append("你直接说“帮我看下项目状态 / 读一下 README / 写个 hello.txt / "
                 "搜今天 AI 新闻 / 打开网页点某个按钮”，我会真的调用工具，"
                 "并把产出路径或结果告诉你。")
    lines.append("还不会的：无监督推进复杂长期目标、直接改生产环境；"
                 "这类我会先说明边界再动手。")
    return "\n".join(lines)

_DELETE_CLAIMS = ('已删除', '删除了', '删除完成', '已移除', '已经删除')


def unsafe_claim_guard(task: str, answer: str) -> str:
    '没有删除工具时，禁止模型声称已经删除文件。'
    t = str(task or '')
    a = str(answer or '')
    if '删除' in t and any(k in a for k in _DELETE_CLAIMS):
        _m = re.search(r'删除\s*([^\s，,。]+\.[A-Za-z0-9]{1,6})', t)
        _n = _m.group(1) if _m else '这个文件'
        return ('要删 %s 吗？我会把它移到回收站，之后可以恢复。'
                '回复“确认删除 %s”。' % (_n, _n))
    return a


def finalize_answer(task: str, answer: str, obs=None, tone: str = None) -> str:
    """所有对话出口唯一的最终处理：人味化 → 诚实护栏 → 产物回执。"""
    a = str(answer or "")
    try:
        from .chat_style import humanize_task_answer, humanize
        if obs:
            a = humanize_task_answer(a)
        elif tone:
            a = humanize(a, tone)
        else:
            a = humanize(a)
    except Exception:
        pass
    a = unsafe_claim_guard(task, a)
    if obs:
        try:
            a = augment_with_artifacts(a, obs)
        except Exception:
            pass
    return a
