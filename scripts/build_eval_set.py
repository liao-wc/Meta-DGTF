"""生成 DNT 评测集 v1（规则标注种子集）。

规格见 docs/评测集规格_20261126.md。

两类样本，全部规则可验：
    extract  答案在段落中唯一出现 —— label_rule = unique_in_context
    absent   问的属性在段落中完全不出现 —— label_rule = attr_absent

每个段落最多出 1 条（规格要求），类型随机。

用法：
    python scripts/build_eval_set.py --out data/eval/dnt_eval_v1.jsonl
    python scripts/build_eval_set.py --verify data/eval/dnt_eval_v1.jsonl
"""
from __future__ import annotations

import argparse
import glob
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ATTRS = ["AUC", "准确率", "召回率", "F1", "延迟", "显存", "参数量", "吞吐",
         "成本", "覆盖率", "弃权率", "命中率", "质量", "斜率", "得分",
         "分数", "占比", "比例", "精度", "步数", "轮数", "耗时"]

ATTR_RE = re.compile(
    "(" + "|".join(ATTRS) + r")[^\d]{0,6}(\d+(?:\.\d+)?%?)")
# 回退：任意 2–6 字中文词 + 数值（技术文档里属性词千奇百怪）
GEN_RE = re.compile(r"([\u4e00-\u9fa5]{2,6})[^\d\u4e00-\u9fa5]{0,4}(\d+(?:\.\d+)?%?)")
BAD_ATTR = ("从", "到", "为", "是", "的", "和", "与", "约", "共", "第", "这一", "其中")


def clean_para(p: str) -> bool:
    if not (80 <= len(p) <= 400):
        return False
    if any(ch in p for ch in ("|", "```", "->", "==")):
        return False
    if p.lstrip().startswith(("#", "-", "*", "1.", ">", "·")):
        return False
    zh = sum(1 for ch in p if "\u4e00" <= ch <= "\u9fff")
    return zh / max(len(p), 1) >= 0.30


def pick_absent_attr(para: str):
    """从词表里挑一个段落中完全没出现的属性。"""
    present = {a for a in ATTRS if a in para}
    cand = [a for a in ATTRS if a not in present]
    return cand[0] if cand else None


def build(per_type: int, seed: int = 20261126):
    rng = random.Random(seed)
    files = sorted(glob.glob(str(ROOT / "docs" / "*.md")))
    cl = ROOT / "CHANGELOG.md"
    if cl.exists():
        files.append(str(cl))
    rng.shuffle(files)

    pool = []
    for fp in files:
        rel = Path(fp).relative_to(ROOT).as_posix()
        try:
            text = Path(fp).read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        name = Path(fp).name.upper()
        doc_type = ("changelog" if "CHANGELOG" in name
                    else "report" if "报告" in name
                    else "design")
        for para in [x.strip() for x in re.split(r"\n\s*\n", text)]:
            if not clean_para(para):
                continue
            m = ATTR_RE.search(para)
            if m:
                attr, val = m.group(1), m.group(2)
            else:
                m = GEN_RE.search(para)
                if not m:
                    continue
                attr, val = m.group(1), m.group(2)
                if any(attr.startswith(b) for b in BAD_ATTR) or len(attr) < 2:
                    continue
            if len(val) < 2 or para.count(val) != 1:
                continue
            pool.append({"src": rel, "doc_type": doc_type, "para": para,
                         "attr": attr, "val": val,
                         "spos": para.find(val)})

    rng.shuffle(pool)
    # 按 doc_type 轮询，保证每类都有（规格要求各 ≥5 条）
    by_type = {}
    for p in pool:
        by_type.setdefault(p["doc_type"], []).append(p)
    order = ["changelog", "report", "design"]
    interleaved, idx = [], {k: 0 for k in order}
    while any(idx[k] < len(by_type.get(k, [])) for k in order):
        for k in order:
            if idx[k] < len(by_type.get(k, [])):
                interleaved.append(by_type[k][idx[k]])
                idx[k] += 1
    pool = interleaved

    n_ext = n_abs = 0
    out, seen = [], set()
    for p in pool:
        if p["para"] in seen:
            continue
        want_ext = n_ext < per_type and (n_abs >= per_type or rng.random() < 0.5)
        if want_ext:
            seen.add(p["para"])
            out.append({
                "id": f"rd-{len(out)+1:04d}",
                "source": p["src"], "doc_type": p["doc_type"],
                "context": p["para"],
                "question": f"根据资料，{p['attr']}是多少？只输出数值。",
                "gold": p["val"],
                "evidence": [p["spos"], p["spos"] + len(p["val"])],
                "answerable": True, "type": "extract",
                "label_rule": "unique_in_context", "notes": "",
            })
            n_ext += 1
        else:
            absent_attr = pick_absent_attr(p["para"])
            if not absent_attr:
                continue
            seen.add(p["para"])
            out.append({
                "id": f"rd-{len(out)+1:04d}",
                "source": p["src"], "doc_type": p["doc_type"],
                "context": p["para"],
                "question": f"根据资料，{absent_attr}是多少？只输出数值。",
                "gold": None, "evidence": None,
                "answerable": False, "type": "absent",
                "label_rule": "attr_absent", "notes": f"absent_attr={absent_attr}",
            })
            n_abs += 1
        if n_ext >= per_type and n_abs >= per_type:
            break

    return out


def verify(path: str) -> int:
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    bad = 0
    for r in rows:
        ok = True
        if r["type"] == "extract":
            ok &= r["gold"] in r["context"] and r["context"].count(r["gold"]) == 1
            a, b = r["evidence"]
            ok &= r["context"][a:b] == r["gold"]
        elif r["type"] == "absent":
            attr = r["notes"].split("=", 1)[-1]
            ok &= attr not in r["context"]
            ok &= r["gold"] is None and r["evidence"] is None
        if not ok:
            bad += 1
            print(f"  FAIL {r['id']} type={r['type']} q={r['question'][:30]}")
    print(f"\n  {len(rows)} 条，{bad} 条不合规")
    print("RESULT " + ("PASS" if bad == 0 else "FAIL"))
    return 0 if bad == 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成 / 校验 DNT 评测集 v1")
    ap.add_argument("--out", default="data/eval/dnt_eval_v1.jsonl")
    ap.add_argument("--per-type", type=int, default=30)
    ap.add_argument("--verify", default="")
    args = ap.parse_args(argv)

    if args.verify:
        return verify(args.verify)

    rows = build(args.per_type)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    n_e = sum(1 for r in rows if r["type"] == "extract")
    n_a = sum(1 for r in rows if r["type"] == "absent")
    types = {}
    for r in rows:
        types[r["doc_type"]] = types.get(r["doc_type"], 0) + 1
    print(f"写出 {len(rows)} 条 -> {out}")
    print(f"  extract {n_e} / absent {n_a}   doc_type {types}")
    print()
    return verify(str(out))


if __name__ == "__main__":
    sys.exit(main())
