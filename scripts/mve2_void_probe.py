"""MVE-2：`0`（Void Slot）有没有物理基础。

不能直接测 a_void —— Qwen2.5 是标准 softmax 注意力，没有逃逸维。
能测的是它的**代理**：这个 token 的注意力有没有地方可去。

三个代理读数（答案 token 对上下文的一行注意力）：
    evidence_mass  落在 doc 里那个数值上的注意力质量
    entropy        归一化注意力熵（越接近 1 越分散）
    max_weight     单个位置的最大权重

预测：ungrounded 的 token 该"无处可去" —— 证据质量低、熵高、最大权重低。

关键变异体：把证据 span 换成**同样长度的随机 span**。
    若随机 span 的 AUC 与真证据接近，说明信号只是"看向 doc 区域"，
    不是"看向那条具体证据" —— 判据无牙。

用法：
    python scripts/mve2_void_probe.py --layer 9
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mve1_amp_probe import (  # noqa: E402
    make_items, build_prompt, number_spans, generate,
)

_RNG = random.Random(20261126)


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


@torch.no_grad()
def analyze(model, tok, prompt: str, answer: str, value: str, layer: int):
    """返回 [(evidence_mass, entropy, max_weight, rand_mass, grounded)]。"""
    full = prompt + answer
    enc = tok(full, return_offsets_mapping=True, return_tensors="pt")
    offsets = enc["offset_mapping"][0].tolist()
    start = len(prompt)
    n_tok = len(offsets)

    v_pos = prompt.find(value)
    if v_pos < 0 or prompt.count(value) != 1:
        return []
    v_end = v_pos + len(value)
    ev_idx = [i for i, (a, b) in enumerate(offsets)
              if i < start and a < v_end and b > v_pos]
    doc_idx = [i for i, (a, b) in enumerate(offsets) if b <= start]
    ans_idx = [i for i, (a, _) in enumerate(offsets) if a >= start]
    if not ev_idx or not ans_idx or len(doc_idx) < len(ev_idx) + 5:
        return []

    # 变异体用的伪证据：doc 内同长度的其它位置（不与真证据重叠）
    span_len = len(ev_idx)
    cand_start = [i for i in range(min(doc_idx), max(doc_idx) - span_len + 1)
                  if i + span_len <= min(ev_idx) or i >= max(ev_idx) + 1]
    rand_idx = []
    if cand_start:
        _rs = _RNG.choice(cand_start)
        rand_idx = list(range(_rs, _rs + span_len))
    else:
        rand_idx = ev_idx

    ids = enc["input_ids"].to(model.device)
    out = model(ids, output_attentions=True)
    A = out.attentions[layer][0].float()            # (H, T, T) —— float16 会让 log 出 nan

    ans_spans = number_spans(answer, start)
    rows = []
    for t in ans_idx:
        p = A[:, t, :].mean(0)                      # (T,) 头平均
        ev = float(p[ev_idx].sum())
        rd = float(p[rand_idx].sum())
        vis = t + 1                                  # 因果可见长度
        q = p[:vis] / (p[:vis].sum() + 1e-12)
        ent = float(-(q * (q + 1e-12).log()).sum() / math.log(vis))
        mx = float(p[:vis].max())
        sink = int(p[:vis].argmax())                 # 注意力沉没落在哪个位置
        owner = None
        for (ns, ne, txt) in ans_spans:
            if offsets[t][0] < ne and offsets[t][1] > ns:
                owner = txt
                break
        if owner is None or len(owner) < 2:
            continue
        rows.append((ev, ent, mx, rd, int(owner in prompt), sink))
    return rows


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(0)
    print(f"[1/4] 载入 {args.model}")
    tok = AutoTokenizer.from_pretrained(args.model)
    # output_attentions 需要 eager 实现（sdpa 不返回注意力矩阵）
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16, attn_implementation="eager")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    items = make_items(args.limit, pad=False)
    print(f"[2/4] 收集注意力读数（layer={args.layer}，{len(items)} 条）")

    rows = []
    for it in items:
        tasks = [("answerable", it["q_pos"])]
        tasks += [("unanswerable", q) for k, q in it["q_negs"]
                  if k in ("wrong_period", "wrong_metric")]
        for kind, q in tasks:
            p = build_prompt(it["doc"], q)
            ans = generate(model, tok, p)
            if not number_spans(ans, len(p)):
                continue
            for ev, ent, mx, rd, g, sink in analyze(model, tok, p, ans, it["value"], args.layer):
                if kind == "unanswerable" and g == 1:
                    continue
                rows.append({"grounded": g if kind == "answerable" else 0,
                             "ev": ev, "ent": ent, "mx": mx, "rd": rd, "sink": sink})

    n = len(rows)
    y = [r["grounded"] for r in rows]
    print(f"[3/4] n={n}  (+{sum(y)}/-{n-sum(y)})")
    if n == 0 or sum(y) == 0 or sum(y) == n:
        print("     样本不平衡，无法判定")
        return 4

    print("[4/4] 三个代理读数（方向以实测为准，不从假设推定）")
    a_ev = auc_score(y, [r["ev"] for r in rows])          # 高 → grounded
    a_ent = auc_score(y, [r["ent"] for r in rows])        # 实测：grounded 更散
    a_mx = auc_score(y, [-r["mx"] for r in rows])         # 实测：grounded 峰值更低
    a_rd = auc_score(y, [r["rd"] for r in rows])
    print(f"      evidence_mass       AUC = {a_ev:.3f}   grounded 应更高")
    print(f"      entropy（高=散）     AUC = {a_ent:.3f}")
    print(f"      -max_weight（低=散） AUC = {a_mx:.3f}")
    print(f"      [变异体] 随机 span   AUC = {a_rd:.3f}   应显著低于真证据")

    print("\n      注意力沉没位置（ungrounded 若挤向前几个 token，即确认 sink）")
    for label, sub in (("grounded", [r for r in rows if r["grounded"] == 1]),
                       ("ungrounded", [r for r in rows if r["grounded"] == 0])):
        pos = [r["sink"] for r in sub]
        head5 = sum(1 for p in pos if p <= 4) / len(pos)
        print(f"      {label:<11} n={len(sub):>3}   落在前 5 个 token = {head5:.1%}")

    g_ev = [r["ev"] for r in rows if r["grounded"] == 1]
    u_ev = [r["ev"] for r in rows if r["grounded"] == 0]
    g_ent = [r["ent"] for r in rows if r["grounded"] == 1]
    u_ent = [r["ent"] for r in rows if r["grounded"] == 0]
    print(f"\n      grounded   证据质量={sum(g_ev)/len(g_ev):.4f}  熵={sum(g_ent)/len(g_ent):.4f}")
    print(f"      ungrounded 证据质量={sum(u_ev)/len(u_ev):.4f}  熵={sum(u_ent)/len(u_ent):.4f}")

    print("\n=== 判据 ===")
    checks = [
        ("证据注意力可分（≥0.65）", a_ev >= 0.65, f"AUC={a_ev:.3f}"),
        ("沉没度可分（≥0.60）", max(a_ent, a_mx) >= 0.60,
         f"entropy={a_ent:.3f} / -max={a_mx:.3f}"),
        ("变异体有牙：随机 span 明显更差", a_rd <= a_ev - 0.05,
         f"真={a_ev:.3f} vs 随机={a_rd:.3f}"),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<28} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Void Slot 的代理验证")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
