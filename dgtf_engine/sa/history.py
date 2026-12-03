# -*- coding: utf-8 -*-
"""Super Agent 会话历史：多轮上下文的最小实现。

设计约束（对齐项目红线）：
- **只读附加**：历史只喂给后端当上下文，不改调度决策、不改答案判定。
- **可丢可裁**：文件损坏/超限一律降级为"无历史"，绝不阻断对话。
- **按会话隔离**：session_id 缺省 "main"，互不污染。
- **有界**：只留最近 N 轮 + 单条长度上限，防上下文爆炸烧 token。

存储：dgtf_memory/sa_dispatch_history.json
    {"version":1, "sessions": {"main": [{"u":"用户原话","a":"助手回复","ts":123}, ...]}}
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
STORE = ROOT / "dgtf_memory" / "sa_dispatch_history.json"
MAX_TURNS = 12          # 每会话保留最大轮数
MAX_CHARS_PER_MSG = 4000  # 单条消息截断，防长回答撑爆上下文
VERSION = 1


def _load_all() -> dict:
    try:
        d = json.loads(STORE.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("sessions"), dict):
            return d
    except Exception:
        pass
    return {"version": VERSION, "sessions": {}}


def _save_all(d: dict) -> bool:
    try:
        STORE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STORE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(STORE)
        return True
    except Exception:
        return False


def history(root=None, session_id: str = "main", limit: int = MAX_TURNS) -> list:
    """取最近 limit 轮，返回 OpenAI 风格 [{role,content}, ...]（旧→新）。

    任何异常返回 []，调用方无需 try。
    """
    try:
        sess = _load_all()["sessions"].get(str(session_id or "main")) or []
        out = []
        for row in sess[-int(limit or MAX_TURNS):]:
            u = str((row or {}).get("u") or "").strip()
            a = str((row or {}).get("a") or "").strip()
            if u:
                out.append({"role": "user", "content": u[:MAX_CHARS_PER_MSG]})
            if a:
                out.append({"role": "assistant", "content": a[:MAX_CHARS_PER_MSG]})
        return out
    except Exception:
        return []


def append(task: str, answer: str, root=None, session_id: str = "main") -> bool:
    """追加一轮。空任务或空答案跳过（不污染历史）。"""
    t = str(task or "").strip()
    a = str(answer or "").strip()
    if not t or not a:
        return False
    try:
        d = _load_all()
        sid = str(session_id or "main")
        sess = d["sessions"].get(sid)
        if not isinstance(sess, list):
            sess = []
        sess.append({"u": t[:MAX_CHARS_PER_MSG], "a": a[:MAX_CHARS_PER_MSG],
                     "ts": round(time.time(), 1)})
        d["sessions"][sid] = sess[-MAX_TURNS:]
        d["version"] = VERSION
        return _save_all(d)
    except Exception:
        return False


def clear(session_id: str = "main") -> bool:
    try:
        d = _load_all()
        d["sessions"].pop(str(session_id or "main"), None)
        return _save_all(d)
    except Exception:
        return False


def turn_count(session_id: str = "main") -> int:
    try:
        return len(_load_all()["sessions"].get(str(session_id or "main")) or [])
    except Exception:
        return 0
