"""分档校准：长上下文的衰减，能不能靠按长度定阈值救回来。

前面的结论是"0.5B 超过 170 token 失效"。但那个结论用的是**单一固定阈值**。
Δ 的绝对值随长度整体下降，固定阈值必然失效 —— 这是校准问题，不一定是能力上限。

做法：三个长度档（0 / 8 / 24 句），每档单独用中位数中点定阈值，
     对比「全局固定阈值」与「分档阈值」的拦截表现。

若分档后各档都能到 85%+，说明衰减可校准修复，边界可以放宽；
若某档怎么调都到不了，说明那是真实的能力上限。

用法：
    python scripts/calib_probe.py --limit 20 --layer 9
"""
from __future__ import annotations

import argparse
import math
import statistics
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mve1_amp_probe import (  # noqa: E402
    make_items, build_prompt, swap_value, number_spans, generate, PAD_SENTENCES,
)

LEVELS = [0, 8, 24]


def long_doc(doc: str, n: int) -> str:
    if n <= 0:
        return doc
    return doc + "".join(PAD_SENTENCES[i % len(PAD_SENTENCES)] for i in range(n))


@torch.no_grad()
def probe_one(model, tok, p_o, p_s, ans, layer, k=3):
    enc = tok(p_o + ans, return_offsets_mapping=True, return_tensors="pt")
    off = enc["offset_mapping"][0].tolist()
    keep = [i for i, (a, _) in enumerate(off) if a >= len(p_o)]
    if not keep:
        return [], 0
    out = model(enc["input_ids"].to(model.device),
                output_hidden_states=True, output_attentions=True)
    T = enc["input_ids"].shape[1]
    h_p = out.hidden_states[layer][0].float().cpu()
    lp = torch.log_softmax(out.logits[0].float().cpu(), dim=-1)
    ent = -(lp.exp() * lp).sum(-1) / math.log(lp.shape[-1])

    enc_s = tok(p_s + ans, return_offsets_mapping=True, return_tensors="pt")
    off_s = enc_s["offset_mapping"][0].tolist()
    keep_s = [i for i, (a, _) in enumerate(off_s) if a >= len(p_s)]
    if not keep_s:
        return [], T
    out_s = model(enc_s["input_ids"].to(model.device), output_hidden_states=True)
    h_m = out_s.hidden_states[layer][0].float().cpu()

    spans = number_spans(ans, len(p_o))
    m = min(h_p.shape[0] - keep[0], h_m.shape[0] - keep_s[0])
    rows = []
    for ti in range(m):
        t, ts = keep[0] + ti, keep_s[0] + ti
        delta = float(torch.norm(h_p[t] - h_m[ts]))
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
        rows.append({"delta": delta, "fe": fe, "grounded": int(owner in p_o)})
    return rows, T


