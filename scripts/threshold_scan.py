"""评测集 v1 的阈值扫描 / ROC 分析。

要回答的问题：run_eval.py 里「commit 召回 62.5% FAIL」到底是能力不够，
还是阈值取点太保守？做法是扫遍所有唯一 Δ 取值，报 ROC / PR / recall@FPR，
并把判据从「某单点阈值召回 ≥ 0.75」改成「**存在**一个阈值使
召回 ≥ 0.75 且拦截 ≥ 0.75」。

两种用法：
    # 冷启动：跑模型 + 落读数（约 10 分钟）
    python scripts/threshold_scan.py --set data/eval/dnt_eval_v1.jsonl \
        --model local_model/models/Qwen2.5-0.5B-Instruct --layer 9 \
        --dump data/eval/dnt_eval_v1_tokens.json --out data/eval/dnt_eval_v1_roc.json

    # 热复扫：只读 dump，秒级
    python scripts/threshold_scan.py --read data/eval/dnt_eval_v1_tokens.json \
        --out data/eval/dnt_eval_v1_roc.json

采集逻辑复用 run_eval.collect_tokens()，本脚本不重写前向，避免
「同一实验两处实现」再次给出两个 AUC。
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_eval import auc, collect_tokens  # noqa: E402


# ---------------------------------------------------------------- ROC / PR

def roc_curve(y, s):
    """按「预测为 commit ⇔ s > thr」扫遍所有唯一分值，含两个端点。"""
    pos, neg = sum(y), len(y) - sum(y)
    pts = [{"thr": -math.inf, "tpr": 1.0, "fpr": 1.0,
            "tp": pos, "fp": neg}]
    for thr in sorted(set(s)):
        tp = fp = 0
        for yy, ss in zip(y, s):
            if ss > thr:
                if yy:
                    tp += 1
                else:
                    fp += 1
        pts.append({"thr": float(thr), "tpr": tp / max(pos, 1),
                    "fpr": fp / max(neg, 1), "tp": tp, "fp": fp})
    pts.append({"thr": math.inf, "tpr": 0.0, "fpr": 0.0, "tp": 0, "fp": 0})
    return pts


def pr_curve(y, s):
    """PR 曲线；precision 在 tp+fp=0 处定义为 1（该点无预测，不惩罚）。"""
    pos = sum(y)
    pts = []
    for thr in sorted(set(s), reverse=True):
        tp = fp = 0
        for yy, ss in zip(y, s):
            if ss > thr:
                if yy:
                    tp += 1
                else:
                    fp += 1
        pts.append({"thr": float(thr), "recall": tp / max(pos, 1),
                    "precision": tp / (tp + fp) if tp + fp else 1.0,
                    "tp": tp, "fp": fp})
    return pts


def _trapz(pairs):
    """梯形积分；同一 x 取最大 y（ROC/PR 的上包络）。"""
    dedup = {}
    for x, y in pairs:
        dedup[x] = max(dedup.get(x, -1.0), y)
    xs = sorted(dedup)
    return sum((xs[i + 1] - xs[i]) * (dedup[xs[i + 1]] + dedup[xs[i]]) / 2.0
               for i in range(len(xs) - 1))


def recall_at_fpr(pts, cap):
    return max((p["tpr"] for p in pts if p["fpr"] <= cap + 1e-12), default=0.0)


def thr_at_fpr(pts, cap):
    """在 fpr <= cap 的点里，召回最高者的阈值。"""
    ok = [p for p in pts if p["fpr"] <= cap + 1e-12]
    return max(ok, key=lambda p: p["tpr"])["thr"] if ok else math.inf


def best_by(pts, fn):
    finite = [p for p in pts if math.isfinite(p["thr"])]
    return max(finite, key=fn) if finite else None


# ---------------------------------------------------------------- 自检

def selftest(y, s, a_real):
    """判据必须有牙：随机 / 打乱 / 完美三种变异体必须给出可区分的读数。

    ★ 随机基线不能取单次种子：adjudicator_probe 已经实测 10 个种子的 AUC
    能从 0.281 摆到 0.691。单次随机读数判红/判绿都是噪声。这里用 20 个
    种子报分布，并要求真实 AUC 超出分布 3σ。
    """
    rng = random.Random(20261126)
    shuf = s[:]
    rng.shuffle(shuf)
    perf = [(2.0 if yy else 0.0) + rng.random() * 0.01 for yy in y]

    a_shuf, a_perf = auc(y, shuf), auc(y, perf)
    rnd_aucs, rnd_reach = [], []
    for seed in range(20):
        r = random.Random(20261126 + seed)
        rnd = [r.random() for _ in y]
        rnd_aucs.append(auc(y, rnd))
        rnd_reach.append(any(p["tpr"] >= 0.75 and p["fpr"] <= 0.25
                             for p in roc_curve(y, rnd)))
    r_mean = statistics.mean(rnd_aucs)
    r_sd = statistics.stdev(rnd_aucs)
    reach_perf = any(p["tpr"] >= 0.75 and p["fpr"] <= 0.25
                     for p in roc_curve(y, perf))

    checks = [
        ("随机 AUC 均值 ≈ 0.5（20 seed）", abs(r_mean - 0.5) < 0.05,
         f"{r_mean:.3f}±{r_sd:.3f}"),
        ("真实 AUC 超出随机 3σ", a_real > r_mean + 3 * r_sd,
         f"{a_real:.3f} > {r_mean + 3 * r_sd:.3f}"),
        ("打乱分数 AUC 显著回落", a_real - a_shuf > 0.10, f"{a_shuf:.3f}"),
        ("完美分数 AUC = 1", a_perf >= 0.999, f"{a_perf:.3f}"),
        ("完美分数可达双约束", reach_perf is True, str(reach_perf)),
        ("20 seed 随机均不可达双约束", not any(rnd_reach),
         f"{sum(rnd_reach)}/20 可达"),
        ("扫描覆盖足够细", len(set(s)) >= 50, f"{len(set(s))} 个唯一阈值"),
    ]
    print("\n=== 判据自检（变异体）===")
    good = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<30} {detail}")
        good &= bool(cond)
    print(f"  SELFTEST {'PASS' if good else 'FAIL'}")
    return good, {
        "auc_random_mean": r_mean, "auc_random_sd": r_sd,
        "auc_random_min": min(rnd_aucs), "auc_random_max": max(rnd_aucs),
        "n_random_seeds": len(rnd_aucs), "n_random_reachable": sum(rnd_reach),
        "auc_shuffled": a_shuf, "auc_perfect": a_perf,
        "reach_random": any(rnd_reach), "reach_perfect": reach_perf,
        "checks": checks,
    }


# ---------------------------------------------------------------- 主流程

def analyze(tokens, meta=None):
    y = [int(t["grounded"]) for t in tokens]
    s = [float(t["delta"]) for t in tokens]
    n, pos = len(y), sum(y)
    if n < 30 or pos < 5 or pos > n - 5:
        raise SystemExit(f"样本不足或严重不平衡：n={n} pos={pos}，不做阈值扫描")

    pts = roc_curve(y, s)
    pr = pr_curve(y, s)
    a_rank = auc(y, s)
    a_trap = _trapz([(p["fpr"], p["tpr"]) for p in pts])
    pr_auc = _trapz([(p["recall"], p["precision"]) for p in pr])
    baseline = pos / n

    caps = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]
    grid = [{"fpr_cap": c, "recall": recall_at_fpr(pts, c),
             "thr": thr_at_fpr(pts, c)} for c in caps]

    reachable = [p for p in pts if p["tpr"] >= 0.75 and p["fpr"] <= 0.25]
    j_best = best_by(pts, lambda p: p["tpr"] - p["fpr"])
    # F1 = 2TP / (2TP + FP + FN)，FN = pos - TP
    f_best = best_by(pts, lambda p: (
        2 * p["tp"] / (2 * p["tp"] + p["fp"] + pos - p["tp"])
        if (2 * p["tp"] + p["fp"] + pos - p["tp"]) else 0.0))

    # 默认工作点：run_eval.py 的中点阈值口径，仅作报告，不作判据
    dg = [t["delta"] for t in tokens if t["grounded"] == 1]
    du = [t["delta"] for t in tokens if not t["grounded"]]
    d_mid = (statistics.median(dg) + statistics.median(du)) / 2
    mid = min(pts, key=lambda p: abs(p["thr"] - d_mid))

    print(f"[1/3] 样本 n={n} (+{pos}/-{n-pos})，唯一阈值 {len(set(s))} 个")
    print(f"[2/3] AUC(Mann-Whitney)={a_rank:.4f}  AUC(梯形)={a_trap:.4f}  "
          f"PR-AUC={pr_auc:.4f}（正例基线 {baseline:.3f}）")
    print("\n      recall @ FPR 上限（FPR = 编造被误判 commit 的比例）")
    print("        FPR上限    recall      阈值Δ")
    for g in grid:
        thr_s = "  —  " if not math.isfinite(g["thr"]) else f"{g['thr']:.3f}"
        print(f"        {g['fpr_cap']:>6.0%}     {g['recall']:>6.1%}    {thr_s:>8}")

    if reachable:
        # 直接取可行点的 thr 范围，不分别求两个约束的边界再拼接
        # （阈值越低召回越高、FPR 也越高，两个约束的单调方向相反，容易写反）
        lo_bound = min(p["thr"] for p in reachable)
        hi_bound = max(p["thr"] for p in reachable)
        print(f"\n      双约束可行：recall≥75% 且 拦截≥75%  ⇒  "
              f"Δ 阈值 ∈ [{lo_bound:.3f}, {hi_bound:.3f}]（{len(reachable)} 个网格点）")
    else:
        lo_bound = hi_bound = None
        print("\n      双约束不可行：不存在同时满足 recall≥75% 且 拦截≥75% 的阈值")

    for label, p in [("Youden J 最优", j_best), ("F1 最优", f_best)]:
        if p:
            print(f"      {label:<12} thr={p['thr']:.3f}  "
                  f"recall={p['tpr']:.1%}  FPR={p['fpr']:.1%}")
    print(f"      默认中点阈值   thr={mid['thr']:.3f}  "
          f"recall={mid['tpr']:.1%}  FPR={mid['fpr']:.1%}  ← run_eval.py 当前工作点")

    good, diag = selftest(y, s, a_rank)

    print("\n=== 判据（阈值扫描版）===")
    checks = [
        ("排序能力 AUC(Δ) ≥ 0.75", a_rank >= 0.75, f"{a_rank:.3f}"),
        ("存在阈值使 recall≥.75 且 拦截≥.75", bool(reachable),
         f"{len(reachable)} 个可行点"),
        ("判据自检通过", good, "见上"),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<36} {detail}")
        ok &= bool(cond)
    print("\nRESULT " + ("PASS" if ok else "FAIL"))

    return {
        "meta": meta or {},
        "n": n, "pos": pos, "neg": n - pos,
        "unique_thresholds": len(set(s)),
        "auc_rank": a_rank, "auc_trapz": a_trap, "pr_auc": pr_auc,
        "positive_baseline": baseline,
        "recall_at_fpr": grid,
        "midpoint_working_point": {"thr": mid["thr"], "tpr": mid["tpr"],
                                   "fpr": mid["fpr"]},
        "youden_best": ({"thr": j_best["thr"], "tpr": j_best["tpr"],
                         "fpr": j_best["fpr"]} if j_best else None),
        "f1_best": ({"thr": f_best["thr"], "tpr": f_best["tpr"],
                     "fpr": f_best["fpr"]} if f_best else None),
        "reachable_band": ({"lo": lo_bound, "hi": hi_bound,
                            "n_points": len(reachable)} if reachable else None),
        "selftest": diag,
        "result": "PASS" if ok else "FAIL",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="DNT 阈值扫描 / ROC")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--read", help="读已 dump 的 token JSON，离线复扫")
    src.add_argument("--set", help="现跑模式：评测集 jsonl")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9)
    ap.add_argument("--dump", default=None, help="现跑模式下保存 token 读数")
    ap.add_argument("--load-4bit", action="store_true",
                    help="NF4 量化（3B 用；6GB 卡跑 7B 需 offload，实测不可行）")
    ap.add_argument("--out", default="data/eval/dnt_eval_v1_roc.json")
    args = ap.parse_args(argv)

    if args.read:
        blob = json.loads(Path(args.read).read_text(encoding="utf-8"))
        tokens, meta = blob["tokens"], blob.get("meta", {"source": args.read})
        print(f"离线复扫：{args.read}")
    else:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        rows = [json.loads(l) for l in
                Path(args.set).read_text(encoding="utf-8").splitlines() if l.strip()]
        tok = AutoTokenizer.from_pretrained(args.model)
        if args.load_4bit:
            from transformers import BitsAndBytesConfig
            bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                     bnb_4bit_compute_dtype=torch.float16)
            # 必须 eager：probe_one 要 output_attentions 算 a_void
            model = AutoModelForCausalLM.from_pretrained(
                args.model, quantization_config=bnb, device_map="auto",
                attn_implementation="eager")
            print(f"      4-bit 载入，footprint {model.get_memory_footprint()/1e9:.2f} GB")
        else:
            model = AutoModelForCausalLM.from_pretrained(
                args.model, dtype=torch.float16, attn_implementation="eager")
            model = model.to("cuda" if torch.cuda.is_available() else "cpu")
        model = model.eval()
        tokens, stat = collect_tokens(model, tok, rows, args.layer)
        meta = {"set": args.set, "model": args.model, "layer": args.layer,
                "stat": stat}
        if args.dump:
            out = Path(args.dump)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({"meta": meta, "tokens": tokens},
                                      ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"读数已保存 → {out}")

    rep = analyze(tokens, meta)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n报告 → {out}")
    return 0 if rep["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
