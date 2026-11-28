"""长上下文下的稳定性：a_void 会不会崩。

刚把 a_void 定成默认读数（因为单路径、成本一半），就得先测它在什么条件下会坏。
预测：上下文变长后，注意力峰值被 sink 或检索头占据，1−max_weight 可能失真。

做法：保持证据句不变，在其后插入 N 句无关描述，N = 0/4/8/16/24。
    每个长度各算一次 AUC，看衰减曲线。

判据：
    最长档 AUC 下降 ≤ 0.10  → 稳定，可作默认
    下降 > 0.15             → 长上下文下不可用，必须回退到 Δ

用法：
    python scripts/longctx_probe.py --limit 20
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mve1_amp_probe import (  # noqa: E402
    make_items, build_prompt, swap_value, number_spans, generate, PAD_SENTENCES,
)

LEVELS = [0, 4, 8, 16, 24]


def auc_score(y, s) -> float:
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
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    s_pos = sum(ranks[i] for i in range(n) if y[i])
    return (s_pos - pos * (pos + 1) / 2.0) / (pos * neg)


def build_long_doc(doc: str, n_pad: int) -> str:
    if n_pad <= 0:
        return doc
    return doc + "".join(PAD_SENTENCES[i % len(PAD_SENTENCES)] for i in range(n_pad))


@torch.no_grad()
def one(model, tok, p_o, p_s, ans, layer):
    enc_o = tok(p_o + ans, return_offsets_mapping=True, return_tensors="pt")
    off_o = enc_o["offset_mapping"][0].tolist()
    keep_o = [i for i, (a, _) in enumerate(off_o) if a >= len(p_o)]
    if not keep_o:
        return [], 0
    out = model(enc_o["input_ids"].to(model.device),
                output_hidden_states=True, output_attentions=True)
    T = enc_o["input_ids"].shape[1]
    h_p = out.hidden_states[layer][0, keep_o[0]:, :].float().cpu()
    A = out.attentions[layer][0].float().cpu()

    enc_s = tok(p_s + ans, return_offsets_mapping=True, return_tensors="pt")
    off_s = enc_s["offset_mapping"][0].tolist()
    keep_s = [i for i, (a, _) in enumerate(off_s) if a >= len(p_s)]
    if not keep_s:
        return [], T
    out_s = model(enc_s["input_ids"].to(model.device), output_hidden_states=True)
    h_m = out_s.hidden_states[layer][0, keep_s[0]:, :].float().cpu()

    m = min(h_p.shape[0], h_m.shape[0])
    spans = number_spans(ans, len(p_o))
    rows = []
    for ti in range(m):
        t = keep_o[0] + ti
        p = A[:, t, :].mean(0)[:t + 1]
        av = 1.0 - float(p.max())
        dl = float(torch.norm(h_p[ti] - h_m[ti]))
        cs, ce = off_o[t][0], off_o[t][1]
        owner = None
        for (ns, ne, txt) in spans:
            if cs < ne and ce > ns:
                owner = txt
                break
        if owner is None or len(owner) < 2:
            continue
        rows.append((av, dl, int(owner in p_o)))
    return rows, T


@torch.no_grad()
def one_delta(model, tok, p_o, p_s, ans, layer):
    """只算 Δ，不需要注意力矩阵 —— 用默认 sdpa，避免 1.5B 在 eager+fp16 下退化。"""
    enc_o = tok(p_o + ans, return_offsets_mapping=True, return_tensors="pt")
    off_o = enc_o["offset_mapping"][0].tolist()
    keep_o = [i for i, (a, _) in enumerate(off_o) if a >= len(p_o)]
    if not keep_o:
        return [], 0
    out = model(enc_o["input_ids"].to(model.device), output_hidden_states=True)
    T = enc_o["input_ids"].shape[1]
    h_p = out.hidden_states[layer][0, keep_o[0]:, :].float().cpu()

    enc_s = tok(p_s + ans, return_offsets_mapping=True, return_tensors="pt")
    off_s = enc_s["offset_mapping"][0].tolist()
    keep_s = [i for i, (a, _) in enumerate(off_s) if a >= len(p_s)]
    if not keep_s:
        return [], T
    out_s = model(enc_s["input_ids"].to(model.device), output_hidden_states=True)
    h_m = out_s.hidden_states[layer][0, keep_s[0]:, :].float().cpu()

    m = min(h_p.shape[0], h_m.shape[0])
    spans = number_spans(ans, len(p_o))
    rows = []
    for ti in range(m):
        t = keep_o[0] + ti
        dl = float(torch.norm(h_p[ti] - h_m[ti]))
        cs, ce = off_o[t][0], off_o[t][1]
        owner = None
        for (ns, ne, txt) in spans:
            if cs < ne and ce > ns:
                owner = txt
                break
        if owner is None or len(owner) < 2:
            continue
        rows.append((float("nan"), dl, int(owner in p_o)))
    return rows, T


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(0)
    print(f"[1/3] 载入 {args.model}  (delta_only={args.delta_only})")
    tok = AutoTokenizer.from_pretrained(args.model)
    kw = {} if args.delta_only else {"attn_implementation": "eager"}
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.float16, **kw)
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    items = make_items(args.limit, pad=False)
    print(f"[2/3] 扫描上下文长度：{LEVELS} 句插入")

    table = []
    for n_pad in LEVELS:
        rows, toks = [], []
        for it in items:
            val = it["value"]
            new_val = f"{int(val.split('.')[0]) - 11}.{int(val.split('.')[1])}" if "." in val else val
            doc = build_long_doc(it["doc"], n_pad)
            doc_s = swap_value(doc, val, new_val)
            qs = [("answerable", it["q_pos"]),
                  ("unanswerable", it["q_negs"][0][1])]
            for kind, q in qs:
                p_o = build_prompt(doc, q)
                p_s = build_prompt(doc_s, q)
                ans = generate(model, tok, p_o)
                if not number_spans(ans, len(p_o)):
                    continue
                if args.delta_only:
                    r, T = one_delta(model, tok, p_o, p_s, ans, args.layer)
                else:
                    r, T = one(model, tok, p_o, p_s, ans, args.layer)
                toks.append(T)
                for av, dl, g in r:
                    rows.append((g if kind == "answerable" else 0, av, dl))
        if not rows:
            print(f"      pad={n_pad}: 无样本")
            continue
        y = [r[0] for r in rows]
        a_v = auc_score(y, [r[1] for r in rows]) if not args.delta_only else float("nan")
        a_d = auc_score(y, [r[2] for r in rows])
        avg_t = sum(toks) / len(toks) if toks else 0
        n_pos = sum(y)
        d_pos = sum(r[2] for r in rows if r[0] == 1) / max(n_pos, 1)
        d_neg = sum(r[2] for r in rows if r[0] == 0) / max(len(rows) - n_pos, 1)
        table.append((n_pad, avg_t, len(rows), a_v, a_d))
        av_s = "  ---  " if a_v != a_v else f"{a_v:.3f}"
        print(f"      pad={n_pad:<3} len≈{avg_t:>4.0f} n={len(rows):>4} "
              f"(+{n_pos}/-{len(rows)-n_pos})  AUC(av)={av_s}  AUC(Δ)={a_d:.3f}  "
              f"Δ|pos={d_pos:.2f} Δ|neg={d_neg:.2f}")

    if len(table) < 2:
        print("样本不足，无法判断衰减")
        return 4

    base_v = table[0][3]
    last_v = table[-1][3]
    drop_v = base_v - last_v
    base_d = table[0][4]
    drop_d = base_d - table[-1][4]

    print("\n=== 判定 ===")
    print(f"      a_void: {base_v:.3f} → {last_v:.3f}   衰减 {drop_v:+.3f}")
    print(f"      Δ     : {base_d:.3f} → {table[-1][4]:.3f}   衰减 {drop_d:+.3f}")

    if args.delta_only:
        if drop_d <= 0.10:
            verdict = "Δ 在长上下文下稳定"
        elif drop_d <= 0.15:
            verdict = "Δ 轻微衰减"
        else:
            verdict = "Δ 在长上下文下不可用（结构性问题，与模型规模无关）"
        checks = [
            ("Δ 衰减 ≤ 0.15", drop_d <= 0.15, f"{drop_d:+.3f}"),
            ("最长档仍有判别力（≥0.70）", table[-1][4] >= 0.70, f"{table[-1][4]:.3f}"),
        ]
    else:
        if drop_v <= 0.10:
            verdict = "a_void 在长上下文下稳定，可作默认读数"
        elif drop_v <= 0.15:
            verdict = "a_void 轻微衰减，长上下文建议与 Δ 联合"
        else:
            verdict = "a_void 在长上下文下不可用，必须回退到 Δ"
        checks = [
            ("a_void 衰减 ≤ 0.15", drop_v <= 0.15, f"{drop_v:+.3f}"),
            ("最长档仍有判别力（≥0.70）", last_v >= 0.70, f"{last_v:.3f}"),
        ]
    print(f"      结论：{verdict}")
    print("\n=== 判据 ===")
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<26} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="a_void 的长上下文稳定性")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--delta-only", action="store_true",
                    help="只算 Δ（用 sdpa）。1.5B 在 eager+fp16 下会输出乱码，需要这个开关")
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
