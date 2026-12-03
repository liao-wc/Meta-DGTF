# -*- coding: utf-8 -*-
"""Read-only workspace tool broker for dgtf_native (no shell, no writes)."""
from __future__ import annotations

import re
from pathlib import Path

_TOK = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{2,}|[\u4e00-\u9fff]{2,8}")
_STOP = {"the", "and", "for", "with", "this", "that", "任务", "分析", "研究",
         "请做", "一个", "我们", "什么", "怎么", "如何"}
_BAD_PARTS = {".git", ".env", ".ssh", "node_modules", "__pycache__",
              "secrets", "id_rsa", "id_ed25519", "credentials"}
_EXTS = {".md", ".py", ".json", ".txt", ".yaml", ".yml", ".js",
         ".html", ".css", ".toml", ".ini"}


def _safe(root: Path, rel: str) -> Path | None:
    p = (root / str(rel)).resolve()
    try:
        p.relative_to(root.resolve())
    except Exception:
        return None
    if any(part in _BAD_PARTS for part in p.parts):
        return None
    return p


def tokens(task: str) -> list:
    out = []
    for m in _TOK.findall(str(task or "")):
        x = m.lower()
        if x in _STOP or len(x) < 2:
            continue
        if x not in out:
            out.append(x)
        # 中文长词再拆 bigram，避免「中的编排说明」这类整段词匹配不到。
        if len(m) >= 4 and "\u4e00" <= m[0] <= "\u9fff":
            for i in range(len(m) - 1):
                bg = m[i:i + 2]
                if bg not in _STOP and bg not in out:
                    out.append(bg)
    return out[:24]


def read_file(root, rel: str, max_chars: int = 2000) -> dict:
    root_p = Path(root).resolve()
    p = _safe(root_p, rel)
    if p is None or not p.is_file() or p.suffix.lower() not in _EXTS:
        return {"ok": False, "error": "path_not_allowed"}
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:120])}
    return {"ok": True, "path": str(p.relative_to(root_p)),
            "text": text[:max_chars], "truncated": len(text) > max_chars}


def collect(task: str, root, max_items: int = 3,
            max_chars: int = 1200) -> list:
    root_p = Path(root).resolve()
    qs = tokens(task)
    if not qs:
        qs = ["readme"]
    candidates = []
    for rel in ("README.md", "docs/super_agent_architecture.md"):
        p = root_p / rel
        if p.is_file():
            candidates.append(p)
    for base in (root_p / "docs", root_p / "dgtf_super_agent" / "src"):
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if len(candidates) >= 80:
                break
            if p.is_file() and p.suffix.lower() in _EXTS:
                if not any(part in _BAD_PARTS for part in p.parts):
                    candidates.append(p)
    scored = []
    for p in candidates:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        low = text.lower()
        score = sum(low.count(q) for q in qs)
        if score <= 0:
            continue
        lines = []
        for line in text.splitlines():
            if any(q in line.lower() for q in qs):
                line = line.strip()
                if line and line not in lines:
                    lines.append(line[:300])
            if len(lines) >= 2:
                break
        if lines:
            scored.append((score, p, lines))
    scored.sort(key=lambda x: (-x[0], str(x[1])))
    rows = []
    for score, p, lines in scored[:max_items]:
        rel = str(p.relative_to(root_p))
        rows.append({"title": "workspace:" + rel,
                     "url": "workspace://" + rel.replace("\\", "/"),
                     "claim": " | ".join(lines)[:max_chars],
                     "date": "", "score": score})
    return rows
