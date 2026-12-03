# -*- coding: utf-8 -*-
"""DSH permission-presets 的 SA 适配。

DSH 一个预设同时绑定 sandbox 模式与 approval 策略：
  read-only          -> sandbox=read-only          approval=ask
  workspace-write    -> sandbox=workspace-write    approval=ask
  danger-full-access -> sandbox=danger-full-access approval=never

SA 已有的 permission 字符串与其 sandbox 对齐；本模块负责预设校验、
permission ↔ preset 双向归一，以及把 DSH 的 approval 语义作为展示/审计信息，
不在无人值守任务里偷偷改变写权限。
"""
from __future__ import annotations

PRESETS = {
    "read-only": {
        "name": "read-only",
        "label": "只读",
        "sandbox": "read-only",
        "approval": "ask",
        "sa_permission": "read-only",
        "allow_write": False,
        "description": "只读沙箱；不能写文件或执行改工作区的命令。",
    },
    "workspace-write": {
        "name": "workspace-write",
        "label": "工作区读写",
        "sandbox": "workspace-write",
        "approval": "ask",
        "sa_permission": "workspace-write",
        "allow_write": True,
        "description": "工作区内可写；DSH 语义为写操作需审批，SA 无人值守任务需显式 allow_write。",
    },
    "danger-full-access": {
        "name": "danger-full-access",
        "label": "完全访问",
        "sandbox": "danger-full-access",
        "approval": "never",
        "sa_permission": "danger-full-access",
        "allow_write": True,
        "description": "无沙箱限制；审批 never，仅用于明确授权的场景。",
    },
}

_LEGACY_PERMISSION = "approval"


def normalize(name) -> str:
    n = str(name or "").strip().lower()
    if n in PRESETS:
        return n
    if n == "approval":
        return "workspace-write"
    return "workspace-write"


def get(name) -> dict:
    p = dict(PRESETS[normalize(name)])
    return p


def all_presets() -> list:
    return [get(k) for k in ("read-only", "workspace-write", "danger-full-access")]


def preset_for_permission(permission) -> str:
    p = str(permission or "").strip()
    if p in ("read-only", "workspace-write", "danger-full-access"):
        return p
    if p == _LEGACY_PERMISSION:
        return "workspace-write"
    return "workspace-write"


def sa_permission(name) -> str:
    return str(get(name).get("sa_permission") or "workspace-write")


def requires_allow_write(name) -> bool:
    return bool(get(name).get("allow_write"))


def from_dsh() -> list:
    """与 DSH 实时策略对照；读取不到时回退静态定义。"""
    try:
        from dgtf_super_agent.src.dsh_reuse import inventory
        rows = (inventory().get("runtime_policies") or {}).get("permission_presets") or []
        out = []
        for r in rows:
            n = str(r.get("name") or "")
            if n in PRESETS:
                x = get(n)
                x["dsh_sandbox"] = str(r.get("sandbox") or "")
                x["dsh_approval"] = str(r.get("approval") or "")
                out.append(x)
        return out or all_presets()
    except Exception:
        return all_presets()
