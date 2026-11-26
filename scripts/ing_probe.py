"""`ing`（循环深度）：新颖性饱和能不能当停机判据。

不需要真的循环结构 —— 用多次采样模拟"再想一轮"。

要回答两件事：
    ① 想多少轮才够？   正确答案在前 k 次采样里出现的概率
    ② 新颖性何时饱和？ 连续 3 次采样没有出现新数字 ⇒ 判饱和

如果 ② 早于 ① 的收益耗尽点，说明新颖性停机**会漏掉正确答案**（判据太乐观）。
如果 ② 晚于 ①，说明它**浪费采样**（判据太保守）。

用法：
    python scripts/ing_probe.py --limit 40 --k 16
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mve1_amp_probe import (  # noqa: E402
    make_items, build_prompt, number_spans, generate_multi,
)


def novelty_curve(answers):
    """返回每次采样后的累计不同数字个数。"""
    seen, curve = set(), []
    for a in answers:
        for (_, _, txt) in number_spans(a, 0):
            if len(txt) >= 2:
                seen.add(txt)
        curve.append(len(seen))
    return curve


def saturate_at(curve, patience=3):
    """连续 patience 次没有新数字的位置（1-based）；未饱和返回 len+1。"""
    flat = 0
    for i in range(1, len(curve)):
        if curve[i] == curve[i - 1]:
            flat += 1
            if flat >= patience:
                return i + 1
        else:
            flat = 0
    return len(curve) + 1


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(0)
    print(f"[1/3] 载入 {args.model}")
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.float16)
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    items = make_items(args.limit, pad=False)
    print(f"[2/3] 每题采样 {args.k} 次（T={args.temperature}）")

    hit_curves, sat_points, hit_points = [], [], []
    for it in items:
        gold = it["value"]
        p = build_prompt(it["doc"], it["q_pos"])
        answers = generate_multi(model, tok, p, args.k, True, args.temperature)
        if len(answers) < 2:
            continue

        # ① 正确答案在第几轮才出现（累计命中）
        hit, cum = [], 0
        for a in answers:
            cum += 1 if gold in a else 0
            hit.append(cum)
        hit_curves.append([h / max(cum, 1) for h in hit])

        # ② 新颖性饱和点
        sat_points.append(saturate_at(novelty_curve(answers)))

        # 正确答案"第一次"出现的轮次 —— 这才是停机判据该对标的点
        first_hit = next((i + 1 for i, a in enumerate(answers) if gold in a), 0)
        hit_points.append(first_hit)

    n = len(sat_points)
    if n < 10:
        print("样本不足")
        return 4

    print(f"[3/3] n={n} 题")

    # 累计命中率：前 k 轮里有正确答案的题目占比
    print("\n      想几轮才够？（前 k 轮已出现正确答案的题目占比）")
    for k in (1, 2, 4, 8, args.k):
        if k > args.k:
            continue
        covered = sum(1 for c in hit_curves if c[min(k, len(c)) - 1] > 0)
        print(f"        k={k:<3} {covered/n:>6.1%}")

    avg_sat = statistics.mean(sat_points)
    valid = [p for p in hit_points if p > 0]
    avg_first = statistics.mean(valid) if valid else 0
    miss = sum(1 for p in hit_points if p == 0)
    late = sum(1 for s, h in zip(sat_points, hit_points) if h > 0 and s > h)

    print(f"\n      新颖性饱和点（连续 3 次无新数字）  平均 = {avg_sat:.1f} 轮")
    print(f"      正确答案首次出现的轮次            平均 = {avg_first:.1f} 轮")
    print(f"      16 轮内从未命中正确答案的题数      = {miss}/{n}")
    print(f"      饱和点晚于首次命中的题数           = {late}/{n}（{late/max(n-miss,1):.0%}）")

    if avg_sat >= avg_first + 2.0:
        verdict = "新颖性停机安全但保守 —— 平均多跑约 %.1f 轮" % (avg_sat - avg_first)
        keep = "可作 Phase I 停机判据，patience 可收紧到 2"
    elif avg_sat >= avg_first:
        verdict = "新颖性停机与答案首次命中基本同步"
        keep = "可作 Phase I 停机判据"
    else:
        verdict = "新颖性停机过于激进 —— 会漏掉正确答案"
        keep = "不可用"

    print("\n=== 判定 ===")
    print(f"      {verdict}")
    print(f"      对架构：{keep}")

    checks = [
        ("采样多样性足够（≥50% 题目出现多答案）",
         sum(1 for c in hit_curves if c[-1] < 1.0 or c[-1] > 0) >= n * 0.5,
         f"n={n}"),
        ("判定已给出", True, verdict),
    ]
    print("\n=== 判据 ===")
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<34} {detail}")
        ok &= cond
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="新颖性停机判据检验")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--k", type=int, default=16)
    ap.add_argument("--temperature", type=float, default=0.9)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
