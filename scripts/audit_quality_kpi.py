# -*- coding: utf-8 -*-
"""质量 KPI 口径分析（2026-11-20 Round 35）。只读 outputs/*.md + 同名 packed.json。"""
import json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
DOCS = ROOT / "docs"


def is_main(p):
    if not re.match(r"^\d{8}_\d{6}_", p.name):
        return False
    return not re.search(r"\.(修行|研究|对撞|元)\.md$", p.name)


ALL = sorted([p for p in OUT.glob("*.md") if is_main(p)],
             key=lambda x: x.stat().st_mtime, reverse=True)


def classify(reason):
    r = str(reason or "")
    if not r.strip():
        return "无原因（应修）"
    if "路线回答契约缺失" in r or "回答契约修复后仍缺失" in r or "回答契约已补齐" in r:
        return "表达契约（缺失/修复）"
    if "过程合同" in r or "过程标准" in r:
        return "过程合同未达标"
    if "逐层 solve gate" in r:
        return "层内提前解答（待外部验证）"
    if "外部验证" in r or "人类签署" in r:
        return "需外部验证/签署（设计如此）"
    if "截断" in r or "预算" in r:
        return "预算截断"
    if "未就绪" in r:
        return "其他未就绪（兜底）"
    return "其他"


def scan(items):
    ready = Counter(); quality = Counter(); cats = Counter(); reasons = Counter()
    contract_missing = Counter(); contract_samples = []
    contract_missing_docs = 0
    _sample_by_type = Counter(); _sample_md = set()
    no_pack = 0; vr = 0; vnr = 0; partial = 0
    # ★ 三口径（2026-11-24）：answer_ready 混了「可用」与「已外部验证」
    raw_true = 0; usable = 0; design_blocked = 0
    for md in items:
        pk = OUT / (md.stem + ".packed.json")
        if not pk.is_file():
            no_pack += 1
            continue
        try:
            d = json.loads(pk.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            no_pack += 1
            continue
        q = d.get("quality") or {}
        r = bool(q.get("answer_ready"))
        aq = str(q.get("answer_quality") or "") or "(空)"
        ready[r] += 1
        quality[aq] += 1
        if aq == "verified":
            if r:
                vr += 1
            else:
                vnr += 1
        if bool(q.get("partial")):
            partial += 1
        rs = str(q.get("answer_ready_reason") or "").strip()
        # 原始就绪 / 可交付：优先看 quality 内嵌的 answer_summary，回退顶层
        _asum = q.get("answer_summary") if isinstance(q.get("answer_summary"), dict) else {}
        if not _asum:
            _asum = d.get("answer_summary") if isinstance(d.get("answer_summary"), dict) else {}
        _rawv = _asum.get("raw_answer_ready")
        _raw_true = (_rawv is True or str(_rawv).strip().lower() == "true")
        _ans_text = str(_asum.get("answer") or "").strip()
        if _raw_true:
            raw_true += 1
        cats[classify(rs)] += 1
        reasons[rs[:60] or "(无原因)"] += 1
        # ★ 表达契约缺失项细分 + 抽样：用于人工复核修复提示是否只产出套话。
        ra = d.get("route_answer_audit") or {}
        if ra:
            miss = [str(x) for x in (ra.get("missing") or [])]
        else:
            miss = [str(x) for x in (q.get("answer_contract_missing") or [])]
        if not r:
            if _raw_true and _ans_text and not miss:
                usable += 1
            if ("外部验证" in rs) or ("人类签署" in rs):
                design_blocked += 1
        if miss:
            contract_missing_docs += 1
            contract_missing.update(miss)
            # 按缺失类型分层抽样：每类最多 2 条、总上限 12 条，避免样本全是同一类。
            _ans = str(((q.get("answer_summary") or {}).get("answer")) or "")
            for _m in miss:
                if (_sample_by_type[_m] < 2 and len(contract_samples) < 12
                        and md.name not in _sample_md):
                    _sample_by_type[_m] += 1
                    _sample_md.add(md.name)
                    contract_samples.append({
                        "md": md.name,
                        "focus": _m,
                        "missing": miss,
                        "reason": rs[:160],
                        "answer_head": _ans[:220].replace("\n", " "),
                    })
    n = ready[True] + ready[False]
    return dict(main=len(items), with_pack=n, no_pack=no_pack,
                ready_true=ready[True], ready_false=ready[False],
                ready_rate=round(100.0 * ready[True] / n, 1) if n else 0.0,
                raw_true=raw_true, usable_true=usable,
                usable_rate=round(100.0 * usable / n, 1) if n else 0.0,
                design_blocked=design_blocked,
                design_blocked_rate=round(100.0 * design_blocked / n, 1) if n else 0.0,
                quality=dict(quality), cats=dict(cats), partial=partial,
                vr=vr, vnr=vnr,
                contract_missing=dict(contract_missing),
                contract_missing_docs=contract_missing_docs,
                contract_samples=contract_samples,
                top=[(k, v) for k, v in reasons.most_common(15)])


recent = scan(ALL[:200])
allrun = scan(ALL)
lines = ["# 质量 KPI 口径分析（2026-11-24 刷新手口径；原 2026-11-20 Round 35）", "",
         "> 数据来源：outputs/*.md 主产物 + 同名 packed.json 的 quality 字段。",
         "> 目的：确认 **verified 22.1% / answer_ready=false 82%** 口径是否虚警，",
         "> 并把未就绪原因归类，区分「设计如此」与「可修」。", ""]
for label, d in (("最近 200 份主产物", recent), ("全部主产物", allrun)):
    lines += ["## " + label, "", "| 指标 | 数值 |", "|---|---|",
              "| 主产物 | %d |" % d["main"],
              "| 有 packed 记录 | %d |" % d["with_pack"],
              "| 无 packed（旧/归档） | %d |" % d["no_pack"],
              "| answer_ready=true / false | %d / %d |" % (d["ready_true"], d["ready_false"]),
              "| **ready 率** | **%.1f%%** |" % d["ready_rate"],
              "| partial | %d |" % d["partial"],
              "| answer_quality 分布 | %s |" % json.dumps(d["quality"], ensure_ascii=False),
              "| verified 且 ready / verified 未 ready | %d / %d |" % (d["vr"], d["vnr"]),
              "", "### 三个口径（同一批产物，别混着读）", "",
              "| 口径 | 数量 | 比率 | 含义 |", "|---|---|---|---|",
              "| answer_ready（严格） | %d | %.1f%% | 契约完整 **且** 外部验证/人类签署齐备 |"
              % (d["ready_true"], d["ready_rate"]),
              "| answer_usable（可交付） | %d | %.1f%% | 原始就绪 + 答案非空 + 契约无缺失（不要求外部验证） |"
              % (d["usable_true"], d["usable_rate"]),
              "| 其中「等人签核」 | %d | %.1f%% | 只因未外部验证/未人类签署而未 ready |"
              % (d["design_blocked"], d["design_blocked_rate"]),
              "| raw_answer_ready=True | %d | — | 原始就绪计数（分母同上） |" % d["raw_true"],
              "", "> 读法：`usable` 才是能力读数；`design_blocked` 是流程积压。"
              "两者差值不为 0 说明 answer_ready 单一字段承担了两种语义。",
              "", "### 未就绪原因分类", "", "| 类别 | 数量 |", "|---|---|"]
    for k, v in sorted(d["cats"].items(), key=lambda x: -x[1]):
        lines.append("| %s | %d |" % (k, v))
    if d["contract_missing"]:
        lines += ["", "### 表达契约缺失项细分（falsifier/未知/张力）", "",
                  "| 缺失项 | 数量 |", "|---|---|"]
        for k, v in sorted(d["contract_missing"].items(), key=lambda x: -x[1]):
            lines.append("| %s | %d |" % (k, v))
    lines += ["", "### 高频原因（前 15，60 字截断）", "", "| 原因 | 数量 |", "|---|---|"]
    for k, v in d["top"]:
        lines.append("| %s | %d |" % (str(k).replace("|", "\\|"), v))
    lines.append("")
_c = recent["cats"]; _n = recent["with_pack"]
_contract = _c.get("表达契约（缺失/修复）", 0)
_process = _c.get("过程合同未达标", 0)
_ext = (_c.get("需外部验证/签署（设计如此）", 0)
        + _c.get("层内提前解答（待外部验证）", 0))
_noreason = _c.get("无原因（应修）", 0)
_cm = recent["contract_missing"]
lines += ["## 结论（按数据自动归纳）", "",
          "1. ready=false 共 **%d** 条（有 packed %d 条）：其中**表达契约 %d 条**、"
          "**过程合同未达标 %d 条**，合计 **%d 条（%.1f%%）** —— 这是主要可修项"
          "（引擎输出契约 / 过程门），不是「质量差」的同义词。"
          % (recent["ready_false"], _n, _contract, _process,
             _contract + _process,
             round(100.0 * (_contract + _process) / max(1, _n), 1)),
          "2. 「设计如此」类（需外部验证/签署/层内提前解答待验证）**%d 条**，"
          "不应被当作缺陷；verified 需要外部 gold，本来就不会自动变绿。" % _ext,
          "3. **无原因 %d 条** —— E10c 不变量（未就绪必须给原因、三出口同源）要求为 0。"
          % _noreason,
          "4. ready 率 **%.1f%%**（verified 且 ready %d；verified 但被表达/过程门拦下 %d）。"
          % (recent["ready_rate"], recent["vr"], recent["vnr"]),
          "5. 表达契约缺失项细分（最近 200）：%s；缺失产物 **%d 条**（同一条产物多处"
          "缺失只计一次，供门禁阈值使用）。抽样见 "
          "`docs/quality_kpi_latest.json` 的 `recent.contract_samples`，"
          "用于人工复核修复提示是否只产出机械套话。"
          % (json.dumps(_cm, ensure_ascii=False), recent["contract_missing_docs"]),
          "",
          "## 用法", "",
          "    python -X utf8 scripts/audit_quality_kpi.py            # 刷新本报告",
          "    python -X utf8 scripts/audit_quality_kpi.py --json-out docs/quality_kpi_latest.json",
          ""]
p = DOCS / "reports" / "quality_kpi_analysis_20261120.md"
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text("\n".join(lines), encoding="utf-8")
if "--json-out" in sys.argv:
    _jp = Path(sys.argv[sys.argv.index("--json-out") + 1])
    if not _jp.is_absolute():
        _jp = ROOT / _jp
    _jp.parent.mkdir(parents=True, exist_ok=True)
    _jp.write_text(json.dumps({"recent": recent, "all": allrun},
                              ensure_ascii=False, indent=1, default=str),
                   encoding="utf-8")
print(json.dumps({"recent": {k: recent[k] for k in ("main", "with_pack", "no_pack", "ready_true", "ready_false", "ready_rate", "partial", "vr", "vnr")},
                  "recent_cats": recent["cats"], "recent_quality": recent["quality"],
                  "recent_contract_missing": recent["contract_missing"],
                  "recent_contract_missing_docs": recent["contract_missing_docs"],
                  "all": {k: allrun[k] for k in ("main", "with_pack", "no_pack", "ready_true", "ready_false", "ready_rate", "partial", "vr", "vnr")},
                  "all_cats": allrun["cats"], "all_quality": allrun["quality"]},
                 ensure_ascii=True, indent=1)[:2600])
