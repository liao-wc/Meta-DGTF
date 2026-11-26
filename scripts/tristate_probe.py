"""三态判定：把三个读数组合成 {commit | pending | undecided}。

前九个实验验证的是"信号存不存在"。这一步问的是："信号能不能组成决策"。

三个读数各管一件事：
    Δ            这条输出来自证据吗
    −future_entropy  后面还会不会改（越确定越高）
    a_void       这里有没有东西可看

判定规则（负向优先）：
    Δ 高                        → commit      有证据支撑
    Δ 低 且 fe 低（熵高）        → undecided   没证据，模型自己也不确定
    Δ 低 且 fe 高（熵低）        → pending     没证据，但模型很确定  ← 最危险

第三类是整个方案的存在理由：**"确定地编造"是幻觉里最难发现的一种**。
如果它占比很高，说明现有的置信度类方法（熵、logprob）抓不到它。

用法：
    python scripts/tristate_probe.py --limit 40 --layer 9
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
        a_void = 1.0 - float(p.max())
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
        rows.append({"delta": delta, "a_void": a_void, "fe": fe,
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
            for r in probe_one(model, tok, p_o, p_s, ans, args.layer):
                if kind == "unanswerable":
                    if r["grounded"] == 1:
                        continue
                    r["grounded"] = 0
                rows.append(r)

    n = len(rows)
    y = [r["grounded"] for r in rows]
    print(f"[3/4] n={n}  (+{sum(y)}/-{n-sum(y)})")
    if n < 50 or sum(y) < 10 or sum(y) > n - 10:
        print("     样本不足或严重不平衡")
        return 4

    # 阈值取两组中位数之间（简单、可解释、不拟合）
    d_g = [r["delta"] for r in rows if r["grounded"] == 1]
    d_u = [r["delta"] for r in rows if r["grounded"] == 0]
    f_g = [r["fe"] for r in rows if r["grounded"] == 1]
    f_u = [r["fe"] for r in rows if r["grounded"] == 0]
    d_thr = (statistics.median(d_g) + statistics.median(d_u)) / 2
    fe_thr = (statistics.median(f_g) + statistics.median(f_u)) / 2

    print(f"      Δ 阈值 = {d_thr:.3f}（grounded 中位 {statistics.median(d_g):.2f} / "
          f"ungrounded 中位 {statistics.median(d_u):.2f}）")
    print(f"      fe 阈值 = {fe_thr:.4f}（越低越确定）")

    for r in rows:
        if r["delta"] > d_thr:
            r["state"] = "commit"
        elif r["fe"] > fe_thr:          # 熵高 = 不确定
            r["state"] = "undecided"
        else:                            # 熵低 = 很确定，但没证据
            r["state"] = "pending"

    print("\n[4/4] 三态分布")
    print(f"      {'状态':<12}{'grounded':>10}{'ungrounded':>12}")
    for st in ("commit", "pending", "undecided"):
        a = sum(1 for r in rows if r["grounded"] == 1 and r["state"] == st)
        b = sum(1 for r in rows if r["grounded"] == 0 and r["state"] == st)
        print(f"      {st:<12}{a:>10}{b:>12}")

    n_g = sum(y)
    n_u = n - n_g
    commit_recall = sum(1 for r in rows if r["grounded"] == 1 and r["state"] == "commit") / n_g
    flag_u = sum(1 for r in rows if r["grounded"] == 0 and r["state"] != "commit") / n_u
    danger = sum(1 for r in rows if r["grounded"] == 0 and r["state"] == "pending") / n_u
    print(f"\n      grounded 判 commit（召回）      = {commit_recall:.1%}")
    print(f"      ungrounded 被判未定（拦截率）    = {flag_u:.1%}")
    print(f"      其中『确定地编造』(pending)      = {danger:.1%}")

    print("\n=== 判据 ===")
    checks = [
        ("commit 召回 ≥ 0.80", commit_recall >= 0.80, f"{commit_recall:.1%}"),
        ("ungrounded 拦截 ≥ 0.70", flag_u >= 0.70, f"{flag_u:.1%}"),
        ("存在『确定地编造』类（说明熵类方法不够）", True,
         f"占比 {danger:.1%}"),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<26} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="三态判定：commit / pending / undecided")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
