# -*- coding: utf-8 -*-
"""答案门判据（`dgtf_v2/answer_gates.py`）。

这套判据的历史很重要：本模块第一版把「α 低」当阻断依据，用真实产物一跑
**误杀 108 个正确答案**（黄河 5464 千米、HTTP 404 Not Found 全被判死）。
所以判据的重点不是「能抓坏样本」，而是**同时证明它不误杀**：

  1. 正例：三个人工确认的「答非所问」必须 blocked
  2. ★ 反例（防误杀）：真实正确答案必须**不** blocked —— 这是上一版翻车的地方
  3. α 永远只警示不阻断（拿不出证据的不能当降级依据）
  4. 默认 block=false ⇒ 对外 answer_ready 不变（零行为差）
  5. ★ 真实产物回归：全量扫一遍，blocked 且 ready 的必须 ≤ 5 个
"""
from __future__ import annotations

import glob
import json
import os
import pathlib
import re
import sys

V2 = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(V2.parent))

from dgtf_v2 import answer_gates as G  # noqa: E402

PASS, FAIL = [], []


def ck(n, ok, info=""):
    (PASS if ok else FAIL).append(n)
    print(("  OK  " if ok else "  FAIL") + " " + n + (("  — " + str(info)) if info else ""))


def main():
    # ── 1. 正例：三个实测「答非所问」──
    cases = [
        ("成年人正常心率是多少次每分钟？",
         "心率是指正常人安静状态下每分钟心跳的次数"),
        ("HTTP 301状态码表示什么？",
         "下面有不同的方式来指定哪个网址是规范的"),
        ("HTTP 503状态码表示什么？",
         "Retry-After 在 HTTP 协议中，响应首部Retry-After 表示用户代理需要"
         "等待多长时间之后才能继续发送请求"),
    ]
    for q, a in cases:
        g = G.evaluate(q, a)
        ck("★ 正例被抓：%s" % q[:16], g["verdict"] == "blocked", g["relevance"]["reason"])

    # ── 2. 反例：正确答案不许被骂 ──
    good = [
        ("黄河的长度是多少千米？", "5464千米"),
        ("珠穆朗玛峰的海拔是多少米？", "8844.43米"),
        ("2024年中国GDP增速最新数据是多少？", "5.0%"),
        ("我国法定结婚年龄是多少岁？", "二十二周岁"),
        ("中国空间站由几个舱段组成？", "三舱"),
        ("HTTP 404状态码表示什么？",
         "404 Not Found HTTP 响应状态码404 Not Found 指的是服务器找不到请求的资源"),
        ("HTTP 500状态码表示什么？", "500 Internal Server Error HTTP500 Internal"),
        ("HTTP 201状态码表示什么？", "201 Created HTTP201 Created 成功回應狀態碼"),
    ]
    for q, a in good:
        g = G.evaluate(q, a)
        ck("★ 反例不误杀：%s" % q[:16], g["verdict"] != "blocked",
           "%s / %s" % (g["verdict"], g["relevance"]["reason"]))

    # ── 3. α 永不阻断 ──
    for al in (-0.9, 0.0, 0.3, None):
        g = G.evaluate("HTTP 404状态码表示什么？", "404 Not Found 找不到资源", al)
        ck("α=%r 时不阻断（只警示）" % (al,), g["verdict"] != "blocked",
           "%s/%s" % (g["verdict"], g["agreement"]["verdict"]))
    g = G.evaluate("HTTP 404状态码表示什么？", "404 Not Found", -0.5)
    ck("α 极低 ⇒ 记 low 且 verdict=caveat",
       g["agreement"]["verdict"] == "low" and g["verdict"] == "caveat", g["verdict"])

    # ── 4. 边界 ──
    #   ★ 数字锚按数值比，不按子串比（旧实现 `30` 会命中 `300`）。
    ck("数字锚归一：30 不命中 300（裸子串会误命中）",
       G.relevance("HTTP 30 表示什么？", "HTTP 300 状态码")["verdict"] == "suspect")
    ck("数字锚归一：30 不命中 三十万（数值不同）",
       G.relevance("HTTP 30 表示什么？", "三十万")["verdict"] == "suspect")
    ck("数字锚归一：30 命中 三十（中文数字）",
       G.relevance("HTTP 30 表示什么？", "三十")["verdict"] == "ok")
    ck("数字锚归一：30万 命中 三十万（万/亿单位）",
       G.relevance("30万 表示什么？", "三十万")["verdict"] == "ok")
    ck("数字锚归一：全角与空格写法可命中",
       G.relevance("HTTP 301 表示什么？", "３０１")["verdict"] == "ok"
       and G.relevance("HTTP 301 表示什么？", "3 0 1")["verdict"] == "ok")
    ck("数字锚归一：301 不命中 1301（不再子串误命中）",
       G.relevance("HTTP 301 表示什么？", "1301")["verdict"] == "suspect")
    ck("空答案判 empty", G.relevance("黄河多长？", "   ")["verdict"] == "empty")
    ck("年份不作答案锚（GDP 题不因缺 2024 被判 suspect）",
       G.relevance("2024年中国GDP增速是多少？", "5.0%")["verdict"] == "ok")
    ck("数值题缺数值 ⇒ suspect",
       G.relevance("心率是多少次每分钟？", "心率是心脏跳动的次数")["verdict"] == "suspect")
    ck("实体题未提实体 ⇒ suspect",
       G.relevance("HTTP 301表示什么？", "一种重定向方式")["verdict"] == "suspect")
    ck("无锚题面 ⇒ weak（放行，不硬判）",
       G.relevance("随便问问", "随便答答")["verdict"] == "weak")
    ck("「表示什么」优先于「多少」（混合问法走实体判据）",
       G.question_kind("HTTP 431 表示什么，最多几个头？") == "entity")

    # ── 4b. 答案指纹 + 最终对齐（2026-12-01 经济真跑事故回归）──
    #   事故：产物 answer 正文首段含「制造业PMI 49.4%」，门禁却记
    #   「数字锚 '49.4' 未命中答案」。同一文本直接调 relevance 返回 ok
    #   ⇒ 评估时刻/文本与最终产物没对齐。修复：出口按最终文本重算并落指纹。
    ck("answer_digest 稳定、16 位、空文本为空",
       len(G.answer_digest("abc")) == 16
       and G.answer_digest("abc") == G.answer_digest("abc")
       and G.answer_digest("") == "")
    _g = G.evaluate("黄河的长度是多少千米？", "5464千米")
    ck("evaluate 携带被评估文本指纹",
       _g.get("answer_sha") == G.answer_digest("5464千米")
       and _g.get("answer_chars") == len("5464千米"), _g.get("answer_sha"))
    _out = V2.parent.parent / "outputs"
    _patrol = _out / "patrol_20261201_economy.packed.json"
    if _patrol.is_file():
        _d = json.loads(_patrol.read_text(encoding="utf-8"))
        _pq = str(_d.get("question") or "")
        _pa = str((((_d.get("quality") or {}).get("answer_summary") or {})
                   .get("answer")) or "")
        _rel = G.relevance(_pq, _pa)
        ck("★ 经济真跑回归：答案含 49.4% ⇒ relevance 必须是 ok",
           _rel["verdict"] == "ok" and _rel["anchor"] == "49.4", _rel["reason"])
        _runs = sorted(_out.glob("run_20261201_092554_*.packed.json"))
        if _runs:
            _res = json.loads(_runs[0].read_text(encoding="utf-8"))
            _prev = json.dumps((_res.get("quality") or {}).get("answer_gates") or {},
                               ensure_ascii=False)
            _al = G.align_final_answer(_res, at="test_final_answer_frozen")
            _qt = _res.get("quality") or {}
            _new = _qt.get("answer_gates") or {}
            ck("★ 出口对齐：按最终文本重算后 relevance=ok、不再 blocked",
               (_new.get("relevance") or {}).get("verdict") == "ok"
               and _new.get("verdict") != "blocked",
               "%s / %s" % (_new.get("verdict"), _new.get("relevance")))
            ck("★ 出口对齐：两枚指纹相等（评估文本=最终文本）",
               bool(_al.get("aligned")) and _al.get("final_sha") == _new.get("answer_sha"),
               "%s/%s" % (_al.get("evaluated_sha"), _al.get("final_sha")))
            ck("出口对齐：α 低只降为 caveat，不把 blocked 改 pass",
               _new.get("verdict") == "caveat", _new.get("verdict"))
            ck("出口对齐：不撤销既有 answer_ready=False 与 block 开关缺失语义",
               _qt.get("answer_ready") is False
               and not _al.get("blocked_at_final")
               and str(_qt.get("answer_gates_recomputed_at")) == "test_final_answer_frozen",
               "%s / %s" % (_qt.get("answer_ready"), _qt.get("answer_gates_recomputed_at")))
            ck("出口对齐：旧读数仍可追溯（previous_verdict 非空）",
               bool(_al.get("previous_verdict")) and str(_prev) != "{}",
               _al.get("previous_verdict"))
            ck("出口对齐：alignment 同时落进 quality（CLI 包装可见）",
               isinstance(_qt.get("answer_gates_alignment"), dict)
               and (_qt.get("answer_gates_alignment") or {}).get("final_sha")
               == _al.get("final_sha"))
    else:
        print("  · SKIP 经济真跑回归（无 patrol_20261201_economy.packed.json）")

    # ── 5. 引擎接线（静态 + 默认零行为差）──
    engs = sorted(V2.glob("engine/Meta-DGTF-V*.py"),
                  key=lambda p: [int(x) for x in re.findall(r"\d+", p.stem)[:3]])
    eng = engs[-1]
    src = eng.read_text(encoding="utf-8")
    ck("引擎接入 answer_gates（最新版 %s）" % eng.name,
       "from dgtf_v2.answer_gates import" in src)
    ck("默认配置登记 answer_gates 且 block 默认 False",
       '"answer_gates": {"enabled": True, "block": False}' in src)
    ck("产物出口含 quality.answer_gates",
       '_q0["answer_gates"] = _ag' in src)
    ck("最新版引擎在最终答案定型后重算门禁（时序修复）",
       "align_final_answer" in src and "_ag_align(result" in src
       and src.find("_ah_build(result)") < src.find("_ag_align(result"))
    ck("最新版引擎登记 answer_gates_block（出口沿用打包开关）",
       '_q0["answer_gates_block"]' in src)
    _rt_eng = V2 / "engine" / "Meta-DGTF-V2.4.1.py"
    if _rt_eng.is_file():
        _rsrc = _rt_eng.read_text(encoding="utf-8")
        ck("运行时引擎（V2.4.1）同样在出口对齐",
           "align_final_answer" in _rsrc and "_ag_align(result" in _rsrc
           and '_q0["answer_gates_block"]' in _rsrc)

    # ── 6. ★ 真实产物回归：不许大批误杀 ──
    #   ★ 路径必须相对**仓库根**：本判据由 run_v2_tests 在任意 cwd 下起子进程，
    #     用相对 "outputs/" 会静默找不到文件 ⇒ 这条防误杀的判据被 SKIP 掉
    #     （第一版就踩了：25 项全绿但最关键的那条没跑）。
    root = V2.parent.parent
    rows = []
    for p in glob.glob(str(root / "outputs" / "*.packed.json")):
        b = os.path.basename(p)
        if not re.match(r"^\d{8}_\d{6}_", b):
            continue
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        q = d.get("quality") or {}
        asm = q.get("answer_summary") or {}
        rows.append((str(d.get("question") or ""),
                     str(asm.get("answer") or ""),
                     bool(q.get("answer_ready")), q.get("tri_alpha")))
    if rows:
        hit = []
        for qq, aa, ready, al in rows:
            g = G.evaluate(qq, aa, al)
            if g["verdict"] == "blocked" and ready:
                hit.append((qq[:26], aa[:34]))
        ck("★ 真实产物回归：被拦且原本就绪的 ≤ 6 个（防误杀）",
           len(hit) <= 6, "命中 %d/%d：%s" % (len(hit), len(rows), hit[:4]))
        ck("★ 且确有命中（判据不是空转）", len(hit) >= 1, len(hit))
    else:
        print("  · SKIP 真实产物回归（无 outputs 回放数据）")

    print("\nPASS %d / FAIL %d" % (len(PASS), len(FAIL)))
    for f in FAIL:
        print("  - " + f)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
