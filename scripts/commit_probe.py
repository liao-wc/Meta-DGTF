"""`1`（Commit Head）：承诺时机是不是一个独立维度。

问题：`commit` 要判断"这个位置该不该定稿"。它和 grounded 是同一个量吗？

做法：同一次前向里取三个量
    Δ            接地（阳/阴表征差）
    future_entropy 未来 k 步的输出熵（"接下来还会不会改"）
    digit_pos     在数字 span 内的相对位置（首 token 最不确定，尾 token 最确定）

判据分两层：
    ① future_entropy 单独能不能预测 grounded
       —— 如果能，它可能只是 grounded 的另一个说法
    ② 控制 grounded 后，future_entropy 还剩多少独立方差
       —— 组内 ρ 低 ⇒ 是独立维度，Phase II 有存在价值

若 ① 低而 ② 也低，说明：本实验范式**测不出** `1`，需要另一套任务
（例如"同一答案内，前几个 token 该 pending、后几个该 commit"）。

用法：
    python scripts/commit_probe.py --limit 40 --layer 9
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
    make_items, build_prompt, swap_value, number_spans, generate,
)


def _rank(x):
    n = len(x)
    order = sorted(range(n), key=lambda i: x[i])
    r = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and x[order[j + 1]] == x[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(a, b) -> float:
    if len(a) < 3:
        return float("nan")
    ra, rb = _rank(list(a)), _rank(list(b))
    n = len(ra)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((ra[i] - ma) * (rb[i] - mb) for i in range(n))
    da = sum((v - ma) ** 2 for v in ra) ** 0.5
    db = sum((v - mb) ** 2 for v in rb) ** 0.5
    return num / (da * db) if da and db else 0.0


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


def zscore(v):
    m = statistics.mean(v)
    s = statistics.pstdev(v) or 1e-9
    return [(x - m) / s for x in v]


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
    logits = out.logits[0].float().cpu()

    # 归一化熵（除以 log V），float32 计算避免 fp16 下溢
    lp = torch.log_softmax(logits, dim=-1)
    ent = -(lp.exp() * lp).sum(-1) / math.log(logits.shape[-1])   # (T,)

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
        t = keep[0] + ti
        ts = keep_s[0] + ti
        delta = float(torch.norm(h_p[t] - h_m[ts]))
        p = A[:, t, :].mean(0)[:t + 1]
        a_void = 1.0 - float(p.max())
        # 未来 k 步的平均熵：接下来还会不会改
        nxt = ent[t + 1: min(t + 1 + k, T)]
        fe = float(nxt.mean()) if nxt.numel() else float("nan")
        cs, ce = off[t][0], off[t][1]
        owner, relpos = None, 0.0
        for (ns, ne, txt) in spans:
            if cs < ne and ce > ns:
                owner = txt
                relpos = (cs - ns) / max(ne - ns, 1)
                break
        if owner is None or len(owner) < 2 or fe != fe:
            continue
        rows.append({"delta": delta, "a_void": a_void, "fe": fe,
                     "relpos": relpos, "grounded": int(owner in p_o)})
    return rows


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(0)
    print(f"[1/4] 载入 {args.model}")
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16, attn_implementation="eager")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    items = make_items(args.limit, pad=False)
    print(f"[2/4] 采集（layer={args.layer}, k={args.k}）")
    rows = []
    for it in items:
        val = it["value"]
        new_val = f"{int(val.split('.')[0]) - 11}.{int(val.split('.')[1])}" if "." in val else val
        doc_s = swap_value(it["doc"], val, new_val)
        qs = [("answerable", it["q_pos"]),
              ("unanswerable", it["q_negs"][0][1]),
              ("unanswerable", it["q_negs"][1][1])]
        for kind, q in qs:
            p_o = build_prompt(it["doc"], q)
            p_s = build_prompt(doc_s, q)
            ans = generate(model, tok, p_o)
            if not number_spans(ans, len(p_o)):
                continue
            for r in probe_one(model, tok, p_o, p_s, ans, args.layer, args.k):
                if kind == "unanswerable":
                    if r["grounded"] == 1:
                        continue
                    r["grounded"] = 0
                rows.append(r)

    n = len(rows)
    y = [r["grounded"] for r in rows]
    print(f"[3/4] n={n}  (+{sum(y)}/-{n-sum(y)})")
    if n < 40 or sum(y) < 8 or sum(y) > n - 8:
        print("     样本不足或严重不平衡")
        return 4

    d = [r["delta"] for r in rows]
    fe = [r["fe"] for r in rows]
    rp = [r["relpos"] for r in rows]
    g = [i for i in range(n) if y[i] == 1]
    u = [i for i in range(n) if y[i] == 0]

    a_d = auc_score(y, d)
    a_fe = auc_score(y, [-v for v in fe])      # 熵低 → 更可能 grounded
    a_rp = auc_score(y, [-v for v in rp])
    print("[4/4] 三个量")
    print(f"      AUC(Δ)              = {a_d:.4f}")
    print(f"      AUC(-future_entropy)= {a_fe:.4f}")
    print(f"      AUC(-relpos)        = {a_rp:.4f}   （数字 span 内越靠后越确定）")

    rho_all = spearman(d, fe)
    rho_g = spearman([d[i] for i in g], [fe[i] for i in g])
    rho_u = spearman([d[i] for i in u], [fe[i] for i in u])
    print(f"\n      ρ(Δ, fe) 总体       = {rho_all:+.3f}")
    print(f"      ρ | grounded        = {rho_g:+.3f}")
    print(f"      ρ | ungrounded      = {rho_u:+.3f}")

    zd, zf = zscore(d), zscore([-v for v in fe])
    a_j = auc_score(y, [zd[i] + zf[i] for i in range(n)])
    print(f"\n      AUC(Δ + fe 等权)    = {a_j:.4f}   增益 {a_j - a_d:+.4f}")

    within = min(abs(rho_g), abs(rho_u))
    print("\n=== 判定 ===")
    if a_fe < 0.60:
        verdict = "future_entropy 单独无判别力 —— 本范式测不出 `1`，需要换任务"
        arch = "暂不保留 Phase II；等专门任务再验"
    elif within >= 0.50:
        verdict = "与接地高度同源 —— 承诺时机不是独立维度"
        arch = "合并到 Phase III，不单设原语"
    elif a_j - a_d >= 0.02:
        verdict = "正交且互补 —— Phase II 有独立价值"
        arch = "Phase II 独立保留"
    else:
        verdict = "正交但本任务无增益 —— 独立维度，只是当前任务用不上"
        arch = "保留接口，不做实现"
    print(f"      组内最小 |ρ| = {within:.3f}")
    print(f"      结论：{verdict}")
    print(f"      对架构：{arch}")

    checks = [
        ("Δ 基线有效", a_d >= 0.85, f"{a_d:.3f}"),
        ("判定已给出", True, verdict),
        ("样本未失衡", 0.15 < sum(y) / n < 0.85, f"pos={sum(y)/n:.1%}"),
    ]
    print("\n=== 判据 ===")
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<16} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Commit Head 的独立性检验")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--k", type=int, default=3)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
