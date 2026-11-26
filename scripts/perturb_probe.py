"""扰动强度实验：AUC 掉到 0.72，到底是标签问题还是扰动太弱。

上一轮的结论是"Δ 测依据性、标签测正确性，两者不等价"。
但还有一个更朴素的解释没排除：

    真实文档里数值密度高（一段十几个数字），只换掉 gold 那一个，
    对表征的扰动被稀释了 —— 而合成数据一段只有 2 个数字。

分辨方法：同一批样本，三种扰动强度
    v1  只换 gold            （现状）
    v2  换 gold + 最近 2 个数值
    v3  换段落里所有数值

若 v3 的 AUC 明显高于 v1，说明是**扰动强度问题**，不是标签问题；
若三者差不多，说明确实是标签体系的问题。

用法：
    python scripts/perturb_probe.py --set data/eval/dnt_eval_v1.jsonl --layer 9
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mve1_amp_probe import build_prompt, number_spans, generate  # noqa: E402

NUM_RE = re.compile(r"\d+(?:\.\d+)?")
ROOT = Path(__file__).resolve().parent.parent


def alt_of(s: str) -> str:
    try:
        v = float(s.rstrip("%"))
    except ValueError:
        return s
    nv = v * 0.37 if v >= 3 else 7.77
    return f"{nv:.2f}" if "." in s else str(int(nv))


def make_variant(ctx: str, gold: str, level: int):
    """level 1: 只换 gold；2: gold + 最近 2 个；3: 全部。"""
    nums = [m.group() for m in NUM_RE.finditer(ctx)]
    targets = []
    if level == 1:
        targets = [gold]
    elif level == 2:
        i = nums.index(gold) if gold in nums else 0
        near = sorted(set([gold] + nums[max(0, i - 1): i + 2]))
        targets = near
    else:
        targets = list(dict.fromkeys(nums))

    out = ctx
    for t in targets:
        if t in out:
            out = out.replace(t, alt_of(t), 1) if out.count(t) == 1 else out.replace(t, alt_of(t))
    return out, len(targets)


@torch.no_grad()
def delta_only(model, tok, p_o, p_s, ans, layer):
    enc = tok(p_o + ans, return_offsets_mapping=True, return_tensors="pt")
    off = enc["offset_mapping"][0].tolist()
    keep = [i for i, (a, _) in enumerate(off) if a >= len(p_o)]
    if not keep:
        return []
    out = model(enc["input_ids"].to(model.device), output_hidden_states=True)
    h_p = out.hidden_states[layer][0][keep[0]:, :].float().cpu()

    enc_s = tok(p_s + ans, return_offsets_mapping=True, return_tensors="pt")
    off_s = enc_s["offset_mapping"][0].tolist()
    keep_s = [i for i, (a, _) in enumerate(off_s) if a >= len(p_s)]
    if not keep_s:
        return []
    out_s = model(enc_s["input_ids"].to(model.device), output_hidden_states=True)
    h_m = out_s.hidden_states[layer][0][keep_s[0]:, :].float().cpu()

    spans = number_spans(ans, len(p_o))
    m = min(h_p.shape[0], h_m.shape[0])
    rows = []
    for ti in range(m):
        t = keep[0] + ti
        cs, ce = off[t][0], off[t][1]
        owner = None
        for (ns, ne, txt) in spans:
            if cs < ne and ce > ns:
                owner = txt
                break
        if owner is None or len(owner) < 2:
            continue
        rows.append((float(torch.norm(h_p[ti] - h_m[ti])), owner))
    return rows


def auc(y, s):
    n = len(y)
    pos = sum(y)
    neg = n - pos
    if pos == 0 or neg == 0:
        return float("nan")
    order = sorted(range(n), key=lambda i: s[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and s[order[j + 1]] == s[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for kk in range(i, j + 1):
            ranks[order[kk]] = avg
        i = j + 1
    sp = sum(ranks[i] for i in range(n) if y[i])
    return (sp - pos * (pos + 1) / 2.0) / (pos * neg)


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(0)
    rows = [json.loads(l) for l in
            (ROOT / args.set).read_text(encoding="utf-8").splitlines() if l.strip()]
    ex = [r for r in rows if r["type"] == "extract" and r["gold"]]
    ab = [r for r in rows if r["type"] == "absent"]
    print(f"[1/3] extract {len(ex)} 条 / absent {len(ab)} 条")

    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.float16)
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    res = {}
    for lvl in (1, 2, 3):
        ys, ds, nrep = [], [], []
        for r in rows:
            p_o = build_prompt(r["context"], r["question"])
            ans = generate(model, tok, p_o)
            if not number_spans(ans, len(p_o)):
                continue
            tgt = r["gold"] if r["type"] == "extract" else (
                NUM_RE.search(r["context"]).group() if NUM_RE.search(r["context"]) else None)
            if not tgt or tgt not in r["context"]:
                continue
            ctx2, k = make_variant(r["context"], tgt, lvl)
            p_s = build_prompt(ctx2, r["question"])
            nrep.append(k)
            for d, num in delta_only(model, tok, p_o, p_s, ans, args.layer):
                # token 级标签：与 run_eval.py 同一口径
                ys.append(1 if (r["type"] == "extract" and r["gold"] in num) else 0)
                ds.append(d)
        a = auc(ys, ds)
        gp = [d for y, d in zip(ys, ds) if y == 1]
        gn = [d for y, d in zip(ys, ds) if y == 0]
        res[lvl] = (a, statistics.mean(gp) if gp else 0,
                    statistics.mean(gn) if gn else 0, len(ys), statistics.mean(nrep))
        print(f"[2/3] v{lvl} 扰动 {statistics.mean(nrep):.1f} 个数值  "
              f"n={len(ys)} (+{sum(ys)}/-{len(ys)-sum(ys)})  "
              f"AUC={a:.4f}  Δ|pos={res[lvl][1]:.3f}  Δ|neg={res[lvl][2]:.3f}")

    print("\n=== 判定 ===")
    a1, a3 = res[1][0], res[3][0]
    print(f"      AUC 提升 v1→v3 = {a3 - a1:+.4f}")
    if a3 - a1 >= 0.08:
        verdict = "扰动强度是主因 —— 数值密度稀释了单点扰动"
        fix = "真实文档上应做多点扰动，或按数值密度归一化"
    elif a3 - a1 >= 0.03:
        verdict = "扰动强度有贡献，但不完全解释退化"
        fix = "两点都要处理：扰动强度 + 标签口径"
    else:
        verdict = "扰动强度不是主因 —— 退化来自标签体系"
        fix = "接受 Δ 只测依据性，改评测口径"
    print(f"      结论：{verdict}")
    print(f"      处置：{fix}")

    checks = [
        ("三档都跑出了读数", all(res[k][3] > 20 for k in res), "n>20"),
        ("判定已给出", True, verdict),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<20} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="扰动强度 vs 标签口径")
    ap.add_argument("--set", default="data/eval/dnt_eval_v1.jsonl")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
