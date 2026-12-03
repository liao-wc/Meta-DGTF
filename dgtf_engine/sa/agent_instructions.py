# -*- coding: utf-8 -*-
"""DSH agent-instructions 的 SA 适配：自动加载项目级 AGENTS.md。

只读取工作区内的固定候选文件，限制字节数，不读取 .env/密钥。
用户自定义 instructions 与项目指令合并，项目指令在后（更具体）。
"""
from __future__ import annotations

from pathlib import Path

DEFAULT_MAX_BYTES = 65536
CANDIDATES = (
    "AGENTS.md",
    ".agents/AGENTS.md",
    ".dsh/AGENTS.md",
    "CLAUDE.md",
)


def discover(root) -> list:
    base = Path(root or ".").resolve()
    out = []
    for rel in CANDIDATES:
        p = (base / rel).resolve()
        try:
            if not str(p).startswith(str(base)):
                continue
        except Exception:
            continue
        if p.is_file():
            out.append(str(p))
    return out


def load(root, max_bytes: int = DEFAULT_MAX_BYTES) -> dict:
    base = Path(root or ".").resolve()
    try:
        cap = max(256, int(max_bytes or DEFAULT_MAX_BYTES))
    except (TypeError, ValueError):
        cap = DEFAULT_MAX_BYTES
    parts = []
    files = []
    total = 0
    for path in discover(base):
        try:
            raw = Path(path).read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if not raw.strip():
            continue
        remain = max(0, cap - total)
        if remain <= 0:
            break
        text = raw[:remain]
        files.append({"path": path, "bytes": len(raw.encode("utf-8", "replace"))})
        parts.append("# 项目指令：%s\n%s" % (Path(path).name, text))
        total += len(text)
        if total >= cap:
            break
    return {"files": files, "text": "\n\n".join(parts), "truncated": total >= cap}


def merge(instructions, root, max_bytes: int = DEFAULT_MAX_BYTES) -> str:
    base = str(instructions or "").strip()
    inst = load(root, max_bytes=max_bytes)
    if not inst.get("text"):
        return base
    return (base + "\n\n[项目指令（自动加载）]\n" + inst["text"]).strip()


def summary(root, max_bytes: int = DEFAULT_MAX_BYTES) -> dict:
    inst = load(root, max_bytes=max_bytes)
    return {"ok": True, "files": inst.get("files") or [],
            "chars": len(inst.get("text") or ""),
            "truncated": bool(inst.get("truncated"))}
