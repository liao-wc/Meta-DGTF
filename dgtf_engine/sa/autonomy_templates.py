"""动作模板库：把常用动作序列存成模板，预览后再执行。

存储：`dgtf_memory/autonomy/templates.json`（自定义）；内置模板写死在代码里，文件可覆盖。
占位符：`{{now}}`（YYYY-MM-DD HH:MM:SS）、`{{date}}`（YYYY-MM-DD）、`{{mission_id}}`、`{{goal}}`。
模板只描述**动作**，不描述目标；展开后仍是普通 actions，走同一套校验与预览。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

BUILTIN = {
    "tmp_probe": {
        "title": "写探针文件（验证写路径）",
        "desc": "在 tmp/ 下写一个探针文件；零成本、可预览。",
        "permission": "workspace-write",
        "allow_write": True,
        "actions": [
            {"op": "mkdir", "path": "tmp"},
            {"op": "write_file", "path": "tmp/sim_write_probe.txt",
             "content": "SIM_WRITE_OK {{now}}\n"},
        ],
    },
    "note_append": {
        "title": "追加一条带时间戳的备忘",
        "desc": "往 dgtf_memory/notes/autonomy.md 追加一行时间戳记录。",
        "permission": "workspace-write",
        "allow_write": True,
        "actions": [
            {"op": "mkdir", "path": "dgtf_memory/notes"},
            {"op": "append_file", "path": "dgtf_memory/notes/autonomy.md",
             "content": "- [{{now}}] {{goal}}\n"},
        ],
    },
    "git_check": {
        "title": "查工作区状态（只读）",
        "desc": "跑 git status --short；零成本、只读、不碰模型。",
        "permission": "read-only",
        "allow_write": False,
        "actions": [
            {"op": "run_cmd", "cmd": "git status --short"},
        ],
    },
    "tmp_list": {
        "title": "列 tmp 目录（只读）",
        "desc": "列出 tmp/ 下的文件/目录名；只读、不碰模型。",
        "permission": "read-only",
        "allow_write": False,
        "actions": [{"op": "list_dir", "path": "tmp"}],
    },
    "doc_read": {
        "title": "读验收文档（只读）",
        "desc": "读取 App 链路验收文档；只读、限文档目录。",
        "permission": "read-only",
        "allow_write": False,
        "actions": [{"op": "read_file",
                     "path": "docs/reports/SA_APP_CHAIN_ACCEPTANCE_20261130.md"}],
    },
    "py_compile": {
        "title": "语法编译检查（只读校验）",
        "desc": "对 dgtf_app/server.py 做一次 py_compile；只写 __pycache__。",
        "permission": "read-only",
        "allow_write": False,
        "actions": [
            {"op": "run_cmd", "cmd": "python -m py_compile dgtf_app/server.py"},
        ],
    },
    "tmp_cleanup": {
        "title": "清掉 tmp/ 下的探针",
        "desc": "把探针文件软删到 trash（可追溯，不是硬删）。",
        "permission": "workspace-write",
        "allow_write": True,
        "actions": [
            {"op": "delete_file", "path": "tmp/sim_write_probe.txt"},
        ],
    },
}

SAFE_KEYS = ("title", "desc", "permission", "allow_write", "actions")


def _store_path(root) -> Path:
    return Path(root).resolve() / "dgtf_memory" / "autonomy" / "templates.json"


def _load_custom(root) -> dict:
    p = _store_path(root)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_custom(root, data: dict):
    p = _store_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def list_all(root) -> list:
    """列出全部模板（自定义覆盖同名内置）。"""
    custom = _load_custom(root)
    names = list(BUILTIN.keys()) + [n for n in custom if n not in BUILTIN]
    out = []
    for n in names:
        row = dict(custom.get(n) or BUILTIN.get(n) or {})
        row["name"] = n
        row["builtin"] = n in BUILTIN
        out.append(row)
    return out


def get(root, name: str) -> dict:
    name = str(name or "").strip()
    custom = _load_custom(root)
    row = custom.get(name) or BUILTIN.get(name)
    if not row:
        return {}
    out = dict(row)
    out["name"] = name
    return out


def save(root, name: str, payload: dict) -> dict:
    name = str(name or "").strip()
    if not name or len(name) > 40:
        return {"ok": False, "error": "模板名需要 1-40 字符"}
    row = {k: payload.get(k) for k in SAFE_KEYS if k in (payload or {})}
    if not isinstance(row.get("actions"), list) or not row["actions"]:
        return {"ok": False, "error": "actions 必须是非空数组"}
    data = _load_custom(root)
    data[name] = row
    _save_custom(root, data)
    return {"ok": True, "name": name, "templates": list_all(root)}


def delete(root, name: str) -> dict:
    name = str(name or "").strip()
    data = _load_custom(root)
    if name in data:
        data.pop(name)
        _save_custom(root, data)
        return {"ok": True, "deleted": name, "templates": list_all(root)}
    if name in BUILTIN:
        return {"ok": False, "error": "内置模板不能删，可覆盖或另存"}
    return {"ok": False, "error": "模板不存在"}


def expand(actions, ctx: dict = None) -> list:
    """展开占位符。只替换字符串里的四个占位，不 eval。"""
    c = dict(ctx or {})
    now = time.localtime()
    vals = {
        "{{now}}": time.strftime("%Y-%m-%d %H:%M:%S", now),
        "{{date}}": time.strftime("%Y-%m-%d", now),
        "{{mission_id}}": str(c.get("mission_id") or ""),
        "{{goal}}": str(c.get("goal") or ""),
    }

    def _sub(v):
        if isinstance(v, str):
            for k, rep in vals.items():
                if k in v:
                    v = v.replace(k, rep)
            return v
        if isinstance(v, dict):
            return {k: _sub(x) for k, x in v.items()}
        if isinstance(v, list):
            return [_sub(x) for x in v]
        return v

    return [_sub(a) for a in (actions or [])]
