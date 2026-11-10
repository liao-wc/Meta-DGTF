# -*- coding: utf-8 -*-
"""池冗余度对账：量各层池里"换说法的重复"占多少。

为什么要有这个：池的条数本身不代表信息量。跑得越久，
同一处断口越可能被换个说法再记一次——条数在涨，独立内容没涨。
冗余度是"这一层是不是在原地打转"的**事后**证据
（圈间停止是事前的，它俩应该指向同一个结论）。

用法: python audit_pool.py [md路径1] [md路径2] ...
      不给路径就取 outputs/ 下最新的那个。
"""
import sys, glob, os
import importlib.util

spec = importlib.util.spec_from_file_location(
    "m", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "元DGTF-V1.20.2.py"))
m = importlib.util.module_from_spec(spec)
sys.modules["m"] = m
spec.loader.exec_module(m)

LAYERS = [("0", "修行"), ("1", "研究"), ("both", "对撞"), ("all", "元")]
THR = 0.75          # 与圈间停止"近似"的口径一致
SECTIONS = [("**& 印记**", "&"), ("**悬空线头**", "线头")]


def bounds_of(lines):
    """层区块 = 从 "## <层>" 到**下一个层标题**（不是下一个 "## "）。
       层内还有 "## 一、" 这类段标题，按 "## " 切会把区块截断。"""
    names = dict(LAYERS)
    heads = [(i, lines[i][3:].strip()) for i, l in enumerate(lines)
             if l.startswith("## ") and lines[i][3:].strip() in names]
    b = {}
    for k, (i, name) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        b.setdefault(name, (i, end))
    return b


def section(lines, rng, marker):
    i, end = rng
    st = next((j for j in range(i, end) if lines[j].startswith(marker)), None)
    if st is None:
        return []
    out = []
    for j in range(st + 1, end):
        l = lines[j]
        if l.startswith("**") or l.startswith("## "):
            break
        if l.startswith("- "):
            out.append(l[2:].strip())
    return out


def cluster(items, thr=THR):
    """贪心聚类：与任一成员相似 ≥ thr 就归进那一类。"""
    groups = []
    for it in items:
        for g in groups:
            if any(m._sim_ratio(it, x) >= thr for x in g):
                g.append(it)
                break
        else:
            groups.append([it])
    return groups


def audit(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    b = bounds_of(lines)
    print(f"\n=== {os.path.basename(path)} ===")
    print(f"{'层':6s}{'池项':8s}{'条数':>6s}{'独立':>6s}{'冗余':>10s}")
    tot_n = tot_g = 0
    for name, label in LAYERS:
        if name not in b:
            continue
        for marker, tag in SECTIONS:
            items = section(lines, b[name], marker)
            if not items:
                continue
            g = cluster(items)
            dup = len(items) - len(g)
            tot_n += len(items)
            tot_g += len(g)
            print(f"{label:6s}{tag:8s}{len(items):6d}{len(g):6d}"
                  f"{dup:6d} ({dup / len(items) * 100:3.0f}%)")
    if tot_n:
        print(f"{'合计':6s}{'':8s}{tot_n:6d}{tot_g:6d}"
              f"{tot_n - tot_g:6d} ({(tot_n - tot_g) / tot_n * 100:3.0f}%)")
    return tot_n, tot_g


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        fs = sorted(glob.glob("outputs/*.md"), key=os.path.getmtime)
        args = [fs[-1]] if fs else []
    if not args:
        print("没有落盘文件")
        sys.exit(1)
    for p in args:
        audit(p)
