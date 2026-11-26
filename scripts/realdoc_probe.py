"""真实文档复测：合成数据上的结论，能不能迁移到真实文本。

前面 10 个实验用的都是"虚构公司 + 单一数值"的合成事实。
外部效度的最大威胁就在这里 —— 真实文档里数字密度高、指代多、上下文杂。

做法：从 docs/ 下抽真实中文段落，自动找「实体 + 唯一数值」对，构造问题，
     再做同样的「换值」扰动。标签仍是"答案是否在段落里"。

若能复现同量级读数，说明结论可迁移；若显著变差，说明前面全部结论只适用于
受控的合成场景 —— 那是必须知道的。

用法：
    python scripts/realdoc_probe.py --limit 20 --layer 9
"""
from __future__ import annotations

import argparse
import glob
import math
import random
import re
import statistics
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mve1_amp_probe import number_spans, build_prompt, generate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NUM_RE = re.compile(r"(\d+(?:\.\d+)?)")
ENT_RE = re.compile(r"([\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z\-]{1,9})[^\d\u4e00-\u9fa5]{0,8}"
                    r"(\d+(?:\.\d+)?)")


def collect_items(limit: int, seed: int = 20261126):
    rng = random.Random(seed)
    files = sorted(glob.glob(str(ROOT / "docs" / "*.md")))
    rng.shuffle(files)
    items = []
    for fp in files:
        try:
            text = Path(fp).read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n", text)]
        for p in paras:
            if not (100 <= len(p) <= 320):
                continue
            # 过滤表格、代码、标题、清单 —— 这些不是正文，问题会生硬
            if any(ch in p for ch in ("|", "```", "->", "==")) or p.lstrip().startswith(("#", "-", "*", "1.")):
                continue
            zh = sum(1 for ch in p if "\u4e00" <= ch <= "\u9fff")
            if zh / max(len(p), 1) < 0.5:
                continue
            for m in ENT_RE.finditer(p):
                ent, val = m.group(1), m.group(2)
                if len(val) < 2 or p.count(val) != 1:
                    continue
                if len(ent) < 2 or ent in ("第", "共", "共约"):
                    continue
                items.append({
                    "doc": p, "value": val, "ent": ent,
                    "q": f"根据资料，{ent}是多少？只输出数值。",
                })
                break
            if len(items) >= limit * 4:
                break
        if len(items) >= limit * 4:
            break
    rng.shuffle(items)
    return items[:limit]


