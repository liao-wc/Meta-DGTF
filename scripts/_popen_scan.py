# -*- coding: utf-8 -*-
"""共享：扫描 subprocess.Popen 调用及其窗口抑制标志（tokenize 精确版）。

为什么单列一个模块：
  scripts/patch_popen_nowin.py（补丁）与 scripts/tests_no_console_window.py（判据）
  都要判断「这个 Popen 有没有 creationflags」。同一语义两处解析必然漂移，
  故收敛到这一份。

判定要点：
- 用 tokenize 而非正则：注释、字符串里的 "subprocess.Popen" 不算
  （初版按行正则把注释里的 "git status" 判成违规，就是这类假阳性）
- `**kwargs` / `**kw` 星号展开视为调用方控制，不算缺失
  （强行补会与调用方传入的 creationflags 重复 → TypeError）
"""
from __future__ import annotations

import io
import tokenize
from pathlib import Path

SKIP_NAMES = {
    # 交互式 shell / 热键：子进程本就是交互式，保持原样更安全
    "global_hotkey.py",
    "interactive_shell.py",
}


def find_popen_calls(path: Path):
    """返回 [dict(open_pos, close_pos, has_flag, has_star)]。

    open_pos / close_pos 是 (row, col) 元组（1-based 行，0-based 列），
    供补丁工具在右括号前插入参数；判据只看 has_flag/has_star。
    """
    try:
        raw = path.read_bytes()
        toks = list(tokenize.tokenize(io.BytesIO(raw).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError, OSError):
        return []
    out = []
    i = 0
    n = len(toks)
    while i < n - 3:
        t = toks[i]
        if (t.type == tokenize.NAME and t.string == "subprocess"
                and toks[i + 1].string == "."
                and toks[i + 2].type == tokenize.NAME
                and toks[i + 2].string == "Popen"
                and toks[i + 3].string == "("):
            open_tok = toks[i + 3]
            j = i + 3
            depth = 0
            has_flag = False
            has_star = False
            close_tok = None
            while j < n:
                tj = toks[j]
                if tj.type == tokenize.OP and tj.string in ("(", "[", "{"):
                    depth += 1
                elif tj.type == tokenize.OP and tj.string in (")", "]", "}"):
                    depth -= 1
                    if depth == 0:
                        close_tok = tj
                        break
                if tj.string in ("creationflags", "startupinfo"):
                    has_flag = True
                if tj.string == "**":
                    has_star = True
                j += 1
            if close_tok is not None:
                out.append({"open_pos": open_tok.start,
                            "close_pos": close_tok.start,
                            "has_flag": has_flag, "has_star": has_star})
                i = j
        i += 1
    return out


def scan_tree(root: Path, dirs=("dgtf_app", "dgtf_engine", "scripts"),
              skip_names=None):
    """扫描目录下 .py，返回 [{file,total,missing}]。"""
    skip = set(skip_names or SKIP_NAMES)
    rows = []
    for d in dirs:
        base = root / d
        if not base.is_dir():
            continue
        for p in base.rglob("*.py"):
            if "/envs/" in str(p).replace("\\", "/"):
                continue
            if p.name in skip:
                continue
            calls = find_popen_calls(p)
            if not calls:
                continue
            missing = sum(1 for c in calls if not c["has_flag"] and not c["has_star"])
            rows.append({"file": p, "total": len(calls), "missing": missing})
    return rows
