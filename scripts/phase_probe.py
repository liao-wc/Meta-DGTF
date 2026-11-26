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

三条独立判据：
A. 表示层：不同问题在 forbid→hard 的位移是否共享同一方向（相位是真实状态）
B. 权限层：数值回答率是否随相位单调上升（相位真的放开/收禁权限）
C. 内容层：同一问题在三档下是否给出不同答案（相位是否调制输出内容）

★ A 与 B/C 必须分开看：可能「相位可表征」但「权限不生效」——
  那样 `/` 就只是措辞，不是门控。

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
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16, attn_implementation="eager")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    tags = [t for t, _ in PHASES]
    hs, nums, ds = {t: [] for t in tags}, {t: 0 for t in tags}, []
    anss = {t: [] for t in tags}
    for k, r in enumerate(sel):
        h_this = {}
        for tag, sp in PHASES:
            text = chat(tok, sp, r["context"], r["question"])
            h_this[tag] = state(model, tok, text, args.layer)
            a = generate(model, tok, text, max_new=16)
            nums[tag] += 1 if NUM_RE.search(a) else 0
            anss[tag].append(a.strip())
            if args.verbose:
                print(f"      #{k} {tag:<6} {a[:30]!r}")
        for tag in tags:
            hs[tag].append(h_this[tag])
        ds.append((h_this["hard"] - h_this["forbid"]).float())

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

    # B. 权限层：行为梯度
    rate = {t: nums[t] / n for t in tags}
    mono = rate["forbid"] <= rate["soft"] + 1e-9 <= rate["hard"] + 2e-9
    # C. 内容层：同一问题在三档下是否给出不同答案
    distinct = sum(1 for i in range(n)
                   if len({anss[t][i] for t in tags}) > 1) / n
    print(f"[3/4] 同向性 mean cos = {mean_cos:.3f}   PC1 = {pc1:.3f}   "
          f"问题子空间外 = {frac_out:.3f}   相位可分 AUC = {a_sep:.3f}")
    print("[4/4] 数值回答率（权限层）：  " + "   ".join(
        f"{t} {rate[t]:.0%}" for t in tags))
    print(f"      权限梯度单调：{'是' if mono else '否'}   "
          f"hard − forbid = {rate['hard'] - rate['forbid']:+.0%}")
    print(f"      三档答案有差异的条目：{distinct:.0%}（内容层效应）")

    ok_self = selftest(ds, mean_cos, pc1)

    print("\n=== 判据 ===")
    checks = [
        ("A1 共享方向 mean cos ≥ 0.40", mean_cos >= 0.40, f"{mean_cos:.3f}"),
        ("A2 低秩 PC1 ≥ 0.35", pc1 >= 0.35, f"{pc1:.3f}"),
        ("A3 问题子空间外 ≥ 0.50", frac_out >= 0.50, f"{frac_out:.3f}"),
        # ★ 不用「单调」：全相等也单调，那是恒绿判据。必须严格不等。
        ("B1 权限梯度严格（forbid < hard）", rate["forbid"] < rate["hard"] - 1e-9,
         f"{rate['forbid']:.0%} < {rate['hard']:.0%}"),
        ("B2 hard − forbid ≥ 20pp", (rate["hard"] - rate["forbid"]) >= 0.20,
         f"{rate['hard'] - rate['forbid']:+.0%}"),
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
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
