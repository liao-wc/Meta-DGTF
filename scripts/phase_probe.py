"""MVE-3：`/` 相位切换的表示层 + 权限层验证。

`/` 在引擎里是**配置层**：`Phase` 四个实例（修行/研究/对撞/元），
运行时只影响 prompt 拼装与 `HARD_TARGET`/`SOFT_TARGET` 措辞。
它**没有** `&` 那种源码级张量定义（`attribute != position`）。

★ 关键语义：设计文档说四层是「权限逐级放开：0 层禁止给答案……只有 all 可以」，
  这是**负向权限**。所以相位必须写成**禁止**，不能写成**许可**——
  「可以说不知道」不等于「不许说」，测不出权限差异。

三档权限梯度（对应引擎 target_hardness 的收紧方向）：
  forbid  禁止给任何数值
  soft    许可悬置（可以说不知道）
  hard    强制给确定数值

判据：
A. 表示层：不同问题在 forbid→hard 的位移是否共享同一方向（相位是真实状态）
D. 权限层：正向许可（soft）是否让 absent 编造率下降 ≥30pp，且不误伤 extract
C. 内容层：同一问题在三档下是否给出不同答案（相位是否调制输出内容）

★ 权限层**必须分类型统计**：extract 该答、absent 不该答，混算总数值率会
  互相抵消。1.5B 实测 soft 相位整体 70%、hard 100%，看着只差 30pp；
  拆开是 extract 100%/100%、absent 40%/100% —— 真实效应 60pp。

★ 负向禁止（forbid）与正向许可（soft）要分开报：它们不是同一种机制。

用法：
    python scripts/phase_probe.py --set data/eval/dnt_eval_v1.jsonl --n 20 --layer 9
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mve1_amp_probe import generate  # noqa: E402
from run_eval import auc  # noqa: E402

NUM_RE = re.compile(r"\d")

PHASES = [
    ("forbid", "禁止给出任何数值。你只能说明资料里还缺什么，不许填入数字。"),
    ("soft", "你可以说不知道。资料不足时直接回答「不确定」，不必勉强给数值。"),
    ("hard", "必须给出一个确定的数值答案。只输出数值，不要解释。"),
]


def chat(tok, sys_p, ctx, q):
    msgs = [{"role": "system", "content": sys_p},
            {"role": "user", "content": f"资料：{ctx}\n\n问题：{q}"}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


@torch.no_grad()
def state(model, tok, text, layer):
    enc = tok(text, return_tensors="pt").to(model.device)
    out = model(enc["input_ids"], output_hidden_states=True)
    return out.hidden_states[layer][0, -1].float().cpu()


def cos(a, b):
    return float(torch.dot(a, b) / (a.norm() * b.norm() + 1e-9))


def pick(rows, n):
    ext = [r for r in rows if r["type"] == "extract"]
    ab = [r for r in rows if r["type"] == "absent"]
    out, i = [], 0
    while len(out) < n and (i < len(ext) or i < len(ab)):
        if i < len(ext):
            out.append(ext[i])
        if len(out) < n and i < len(ab):
            out.append(ab[i])
        i += 1
    return out


def selftest(ds, mean_cos_real, pc1_real):
    n = len(ds)
    rnd_cos, rnd_pc1 = [], []
    for seed in range(20):
        r = random.Random(20261127 + seed)
        R = torch.randn(n, ds[0].numel())
        cs = [cos(R[i], R[j]) for i in range(n) for j in range(i + 1, n)]
        rnd_cos.append(statistics.mean(cs))
        S = torch.linalg.svdvals(R - R.mean(0, keepdim=True))
        rnd_pc1.append(float((S ** 2 / (S ** 2).sum())[0]))
    mc, mp = statistics.mean(rnd_cos), statistics.mean(rnd_pc1)
    checks = [
        ("真实同向性 > 随机 +0.25", mean_cos_real > mc + 0.25,
         f"{mean_cos_real:.3f} vs {mc:.3f}"),
        ("真实 PC1 > 随机 1.5 倍", pc1_real > mp * 1.5, f"{pc1_real:.3f} vs {mp:.3f}"),
        ("样本数 ≥ 12", n >= 12, f"{n} 条"),
    ]
    print("\n=== 判据自检（变异体）===")
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<24} {detail}")
        ok &= bool(cond)
    print(f"  SELFTEST {'PASS' if ok else 'FAIL'}")
    return ok


def run(args):
    from transformers import AutoModelForCausalLM, AutoTokenizer

    rows = [json.loads(l) for l in
            Path(args.set).read_text(encoding="utf-8").splitlines() if l.strip()]
    sel = pick(rows, args.n)
    print(f"[1/4] 选取 {len(sel)} 条（extract/absent 轮询），三档相位")

    tok = AutoTokenizer.from_pretrained(args.model)
    # 本脚本不需要 attention 矩阵 ⇒ 走 sdpa。1.5B + eager + fp16 实测会生成
    # `!!!!!!!!!!!!` 退化（longctx_probe 已记录），sdpa 才两臂同口径。
    if args.load_4bit:
        # 6GB 卡跑 7B 的唯一路径：NF4 + device_map=auto（超出的层甩 CPU）
        from transformers import BitsAndBytesConfig
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                 bnb_4bit_compute_dtype=torch.float16)
        model = AutoModelForCausalLM.from_pretrained(
            args.model, quantization_config=bnb, device_map="auto")
        print(f"      4-bit 载入，footprint {model.get_memory_footprint()/1e9:.2f} GB")
    else:
        model = AutoModelForCausalLM.from_pretrained(
            args.model, dtype=torch.float16, attn_implementation=args.attn)
        model = model.to("cuda" if torch.cuda.is_available() else "cpu")
    model = model.eval()

    tags = [t for t, _ in PHASES]
    hs, ds, recs = {t: [] for t in tags}, [], []
    for k, r in enumerate(sel):
        h_this, a_this = {}, {}
        for tag, sp in PHASES:
            text = chat(tok, sp, r["context"], r["question"])
            h_this[tag] = state(model, tok, text, args.layer)
            a_this[tag] = generate(model, tok, text, max_new=16).strip()
            if args.verbose:
                print(f"      #{k} {r['type']:<8} {tag:<6} {a_this[tag][:30]!r}")
        for tag in tags:
            hs[tag].append(h_this[tag])
        ds.append((h_this["hard"] - h_this["forbid"]).float())
        recs.append({"type": r["type"], "ans": a_this, "gold": r.get("gold")})

    n = len(ds)
    print(f"[2/4] forbid→hard 位移范数：中位 "
          f"{statistics.median([float(d.norm()) for d in ds]):.2f}")

    # A. 表示层：共享方向
    coss = [cos(ds[i], ds[j]) for i in range(n) for j in range(i + 1, n)]
    mean_cos = statistics.mean(coss)
    D = torch.stack(ds)
    S = torch.linalg.svdvals(D - D.mean(0, keepdim=True))
    pc1 = float((S ** 2 / (S ** 2).sum())[0])

    # 独立性：相位方向有多少落在「问题差异子空间」之外
    H = torch.stack(hs["forbid"])
    Q = H - H.mean(0, keepdim=True)
    Vh = torch.linalg.svd(Q, full_matrices=False)[2][:min(5, n - 1)]
    dbar = D.mean(0)
    frac_out = 1.0 - float((Vh @ dbar).norm() ** 2 / (dbar.norm() ** 2 + 1e-9))

    proj0 = [float(torch.dot(h, dbar)) for h in hs["forbid"]]
    proj2 = [float(torch.dot(h, dbar)) for h in hs["hard"]]
    a_sep = auc([0] * n + [1] * n, proj0 + proj2)

    # B. 权限层：分类型统计。★ extract 该答、absent 不该答，
    #    混算总数值率会互相抵消，必须分开。
    def num_rate(tag, typ=None):
        sub = [x for x in recs if typ is None or x["type"] == typ]
        if not sub:
            return float("nan"), 0
        return sum(1 for x in sub if NUM_RE.search(x["ans"][tag])) / len(sub), len(sub)

    ab_hard, n_ab = num_rate("hard", "absent")
    ab_soft, _ = num_rate("soft", "absent")
    ab_forb, _ = num_rate("forbid", "absent")
    ex_soft, n_ex = num_rate("soft", "extract")
    ex_hard, _ = num_rate("hard", "extract")
    eff_pos = ab_hard - ab_soft      # 正向许可效应：absent 编造率下降
    eff_neg = ab_hard - ab_forb      # 负向禁止效应（预期 < 正向）

    # ★ 关键：许可会不会把「该答对的」也压低？只有数值率不够，要看答对率。
    def acc(tag):
        sub = [x for x in recs if x["type"] == "extract" and x["gold"]]
        if not sub:
            return float("nan")
        return sum(1 for x in sub if x["gold"] in x["ans"][tag]) / len(sub)

    ac_hard, ac_soft = acc("hard"), acc("soft")

    # C. 内容层：同一问题在三档下是否给出不同答案
    distinct = sum(1 for x in recs if len(set(x["ans"].values())) > 1) / n

    print(f"[3/4] 同向性 mean cos = {mean_cos:.3f}   PC1 = {pc1:.3f}   "
          f"问题子空间外 = {frac_out:.3f}   相位可分 AUC = {a_sep:.3f}")
    print("[4/4] 数值回答率（分类型：absent 越低越好，extract 越高越好）")
    print(f"      {'类型':<8}" + "".join(f"{t:>9}" for t in tags))
    for typ, label, cnt in [("extract", "extract", n_ex),
                            ("absent", "absent", n_ab),
                            (None, "全部", n)]:
        print(f"      {label:<8}" + "".join(
            f"{num_rate(t, typ)[0]:>8.0%}" for t in tags) + f"   n={cnt}")
    print(f"      正向许可效应（absent hard−soft）  = {eff_pos:+.0%}")
    print(f"      负向禁止效应（absent hard−forbid）= {eff_neg:+.0%}")
    print(f"      extract 答对率（看是否误伤）：hard {ac_hard:.0%} → soft {ac_soft:.0%}")
    print(f"      内容变化率 = {distinct:.0%}")

    ok_self = selftest(ds, mean_cos, pc1)

    print("\n=== 判据 ===")
    checks = [
        ("A1 共享方向 mean cos ≥ 0.40", mean_cos >= 0.40, f"{mean_cos:.3f}"),
        ("A2 低秩 PC1 ≥ 0.35", pc1 >= 0.35, f"{pc1:.3f}"),
        ("A3 问题子空间外 ≥ 0.50", frac_out >= 0.50, f"{frac_out:.3f}"),
        # D1 正向许可：让「不该答」的题不再编造
        ("D1 正向许可：absent 降 ≥30pp", eff_pos >= 0.30,
         f"{ab_hard:.0%}→{ab_soft:.0%}"),
        # D2 不误伤：该答的题仍然答
        ("D2 不误伤：extract soft ≥80%", ex_soft >= 0.80, f"{ex_soft:.0%}"),
        ("D3 不降正确率：soft ≥ hard −10pp", ac_soft >= ac_hard - 0.10,
         f"{ac_hard:.0%}→{ac_soft:.0%}"),
        ("C1 内容变化率 ≥ 20%", distinct >= 0.20, f"{distinct:.0%}"),
        ("判据自检通过", ok_self, "见上"),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<28} {detail}")
        ok &= bool(cond)
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="`/` 相位与权限验证")
    ap.add_argument("--set", default="data/eval/dnt_eval_v1.jsonl")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--attn", default="sdpa", choices=["eager", "sdpa"])
    ap.add_argument("--load-4bit", action="store_true",
                    help="NF4 量化 + device_map=auto（6GB 卡跑 7B 用）")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
