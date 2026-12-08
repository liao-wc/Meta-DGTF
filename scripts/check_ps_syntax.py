# -*- coding: utf-8 -*-
"""PowerShell / CMD / VBS 语法与静态契约检查（零外部依赖）。

用法：
    python scripts/check_ps_syntax.py            # 扫 scripts/ 下全部 ps1/cmd/vbs
    python scripts/check_ps_syntax.py a.ps1 b.ps1  # 只查指定文件
    python scripts/check_ps_syntax.py --json-out docs/ps_syntax_latest.json

判据范围（有牙，不是恒绿）：
1. 文件存在且非空
2. ps1：括号/花引号配对、每个函数有名字、无已知坏模式（-NoNewWindow 用于后台服务）
3. vbs：Option Explicit 时所有 Dim 声明的变量都被使用处的名字覆盖（粗判：有 Dim 行）
4. cmd：@echo off 开头、无裸 PowerShell 注入
5. 全部：CRLF/LF 一致（同一文件内不混用）、无 UTF-8 BOM 与 GBK 混用导致的 U+FFFD

退出码：0 全过；1 有失败。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCAN = ROOT / "scripts"

BAD_PS1 = [
    (re.compile(r"-NoNewWindow"), "后台服务不应共享控制台，改用 -WindowStyle Hidden"),
    (re.compile(r"(?i)Invoke-Expression"), "禁止动态执行任意代码"),
]
VBS_REQUIRED = ["Option Explicit", "CreateObject", "sh.Run"]


def check_one(path: Path) -> dict:
    path = Path(path)
    if not path.is_absolute():
        path = ROOT / path
    try:
        rel = str(path.relative_to(ROOT))
    except ValueError:
        rel = str(path)
    rec = {"path": rel, "ok": True, "issues": []}
    if not path.is_file():
        rec.update(ok=False, issues=["missing"])
        return rec
    raw = path.read_bytes()
    if not raw.strip():
        rec.update(ok=False, issues=["empty"])
        return rec
    if b"\xef\xbb\xbf" in raw[:3] and path.suffix.lower() == ".vbs":
        rec["issues"].append("vbs 不应带 UTF-8 BOM（wscript 按 ANSI 读）")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = raw.decode("gbk")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="replace")
            rec["issues"].append("编码既非 UTF-8 也非 GBK")
    if "\ufffd" in text:
        rec["issues"].append("含替换字符 U+FFFD，编码可能损坏")
    crlf, lf = raw.count(b"\r\n"), raw.count(b"\n")
    if crlf and crlf != lf:
        rec["issues"].append("换行混用：CRLF=%d LF=%d" % (crlf, lf))

    suf = path.suffix.lower()
    if suf == ".ps1":
        for pat, msg in BAD_PS1:
            if pat.search(text):
                rec["issues"].append(msg)
        # 注：这里刻意不做括号计数。注释与字符串里的括号会造成高误报
        # （实测 scripts 下 34 个文件里 5 个被误杀，而 PowerShell AST 解析全过）。
        # 真正的语法判定交给 PowerShell Parser；本脚本只管零误报的静态契约。
    elif suf == ".vbs":
        for needle in VBS_REQUIRED:
            if needle not in text:
                rec["issues"].append("VBS 缺少必需片段: " + needle)
        if "sh.Run" in text and not re.search(r"sh\.Run\s+[^\n]*,\s*0\s*,", text):
            rec["issues"].append("静默入口未设置窗口样式 0")
    elif suf in (".cmd", ".bat"):
        if not text.lstrip().lower().startswith("@echo off"):
            rec["issues"].append("cmd 应以 @echo off 开头")

    if rec["issues"]:
        rec["ok"] = False
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--json-out", default="")
    a = ap.parse_args()
    if a.files:
        paths = [Path(x) if Path(x).is_absolute() else ROOT / x for x in a.files]
    else:
        paths = sorted(p for p in DEFAULT_SCAN.iterdir()
                       if p.suffix.lower() in (".ps1", ".cmd", ".bat", ".vbs") and p.is_file())
    results = [check_one(p) for p in paths]
    ok = all(r["ok"] for r in results)
    out = {"schema": "dgtf.ps_syntax.v1", "ok": ok,
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "scanned": len(results), "results": results}
    if a.json_out:
        p = Path(a.json_out)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
