# -*- coding: utf-8 -*-
"""产物形状对账：从最新一次落盘 md 里抽出四层的
   (1) 实际圈数 / 停止理由  (2) 终态显形的段落全文，
供人对照「四层产物各显什么」这条判据。
用法: python audit_shapes.py [md路径]
"""
import sys, re, glob, os

LAYERS = [("0", "修行"), ("1", "研究"), ("both", "对撞"), ("all", "元")]


def pick_md():
    if len(sys.argv) > 1:
        return sys.argv[1]
    fs = sorted(glob.glob("outputs/*.md"), key=os.path.getmtime)
    return fs[-1] if fs else None


def main():
    path = pick_md()
    if not path:
        print("没有落盘文件"); return
    print("文件:", path, "\n" + "=" * 72)
    src = open(path, encoding="utf-8").read()
    lines = src.split("\n")

    # 每层区块：从 "## 0" 这样的行到**下一个层标题**。
    #   ⚠️ 不能按 "## " 切：层内还有 "## 一、" 这类段标题，会把区块截断
    #   （2026-09-25 踩过：研究层因此被截到第一个段标题，池统计全丢）。
    names = {n for n, _ in LAYERS}
    heads = [(i, lines[i][3:].strip()) for i, l in enumerate(lines)
             if l.startswith("## ") and lines[i][3:].strip() in names]
    bounds = []
    for k, (i, name) in enumerate(heads):
        if name in ("0", "1", "both", "all"):
            end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
            bounds.append((name, i, end))

    for name, label in LAYERS:
        seg = next((b for b in bounds if b[0] == name), None)
        if not seg:
            continue
        body = lines[seg[1]:seg[2]]
        print(f"\n### 【{label}层 · entry={name}】")
        for l in body:
            if (l.startswith("**实际走了") or l.startswith("**螺旋停止**")
                    or l.startswith("**清算交代**")):
                print("   " + l.strip())
        # 终态显形：第一段（"## 一、" 到下一个 "## "）
        st = next((i for i, l in enumerate(body) if l.startswith("## 一、")), None)
        if st is None:
            continue
        en = next((i for i in range(st + 1, len(body))
                   if body[i].startswith("## ")), len(body))
        print("   --- 终态显形（第一段）---")
        for l in body[st:en]:
            if l.strip():
                print("   " + l.strip()[:200])


if __name__ == "__main__":
    main()
