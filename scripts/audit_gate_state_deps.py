# -*- coding: utf-8 -*-
"""审计：门禁判据是否锚在会变的外部状态上（跳过注释与字符串）。

背景（本项目已三次踩坑）：
- tests_stale_gate 读真实 git 脏文件数 → commit 被 hook 拦下时判据假红
- tests_stale_chain 同样
- route_stats 类判据读真实 dgtf_memory

判据应当锚定**判据自身构造的状态**（临时目录、注入值），而不是
运行环境里会变的东西（worktree 脏文件数、端口占用、真实数据文件内容）。

★ 用 tokenize 只扫真实代码 token，跳过注释/字符串——上一版按行正则
  把解释「不要读 git status」的注释当成了违规，制造假阳性。

只读，不改任何文件。
"""
from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE_TESTS = sorted((ROOT / "scripts").glob("tests_*.py"))

PATTERNS = [
    (re.compile(r"git\s+status|'git'\s*,\s*'status'|\"git\"\s*,\s*\"status\""),
     "高", "读真实 git status（脏文件数随提交状态变）"),
    (re.compile(r"getmtime|st_mtime_ns|\bst_mtime\b"),
     "高", "读真实 mtime（随文件写入变）"),
    (re.compile(r"create_connection|socket\s*\(\s*\)\s*\.\s*connect"),
     "中", "探测真实端口（服务启停会变）"),
    (re.compile(r"dgtf_memory[\\/]autonomy[\\/](goals|route_stats|auto_decisions)"),
     "高", "读真实运行数据文件"),
    (re.compile(r"glob\s*\(|rglob\s*\(|iterdir\s*\("),
     "低", "目录枚举（用户新增文件会变）"),
]

# 判据自身构造可控状态的安全信号（同样只看代码，不看注释）
SAFE_CODE = [
    re.compile(r"dirty_count\s*=\s*\d"),
    re.compile(r"TemporaryDirectory|mkdtemp"),
    re.compile(r"\.Ctx\s*=\s*"),
    re.compile(r"class\s+\w*Ctx\s*\("),
]


def code_lines(path: Path):
    """返回 {行号: 该行代码文本}，跳过注释与纯字符串。"""
    raw = path.read_bytes()
    out = {}
    try:
        for tok in tokenize.tokenize(io.BytesIO(raw).readline):
            # ★ 只跳过注释，**保留字符串**：git 调用恰恰写成 ["git","status"]，
            #   把字符串也跳过会让审计器漏检（变异体测试抓到过这一点）。
            if tok.type == tokenize.COMMENT:
                continue
            if tok.type in (tokenize.NL, tokenize.NEWLINE,
                            tokenize.INDENT, tokenize.DEDENT,
                            tokenize.ENCODING, tokenize.ENDMARKER):
                continue
            ln = tok.start[0]
            out[ln] = out.get(ln, "") + tok.string
    except (tokenize.TokenError, IndentationError):
        for i, ln in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
            s = ln.split("#", 1)[0]
            if s.strip():
                out[i] = s
    return out


def scan_file(path: Path):
    lines = code_lines(path)
    hits = []
    for ln_no in sorted(lines):
        code = lines[ln_no]
        for pat, level, desc in PATTERNS:
            if pat.search(code):
                hits.append({"line": ln_no, "level": level,
                             "desc": desc, "text": code.strip()[:110]})
    joined = "\n".join(lines.values())
    safe = [m.pattern for m in SAFE_CODE if m.search(joined)]
    return {"file": path.name, "hits": hits, "safe_markers": safe,
            "code_lines": len(lines)}


def _self_test() -> bool:
    """植入一个已知违规的判据，确认审计能抓到。"""
    import tempfile
    body = ('import subprocess\n'
            'def t():\n'
            '    return subprocess.run(["git", "status", "--porcelain"],\n'
            '                          capture_output=True).stdout\n')
    try:
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "tests_mutant_bad.py"
            f.write_text(body, encoding="utf-8")
            r = scan_file(f)
            high = [h for h in r["hits"] if h["level"] == "高"]
            return len(high) >= 1 and not r["safe_markers"]
    except Exception:
        return False


def main():
    print("审计门禁判据的外部状态依赖（%d 个脚本；已跳过注释、保留字符串）\n"
          % len(GATE_TESTS))
    risky = []
    for f in GATE_TESTS:
        r = scan_file(f)
        if not r["hits"]:
            print("%-32s 无外部状态命中" % r["file"])
            continue
        by_level = {}
        for h in r["hits"]:
            by_level.setdefault(h["level"], []).append(h)
        guard = "有" if r["safe_markers"] else "无"
        print("%-32s 代码行=%-4d 安全信号=%s" % (r["file"], r["code_lines"], guard))
        for level in ("高", "中", "低"):
            for h in by_level.get(level, []):
                print("   [%s] L%-4d %s" % (level, h["line"], h["desc"]))
                print("        %s" % h["text"])
        if "高" in by_level:
            risky.append({"file": r["file"], "n": len(by_level["高"]),
                          "guarded": bool(r["safe_markers"])})
        print()

    # ★ 审计自带变异体：证明它真能抓到违规，而不是永远绿。
    self_test_ok = _self_test()
    print("自动变异体自检: %s" % ("有牙（能抓到植入的 git status 违规）"
                                 if self_test_ok else "**没牙（漏检）**"))

    print("=" * 62)
    bad = [x for x in risky if not x["guarded"]]
    if not self_test_ok:
        print("审计器无效：变异体都没抓到，本判据不成立")
        return 2
    print("高风险且无防护的判据（需修）：")
    if bad:
        for x in bad:
            print("  - %-30s 高危点=%d" % (x["file"], x["n"]))
    else:
        print("  无")
    print("\n高风险但有临时/注入防护的判据（可接受）：")
    good = [x for x in risky if x["guarded"]]
    for x in good:
        print("  - %-30s 高危点=%d" % (x["file"], x["n"]))
    if not good:
        print("  无")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
