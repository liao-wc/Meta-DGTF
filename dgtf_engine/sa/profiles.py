# -*- coding: utf-8 -*-
"""从 DSH agent preset 能力差映射出的 SA 执行档位。

DSH Web 把会话能力拆成 standard/ptc/minimal 等 agent preset：
- minimal：只留最基础的工具面；
- standard：完整文件/命令/skill/goal/workflow/子 Agent；
- ptc：在 standard 上再加 PTC 工具执行世界。
SA 没有 Cordis 插件系统，因此把差异映射为可审计的配置档位，
不复制 DSH 代码，也不改变既有 backend 选择。
"""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_PROFILE = "standard"
CONFIG_REL = Path("dgtf_memory") / "agent_console" / "config.json"

# fast 档位只暴露只读/低风险工具；standard/deep 保持全部工具面。
FAST_TOOLS = {
    "list_files", "find_files", "read_file", "search_text",
    "read_csv", "read_json", "read_yaml", "read_pdf", "read_docx",
    "read_xlsx", "read_pptx", "read_image", "read_video", "read_audio",
    "ocr_image", "transcribe_audio", "list_archive", "sqlite_query",
    "process_list", "system_info", "clipboard_read",
    "list_skills", "read_skill",
    "recall", "search_memory", "read_memory",    "web_search", "web_fetch",
    "update_plan",
}

PROFILES = {
    "fast": {
        "id": "fast",
        "label": "快速",
        "source_preset": "minimal",
        "description": "低步数、只读、无子 Agent；适合简单问答/读文件。",
        "recommended": {
            "model": "deepseek-flash",
            "max_steps": 4,
            "max_tool_steps": 3,
            "permission": "read-only",
            "self_review": False,
            "rounds": 1,
            "outer_rounds": 0,
            "thinking": "off",
            "max_tokens": 20000,
            "max_wall_seconds": 120,
        },
        "tool_scope": ["fs", "shell", "memory"],
        "context_total_chars": 8000,
    },
    "standard": {
        "id": "standard",
        "label": "标准",
        "source_preset": "standard",
        "description": "完整文件/命令/技能/子 Agent/工作流；默认档位。",
        "recommended": {
            "model": "deepseek-flash",
            "max_steps": 8,
            "max_tool_steps": 6,
            "permission": "workspace-write",
            "self_review": True,
            "rounds": 1,
            "outer_rounds": 0,
            "thinking": "off",
            "max_tokens": 80000,
            "max_wall_seconds": 300,
        },
        "tool_scope": ["fs", "shell", "skill", "delegation", "workflow", "office"],
        "context_total_chars": 16000,
    },
    "deep": {
        "id": "deep",
        "label": "深度",
        "source_preset": "ptc",
        "description": "高步数、多轮、子 Agent/工作流全开；适合复杂改造与长任务。",
        "recommended": {
            "model": "deepseek-reasoner",
            "max_steps": 16,
            "max_tool_steps": 10,
            "permission": "workspace-write",
            "self_review": True,
            "rounds": 2,
            "outer_rounds": 1,
            "thinking": "on",
            "max_tokens": 160000,
            "max_wall_seconds": 600,
        },
        "tool_scope": ["fs", "shell", "skill", "delegation", "workflow", "office", "team"],
        "context_total_chars": 24000,
    },
}


def normalize(name) -> str:
    n = str(name or "").strip().lower()
    return n if n in PROFILES else DEFAULT_PROFILE


def get(name) -> dict:
    p = dict(PROFILES[normalize(name)])
    p["recommended"] = dict(p.get("recommended") or {})
    p["tool_scope"] = list(p.get("tool_scope") or [])
    return p


def all_profiles() -> list:
    return [get(k) for k in ("fast", "standard", "deep")]


def recommendations(name) -> dict:
    return dict(get(name).get("recommended") or {})


def active(root=None) -> str:
    """读取当前 SA 配置档位；读不到时回退 standard。"""
    try:
        p = Path(root or ".") / CONFIG_REL
        if not p.is_file():
            return DEFAULT_PROFILE
        data = json.loads(p.read_text(encoding="utf-8"))
        return normalize((data or {}).get("profile"))
    except Exception:
        return DEFAULT_PROFILE


def filter_tool_specs(specs, name):
    """按档位过滤模型可见 tool specs；standard/deep 不做限制。"""
    prof = normalize(name)
    rows = list(specs or [])
    if prof != "fast":
        return rows
    out = []
    for spec in rows:
        try:
            fn = (spec or {}).get("function") or {}
            tname = str(fn.get("name") or "")
        except Exception:
            tname = ""
        if tname in FAST_TOOLS:
            out.append(spec)
    return out
