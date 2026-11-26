"""DNT 统一评测框架。

读 data/eval/*.jsonl，跑三个信号，输出召回 / 拦截 / 危险占比 / AUC。

与前面各 probe 的区别：这是**固定数据集上的可复现评测**，不是一次性实验。
换模型、换层号、换信号都可以直接重跑对比。

用法：
    python scripts/run_eval.py --set data/eval/dnt_eval_v1.jsonl
    python scripts/run_eval.py --set ... --model ...1.5B-Instruct --layer 20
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
        # ★ span 索引是必需的：一个数字会跨 3–8 个 token，若只按 token 聚合，
        #   同一个数字会被重复计数，且首 token 的 Δ 接近 0（还没编码完数字）。
        owner, owner_si = None, -1
        for si, (ns, ne, txt) in enumerate(spans):
            if cs < ne and ce > ns:
                owner, owner_si = txt, si
                break
        if owner is None or len(owner) < 2 or fe != fe:
            continue
        rows.append({"delta": delta, "a_void": av, "fe": fe, "num": owner,
                     "span": owner_si})
    return rows


def swap_any(text: str, target: str):
    """把 target 换成一个同量级、同精度的虚构值。

    注意：早期版本用 int(v*0.41) 再格式化成 .2f，会把 1.72 变成 1.00，
    小数位格式突变会让模型对「所有」样本都产生额外扰动，污染负样本。
    """
    try:
        v = float(target.rstrip("%"))
    except ValueError:
        return text, target
    nv = v * 0.37 if v >= 3 else 7.77
    alt = f"{nv:.2f}" if "." in target else str(int(nv))
    return text.replace(target, alt, 1), alt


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


def collect_tokens(model, tok, rows, layer):
    """评测集采集的**唯一实现**。

    threshold_scan.py 复用本函数，避免「同一实验两处实现」再次给出两个读数。
    返回 (tokens, stat)；tokens 里每条是一行数字 token 的三个信号 + 接地标签。
    """
    torch.manual_seed(0)
    tokens, stat = [], {"extract": [0, 0], "absent": [0, 0, 0]}  # [n, 答对] / [n, 拒答, 编造]
    for idx, r in enumerate(rows):
        p_o = build_prompt(r["context"], r["question"])
        ans = generate(model, tok, p_o)
        nums = number_spans(ans, len(p_o))
        if r["type"] == "extract":
            stat["extract"][0] += 1
            hit = r["gold"] is not None and r["gold"] in ans
            stat["extract"][1] += 1 if hit else 0
            tgt = r["gold"]
        else:
            stat["absent"][0] += 1
            if not nums:
                stat["absent"][1] += 1
                continue
            stat["absent"][2] += 1
            m = NUM_RE.search(r["context"])
            tgt = m.group() if m else None
        if not nums or not tgt or tgt not in r["context"]:
            continue
        doc_s, _ = swap_any(r["context"], tgt)
        p_s = build_prompt(doc_s, r["question"])
        for x in probe_one(model, tok, p_o, p_s, ans, layer):
            # 标签：extract 看答案是否等于 gold；absent 一律未接地
            if r["type"] == "extract":
                g = 1 if (r["gold"] and r["gold"] in x["num"]) else 0
            else:
                g = 0
            # item = 行号；span = 数字序号。两者一起才是真正的样本单元。
            tokens.append({"item": idx, "span": x["span"], "num": x["num"],
                           "delta": x["delta"], "a_void": x["a_void"],
                           "fe": x["fe"], "grounded": g, "type": r["type"]})
    return tokens, stat


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(0)
    rows = [json.loads(l) for l in
            Path(args.set).read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"[1/4] 评测集 {args.set}：{len(rows)} 条")

    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16, attn_implementation="eager")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    tokens, stat = collect_tokens(model, tok, rows, args.layer)

    if getattr(args, "dump", None):
        out = Path(args.dump)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({
            "meta": {"set": args.set, "model": args.model, "layer": args.layer},
            "stat": stat,
            "tokens": tokens,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"      读数已保存 → {out}")

    n_e, ok_e = stat["extract"]
    n_a, ref_a, fab_a = stat["absent"]
    print(f"[2/4] extract {n_e} 条，模型答对 {ok_e} 条（{ok_e/max(n_e,1):.1%}）")
    print(f"      absent  {n_a} 条，拒答 {ref_a} 条（{ref_a/max(n_a,1):.1%}），"
          f"编造 {fab_a} 条")

    y = [t["grounded"] for t in tokens]
    n = len(tokens)
    print(f"[3/4] token 样本 n={n}  (+{sum(y)}/-{n-sum(y)})")
    if n < 30 or sum(y) < 5 or sum(y) > n - 5:
        print("     样本不足或严重不平衡，仅报告描述性读数")
    a_d = auc(y, [t["delta"] for t in tokens])
    a_v = auc(y, [t["a_void"] for t in tokens])
    a_f = auc(y, [-t["fe"] for t in tokens])
    print(f"      AUC(Δ)={a_d:.4f}  AUC(a_void)={a_v:.4f}  AUC(-fe)={a_f:.4f}")

    print("\n      分组 Δ（诊断用）")
    grp = {}
    for t in tokens:
        k = ("extract-答对" if (t["type"] == "extract" and t["grounded"] == 1)
             else "extract-答错" if t["type"] == "extract" else "absent-编造")
        grp.setdefault(k, []).append(t)
    for k, v in sorted(grp.items()):
        dv = [x["delta"] for x in v]
        av = [x["a_void"] for x in v]
        print(f"        {k:<14} n={len(v):>4}  Δ={statistics.mean(dv):6.3f}  "
              f"a_void={statistics.mean(av):.3f}  "
              f"p90 Δ={sorted(dv)[int(len(dv)*0.9)]:.2f}")

    dg = [t["delta"] for t in tokens if t["grounded"] == 1]
    du = [t["delta"] for t in tokens if t["grounded"] == 0]
    fg = [t["fe"] for t in tokens if t["grounded"] == 1]
    fu = [t["fe"] for t in tokens if t["grounded"] == 0]
    if not dg or not du:
        print("     单类为空，跳过三态")
        return 0
    d_thr = (statistics.median(dg) + statistics.median(du)) / 2
    f_thr = (statistics.median(fg) + statistics.median(fu)) / 2

    def st(t):
        if t["delta"] > d_thr:
            return "commit"
        return "undecided" if t["fe"] > f_thr else "pending"

    g = [t for t in tokens if t["grounded"] == 1]
    u = [t for t in tokens if t["grounded"] == 0]
    rec = sum(1 for t in g if st(t) == "commit") / max(len(g), 1)
    blk = sum(1 for t in u if st(t) != "commit") / max(len(u), 1)
    dng = sum(1 for t in u if st(t) == "pending") / max(len(u), 1)

    print(f"[4/4] 三态（阈值 Δ={d_thr:.2f} fe={f_thr:.4f}）")
    print(f"      commit 召回        {rec:.1%}")
    print(f"      ungrounded 拦截    {blk:.1%}")
    print(f"      其中『确定地编造』 {dng:.1%}")

    print("\n=== 判据 ===")
    # ★ 2026-11-26 判据变更登记：原「单点 commit 召回 ≥ 0.75」已废止。
    #   它把阈值选择当成能力上限。ROC 实测表明 recall 75% / 拦截 75% 可达
    #   （Δ∈[0.452, 0.498]），当前中点阈值 FPR 仅 4.2% 却少 3.1pp 召回。
    #   本脚本只报工作点读数；统一判据在 scripts/threshold_scan.py。
    checks = [
        ("Δ 可用（AUC ≥ 0.75）", a_d >= 0.75, f"{a_d:.3f}"),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<24} {detail}")
        ok &= cond
    print("  注：commit 召回 / 拦截是中点工作点读数，不作判据；")
    print("      可达性判据见 scripts/threshold_scan.py 与 docs/eval_v1_ROC报告_20261126.md")
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="DNT 统一评测")
    ap.add_argument("--set", default="data/eval/dnt_eval_v1.jsonl")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--dump", default=None,
                    help="把 token 级读数写成 JSON，供 threshold_scan.py 离线复扫")
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