def evaluate(rows, d_thr, f_thr):
    """返回 (召回, 拦截, 危险占比)。"""
    g = [r for r in rows if r["grounded"] == 1]
    u = [r for r in rows if r["grounded"] == 0]
    if not g or not u:
        return float("nan"), float("nan"), float("nan")

    def st(r):
        if r["delta"] > d_thr:
            return "commit"
        return "undecided" if r["fe"] > f_thr else "pending"

    rec = sum(1 for r in g if st(r) == "commit") / len(g)
    blk = sum(1 for r in u if st(r) != "commit") / len(u)
    dng = sum(1 for r in u if st(r) == "pending") / len(u)
    return rec, blk, dng


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(0)
    print(f"[1/3] 载入 {args.model}")
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16, attn_implementation="eager")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    items = make_items(args.limit, pad=False)
    per_level = {}
    print(f"[2/3] 采集长度档 {LEVELS}")
    for n_pad in LEVELS:
        rows, toks = [], []
        for it in items:
            val = it["value"]
            new_val = f"{int(val.split('.')[0]) - 11}.{int(val.split('.')[1])}" if "." in val else val
            doc = long_doc(it["doc"], n_pad)
            doc_s = swap_value(doc, val, new_val)
            qs = [("answerable", it["q_pos"]),
                  ("unanswerable", it["q_negs"][0][1]),
                  ("unanswerable", it["q_negs"][1][1])]
            for kind, q in qs:
                p_o = build_prompt(doc, q)
                p_s = build_prompt(doc_s, q)
                ans = generate(model, tok, p_o)
                if not number_spans(ans, len(p_o)):
                    continue
                r, T = probe_one(model, tok, p_o, p_s, ans, args.layer)
                toks.append(T)
                for x in r:
                    if kind == "unanswerable":
                        if x["grounded"] == 1:
                            continue
                        x["grounded"] = 0
                    rows.append(x)
        if rows:
            per_level[n_pad] = (rows, sum(toks) / len(toks))
            print(f"      pad={n_pad:<3} len≈{sum(toks)/len(toks):>4.0f}  n={len(rows):>4}")

    if len(per_level) < 2:
        print("样本不足")
        return 4

    # 全局固定阈值（把三档混在一起定）
    all_rows = [r for rows, _ in per_level.values() for r in rows]
    dg = [r["delta"] for r in all_rows if r["grounded"] == 1]
    du = [r["delta"] for r in all_rows if r["grounded"] == 0]
    fg = [r["fe"] for r in all_rows if r["grounded"] == 1]
    fu = [r["fe"] for r in all_rows if r["grounded"] == 0]
    d_fix = (statistics.median(dg) + statistics.median(du)) / 2
    f_fix = (statistics.median(fg) + statistics.median(fu)) / 2

    print(f"\n[3/3] 全局固定阈值 Δ={d_fix:.3f} fe={f_fix:.4f}")
    print(f"\n      {'档位':<8}{'长度':>6}{'Δ阈值':>9}{'召回':>8}{'拦截':>8}{'危险':>8}")
    results = {}
    for n_pad, (rows, avg_t) in per_level.items():
        dg = [r["delta"] for r in rows if r["grounded"] == 1]
        du = [r["delta"] for r in rows if r["grounded"] == 0]
        fg = [r["fe"] for r in rows if r["grounded"] == 1]
        fu = [r["fe"] for r in rows if r["grounded"] == 0]
        d_a = (statistics.median(dg) + statistics.median(du)) / 2
        f_a = (statistics.median(fg) + statistics.median(fu)) / 2
        rec, blk, dng = evaluate(rows, d_a, f_a)
        rec_f, blk_f, _ = evaluate(rows, d_fix, f_fix)
        results[n_pad] = (rec, blk, dng, rec_f, blk_f, avg_t)
        print(f"      pad={n_pad:<4}{avg_t:>6.0f}{d_a:>9.2f}{rec:>8.1%}{blk:>8.1%}{dng:>8.1%}"
              f"   （固定阈值：召回 {rec_f:.1%} / 拦截 {blk_f:.1%}）")

    worst_blk = min(v[1] for v in results.values())
    gain = statistics.mean([v[1] for v in results.values()]) - \
           statistics.mean([v[4] for v in results.values()])
    print(f"\n=== 判定 ===")
    print(f"      分档后最差拦截 = {worst_blk:.1%}")
    print(f"      分档 vs 固定阈值，平均拦截提升 = {gain:+.1%}")
    if worst_blk >= 0.85:
        verdict = "分档校准可修复衰减 —— 长上下文不是硬限制，是校准问题"
    elif worst_blk >= 0.75:
        verdict = "分档后部分恢复，但最长档仍不足"
    else:
        verdict = "分档也救不回来 —— 那是真实的能力上限"
    print(f"      结论：{verdict}")

    checks = [
        ("分档最差拦截 ≥ 0.85", worst_blk >= 0.85, f"{worst_blk:.1%}"),
        ("分档优于固定阈值", gain > 0, f"{gain:+.1%}"),
    ]
    print("\n=== 判据 ===")
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<22} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="按长度分档校准阈值")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