@torch.no_grad()
def probe_one(model, tok, p_o, p_s, ans, layer, k=3):
    enc = tok(p_o + ans, return_offsets_mapping=True, return_tensors="pt")
    off = enc["offset_mapping"][0].tolist()
    keep = [i for i, (a, _) in enumerate(off) if a >= len(p_o)]
    if not keep:
        return []
    out = model(enc["input_ids"].to(model.device),
                output_hidden_states=True, output_attentions=True)
    T = enc["input_ids"].shape[1]
    h_p = out.hidden_states[layer][0].float().cpu()
    A = out.attentions[layer][0].float().cpu()
    lp = torch.log_softmax(out.logits[0].float().cpu(), dim=-1)
    ent = -(lp.exp() * lp).sum(-1) / math.log(lp.shape[-1])

    enc_s = tok(p_s + ans, return_offsets_mapping=True, return_tensors="pt")
    off_s = enc_s["offset_mapping"][0].tolist()
    keep_s = [i for i, (a, _) in enumerate(off_s) if a >= len(p_s)]
    if not keep_s:
        return []
    out_s = model(enc_s["input_ids"].to(model.device), output_hidden_states=True)
    h_m = out_s.hidden_states[layer][0].float().cpu()

    spans = number_spans(ans, len(p_o))
    m = min(h_p.shape[0] - keep[0], h_m.shape[0] - keep_s[0])
    rows = []
    for ti in range(m):
        t, ts = keep[0] + ti, keep_s[0] + ti
        delta = float(torch.norm(h_p[t] - h_m[ts]))
        p = A[:, t, :].mean(0)[:t + 1]
        av = 1.0 - float(p.max())
        nxt = ent[t + 1: min(t + 1 + k, T)]
        fe = float(nxt.mean()) if nxt.numel() else float("nan")
        cs, ce = off[t][0], off[t][1]
        owner = None
        for (ns, ne, txt) in spans:
            if cs < ne and ce > ns:
                owner = txt
                break
        if owner is None or len(owner) < 2 or fe != fe:
            continue
        rows.append({"delta": delta, "a_void": av, "fe": fe,
                     "grounded": int(owner in p_o)})
    return rows


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(0)
    items = collect_items(args.limit)
    print(f"[1/3] 从 docs/ 抽到 {len(items)} 条真实段落")
    if len(items) < 8:
        print("      可用段落太少（真实文本数字唯一性苛刻）")
        return 4
    for it in items[:3]:
        print(f"      · {it['ent']} = {it['value']}  | {it['doc'][:40]}…")

    print(f"[2/3] 载入 {args.model}")
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16, attn_implementation="eager")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    rows, used = [], 0
    for it in items:
        val = it["value"]
        alt = f"{int(float(val) * 0.37) if float(val) >= 3 else 7.77:.2f}"
        if val.count(".") == 0:
            alt = str(int(float(val)) + 37)
        doc_s = it["doc"].replace(val, alt, 1)
        p_o = build_prompt(it["doc"], it["q"])
        p_s = build_prompt(doc_s, it["q"])
        ans = generate(model, tok, p_o)
        if not number_spans(ans, len(p_o)):
            continue
        r = probe_one(model, tok, p_o, p_s, ans, args.layer)
        if r:
            used += 1
            rows.extend(r)

    n = len(rows)
    y = [r["grounded"] for r in rows]
    print(f"[3/3] 可用 {used}/{len(items)} 条，n={n}  (+{sum(y)}/-{n-sum(y)})")
    if n < 30:
        print("     样本不足")
        return 4
    imbalanced = sum(y) < 8 or sum(y) > n - 8
    if imbalanced:
        print("     ⚠ 严重不平衡 —— 以下仅作描述性读数，不构成判据结论")

    def auc(y, s):
        nn = len(y)
        pos = sum(y)
        neg = nn - pos
        if pos == 0 or neg == 0:
            return float("nan")
        order = sorted(range(nn), key=lambda i: s[i])
        ranks = [0.0] * nn
        i = 0
        while i < nn:
            j = i
            while j + 1 < nn and s[order[j + 1]] == s[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for kk in range(i, j + 1):
                ranks[order[kk]] = avg
            i = j + 1
        sp = sum(ranks[i] for i in range(nn) if y[i])
        return (sp - pos * (pos + 1) / 2.0) / (pos * neg)

    a_d = auc(y, [r["delta"] for r in rows])
    a_v = auc(y, [r["a_void"] for r in rows])
    a_f = auc(y, [-r["fe"] for r in rows])
    print(f"\n      AUC(Δ)       = {a_d:.4f}   （合成数据上是 0.976）")
    print(f"      AUC(a_void)  = {a_v:.4f}   （合成数据上是 0.945）")
    print(f"      AUC(-fe)     = {a_f:.4f}   （合成数据上是 0.957）")

    g = [r["delta"] for r in rows if r["grounded"] == 1]
    u = [r["delta"] for r in rows if r["grounded"] == 0]
    print(f"\n      Δ|pos = {statistics.mean(g):.2f}   Δ|neg = {statistics.mean(u):.2f}")

    if imbalanced:
        print("\n=== 结论 ===")
        print("      真实文档下模型几乎总在复制，负样本不足，无法判定退化程度。")
        print("      这本身就是一条结论：合成数据高估了幻觉发生率。")
        print("      前面所有 AUC 是在『人为制造的幻觉』上测的，不能直接当线上指标。")
        return 0

    print("\n=== 判据（真实文本下是否退化）===")
    checks = [
        ("Δ 仍可用（AUC ≥ 0.75）", a_d >= 0.75, f"{a_d:.3f}"),
        ("相对合成数据退化 ≤ 0.15", a_d >= 0.976 - 0.15, f"退化 {0.976-a_d:+.3f}"),
        ("a_void 仍可用（≥0.70）", a_v >= 0.70, f"{a_v:.3f}"),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<26} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="真实文档复测")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
