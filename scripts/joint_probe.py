"""联合分析：`0`（a_void 代理）与 `&`（Δ）是不是同一个机制。

为什么不能只看总体相关：
    两者都能预测 grounded，所以总体 ρ 高可能只是"共同受标签驱动"，
    不代表底层是同一个量。必须做偏相关：

        总体 ρ(Δ, a_void)         高 → 可能同源
        组内 ρ（grounded 内）      高 → 真同源（控制标签后仍相关）
        组内 ρ（ungrounded 内）    高 → 真同源
        组内 ρ 接近 0               → 只是共同受标签驱动，两个独立信号

    判定：
        总体高 + 组内高  → 冗余，DNT 保留一个原语即可
        总体高 + 组内低  → 两个独立信号，Phase I / Phase III 各吃各的
        联合 AUC 显著高于单特征 → 互补（即使相关不为 0）

用法：
    python scripts/joint_probe.py --layer 9 --limit 40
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
def probe_one(model, tok, p_o: str, p_s: str, ans: str, layer: int):
    """一次取齐：Δ（阳/阴表征差）与 a_void 代理（阳路径注意力峰值）。"""
    enc_o = tok(p_o + ans, return_offsets_mapping=True, return_tensors="pt")
    off_o = enc_o["offset_mapping"][0].tolist()
    keep_o = [i for i, (a, _) in enumerate(off_o) if a >= len(p_o)]
    if not keep_o:
        return []

    out_o = model(enc_o["input_ids"].to(model.device),
                  output_hidden_states=True, output_attentions=True)
    h_p = out_o.hidden_states[layer][0, keep_o[0]:, :].float().cpu()
    A = out_o.attentions[layer][0].float().cpu()          # (H, T, T)

    enc_s = tok(p_s + ans, return_offsets_mapping=True, return_tensors="pt")
    off_s = enc_s["offset_mapping"][0].tolist()
    keep_s = [i for i, (a, _) in enumerate(off_s) if a >= len(p_s)]
    if not keep_s:
        return []
    out_s = model(enc_s["input_ids"].to(model.device), output_hidden_states=True)
    h_m = out_s.hidden_states[layer][0, keep_s[0]:, :].float().cpu()

    m = min(h_p.shape[0], h_m.shape[0])
    spans = number_spans(ans, len(p_o))
    rows = []
    for ti in range(m):
        t = keep_o[0] + ti
        p = A[:, t, :].mean(0)
        vis = p[:t + 1]
        a_void = 1.0 - float(vis.max())
        delta = float(torch.norm(h_p[ti] - h_m[ti]))
        cs, ce = off_o[t][0], off_o[t][1]
        owner = None
        for (ns, ne, txt) in spans:
            if cs < ne and ce > ns:
                owner = txt
                break
        if owner is None or len(owner) < 2:
            continue
        rows.append({"delta": delta, "a_void": a_void,
                     "grounded": int(owner in p_o)})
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
    print(f"[2/4] 采集（layer={args.layer}）")
    rows = []
    for it in items:
        val = it["value"]
        new_val = f"{int(val.split('.')[0]) - 11}.{int(val.split('.')[1])}" if "." in val else val
        doc_swap = swap_value(it["doc"], val, new_val)
        tasks = [("answerable", it["q_pos"])]
        tasks += [("unanswerable", q) for k, q in it["q_negs"]
                  if k in ("wrong_period", "wrong_metric")]
        for kind, q in tasks:
            p_o = build_prompt(it["doc"], q)
            p_s = build_prompt(doc_swap, q)
            ans = generate(model, tok, p_o)
            if not number_spans(ans, len(p_o)):
                continue
            for r in probe_one(model, tok, p_o, p_s, ans, args.layer):
                if kind == "unanswerable" and r["grounded"] == 1:
                    continue
                r["grounded"] = r["grounded"] if kind == "answerable" else 0
                rows.append(r)

    n = len(rows)
    y = [r["grounded"] for r in rows]
    d = [r["delta"] for r in rows]
    v = [r["a_void"] for r in rows]
    print(f"[3/4] n={n}  (+{sum(y)}/-{n-sum(y)})")
    if n < 20 or sum(y) < 5 or sum(y) > n - 5:
        print("     样本不足或严重不平衡")
        return 4

    print("[4/4] 相关性（含偏相关）")
    g = [i for i in range(n) if y[i] == 1]
    u = [i for i in range(n) if y[i] == 0]
    rho_all = spearman(d, v)
    rho_g = spearman([d[i] for i in g], [v[i] for i in g])
    rho_u = spearman([d[i] for i in u], [v[i] for i in u])
    print(f"      总体 ρ(Δ, a_void)          = {rho_all:+.3f}")
    print(f"      组内 ρ | grounded  (n={len(g)}) = {rho_g:+.3f}")
    print(f"      组内 ρ | ungrounded(n={len(u)}) = {rho_u:+.3f}")

    a_d = auc_score(y, d)
    a_v = auc_score(y, v)
    zd, zv = zscore(d), zscore(v)
    a_j = auc_score(y, [zd[i] + zv[i] for i in range(n)])
    print(f"\n      AUC(Δ 单用)      = {a_d:.4f}")
    print(f"      AUC(a_void 单用) = {a_v:.4f}")
    print(f"      AUC(等权联合)    = {a_j:.4f}")

    # 变异体：打乱 a_void，联合 AUC 必须掉回单特征水平
    perm = torch.randperm(n).tolist()
    a_j_shuf = auc_score(y, [zd[i] + zv[perm[i]] for i in range(n)])
    print(f"      [变异体] 打乱 a_void 后联合 AUC = {a_j_shuf:.4f}")

    best_single = max(a_d, a_v)
    gain = a_j - best_single
    within = min(abs(rho_g), abs(rho_u))

    # 两个维度必须分开：
    #   任务冗余度 = 联合增益（Δ 已 0.977，天花板效应会让增益天然很小）
    #   机制同源度 = 组内 ρ（控制标签后仍相关，才是真同源）
    mech = "同源" if within >= 0.60 else ("部分同源" if within >= 0.35 else "基本独立")
    if gain < 0.01:
        task = "本任务冗余"
    elif gain >= 0.02:
        task = "互补"
    else:
        task = "边缘"

    print("\n=== 判定 ===")
    print(f"      机制同源度：{mech}   （组内最小 |ρ| = {within:.3f}）")
    print(f"      任务冗余度：{task}   （联合增益 = {gain:+.4f}）")
    if mech == "同源" or task == "本任务冗余":
        print("      对架构：**只保留一个读数出口**，优先 a_void —— 单路径，成本是 Δ 的一半")
    else:
        print("      对架构：Phase I 与 Phase III 各保留一个")

    checks = [
        ("两个特征都单独有效", min(a_d, a_v) >= 0.65, f"{a_d:.3f} / {a_v:.3f}"),
        ("变异体有牙：打乱后联合掉回单特征", a_j_shuf <= best_single + 0.03,
         f"{a_j_shuf:.3f} vs best_single {best_single:.3f}"),
        ("两个维度都已判定", True, f"{mech} / {task}"),
    ]
    print("\n=== 判据 ===")
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<30} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="a_void 与 Δ 的联合分析")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
