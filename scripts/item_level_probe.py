"""三级粒度检验：token → 数字 → 条目。

背景（`_diag_item.py` 实测）：
  · 一条答案通常只有 1–2 个不同数字，但每个数字跨 3–8 个 token；
  · 同一个数字的首 token 的 Δ≈0.2，末 token 的 Δ≈3.7，**差 16 倍**；
  · 所以按 token 聚合会同时犯两个错：重复计数 + 取到 Δ 最小的位置。

本脚本按真实样本单元重算：
1. **数字级**（item, span）：每个数字一个读数，比较 first / last / max / mean
   —— 用来证明「信号在数字尾部」这个机制
2. **条目级**：每个问答一个判定（max / min / mean 三种聚合）
3. **cluster bootstrap**：按条目重采样，给置信区间

判据：
- 数字级 AUC(d_max) ≥ 0.75
- 数字级 AUC(d_last) ≥ 0.75
- 尾部 − 首部 ≥ 0.15（信号位置成立）
- 条目级 AUC(min) ≥ 0.75（审计视角：最弱的数字决定整条）
- token 级 cluster bootstrap 95% CI 下界 ≥ 0.70
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_eval import auc  # noqa: E402
from threshold_scan import recall_at_fpr, roc_curve, thr_at_fpr  # noqa: E402

# d_* = Δ；f_neg = −future_entropy（越小越像有依据）；v = a_void
DIGIT_SIGNALS = ["d_first", "d_last", "d_max", "d_mean", "f_neg", "v"]


def load(path):
    blob = json.loads(Path(path).read_text(encoding="utf-8"))
    return blob["tokens"], blob.get("meta", {})


def load_rows(path):
    return [json.loads(l) for l in
            Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def digit_level(tokens, rows):
    """每个 (item, span) 一个样本；Δ 取 span 内各 token 的 first/last/max/mean。"""
    g = {}
    for t in tokens:
        g.setdefault((t["item"], t["span"]), []).append(t)
    out = []
    for (i, si), ts in sorted(g.items()):
        r = rows[i]
        num = ts[0]["num"]
        lab = 1 if (r["type"] == "extract" and r["gold"] and num == r["gold"]) else 0
        ds = [t["delta"] for t in ts]
        out.append({
            "item": i, "span": si, "num": num, "n_tok": len(ts),
            "d_first": ds[0], "d_last": ds[-1], "d_max": max(ds),
            "d_mean": sum(ds) / len(ds),
            # 另两个原语的数字级读数：同一位置（数字末 token）
            "f_neg": -ts[-1]["fe"], "v": ts[-1]["a_void"],
            "label": lab, "type": r["type"],
        })
    return out


def item_level(digits, mode):
    """把数字级读数聚合回条目；标签 = 条目内是否存在正例数字。"""
    g = {}
    for d in digits:
        g.setdefault(d["item"], []).append(d)
    ys, ss = [], []
    for _, ds in sorted(g.items()):
        v = [d["d_max"] for d in ds]
        ys.append(1 if any(d["label"] == 1 for d in ds) else 0)
        ss.append({"max": max(v), "min": min(v), "mean": sum(v) / len(v)}[mode])
    return ys, ss


def cluster_boot(groups, fn, n_boot=1000, seed=20261127):
    """按条目有放回重采样，返回 AUC 的 95% CI。fn(样本列表) -> (y, s)。"""
    rng = random.Random(seed)
    keys = list(groups)
    vals = []
    for _ in range(n_boot):
        pick = []
        for _ in keys:
            pick.extend(groups[rng.choice(keys)])
        y, s = fn(pick)
        if 0 < sum(y) < len(y):
            vals.append(auc(y, s))
    vals.sort()
    if not vals:
        return float("nan"), float("nan")
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals))]


def selftest(y, s, a_real):
    """随机基线用 20 seed 分布；单次读数不可作判据。"""
    rnd = []
    for k in range(20):
        r = random.Random(20261127 + k)
        rnd.append(auc(y, [r.random() for _ in y]))
    mean, sd = statistics.mean(rnd), statistics.stdev(rnd)
    rng = random.Random(20261127)
    a_perf = auc(y, [(2.0 if v else 0.0) + rng.random() * 0.01 for v in y])
    checks = [
        ("随机 AUC 均值 ≈ 0.5（20 seed）", abs(mean - 0.5) < 0.08, f"{mean:.3f}±{sd:.3f}"),
        ("真实超出随机 2σ", a_real > mean + 2 * sd, f"{a_real:.3f} > {mean + 2*sd:.3f}"),
        ("完美分数 AUC = 1", a_perf >= 0.999, f"{a_perf:.3f}"),
        ("数字数 ≥ 40", len(y) >= 40, f"{len(y)} 个"),
        ("正负类均 ≥ 8", min(sum(y), len(y) - sum(y)) >= 8,
         f"+{sum(y)}/-{len(y)-sum(y)}"),
    ]
    print("\n=== 判据自检 ===")
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<26} {detail}")
        ok &= bool(cond)
    print(f"  SELFTEST {'PASS' if ok else 'FAIL'}")
    return ok


def run(tok_path, set_path):
    tokens, meta = load(tok_path)
    rows = load_rows(set_path)
    if "span" not in tokens[0]:
        raise SystemExit("dump 缺 span 字段，请先重跑 threshold_scan.py --set ... --dump ...")

    digits = digit_level(tokens, rows)
    dy = [d["label"] for d in digits]
    n_d, pos_d = len(dy), sum(dy)
    items = sorted({d["item"] for d in digits})
    print(f"[1/4] token {len(tokens)} → 数字 {n_d} → 条目 {len(items)}"
          f"（数字级 +{pos_d}/-{n_d-pos_d}）")
    print(f"      meta: {meta.get('model', '?')} L{meta.get('layer', '?')}")
    nt = [d["n_tok"] for d in digits]
    print(f"      每个数字跨 token 数：中位 {statistics.median(nt):.0f}，"
          f"范围 {min(nt)}–{max(nt)}（这就是按 token 计数会重复的原因）")

    # 1) 数字级：验证信号位置
    print("\n[2/4] 数字级 AUC（同一数字内不同位置）")
    da = {}
    for k in DIGIT_SIGNALS:
        a = auc(dy, [d[k] for d in digits])
        da[k] = a
        note = {"d_first": "数字首 token（还没编码完数字）",
                "d_last": "数字末 token",
                "d_max": "数字内最大",
                "d_mean": "数字内平均",
                "f_neg": "−future_entropy（原语 `1`）",
                "v": "a_void（原语 `0`）"}[k]
        print(f"      {k:<8} {a:.4f}   {note}")
    print(f"      尾部 − 首部 = {da['d_last'] - da['d_first']:+.4f}")

    # 2) 条目级
    print("\n[3/4] 条目级 AUC（数字 d_max 再聚合）")
    ia = {}
    for m in ["max", "min", "mean"]:
        y, s = item_level(digits, m)
        a = auc(y, s)
        ia[m] = a
        print(f"      {m:<6} {a:.4f}   n={len(y)} (+{sum(y)}/-{len(y)-sum(y)})")

    # 3) bootstrap
    groups = {}
    for d in digits:
        groups.setdefault(d["item"], []).append(d)

    def fn_digit(sample):
        return [d["label"] for d in sample], [d["d_max"] for d in sample]

    def fn_item(sample):
        return item_level(sample, "min")

    lo_d, hi_d = cluster_boot(groups, fn_digit)
    lo_i, hi_i = cluster_boot(groups, fn_item, seed=20261129)
    print(f"\n[4/4] cluster bootstrap 95% CI（按条目重采样）")
    print(f"      数字级 AUC(d_max) = {da['d_max']:.4f}  [{lo_d:.4f}, {hi_d:.4f}]")
    print(f"      条目级 AUC(min)   = {ia['min']:.4f}  [{lo_i:.4f}, {hi_i:.4f}]")

    # 数字级阈值扫描（d_last：实测最优的单一信号）
    s_last = [d["d_last"] for d in digits]
    pts_d = roc_curve(dy, s_last)
    print("\n      数字级 recall @ FPR（d_last，可直接用于生产）")
    for c in [0.05, 0.10, 0.20, 0.25]:
        print(f"        FPR≤{c:>4.0%}   recall {recall_at_fpr(pts_d, c):>6.1%}   "
              f"thr {thr_at_fpr(pts_d, c):.3f}")
    reach_d = [p for p in pts_d if p["tpr"] >= 0.95 and p["fpr"] <= 0.10]
    print(f"        强约束（recall≥95% 且 FPR≤10%）：{'可行' if reach_d else '不可行'}"
          + (f"（{len(reach_d)} 个点）" if reach_d else ""))

    # 条目级阈值扫描（min 聚合，审计取向：最弱数字决定整条）
    y_i, s_i = item_level(digits, "min")
    pts = roc_curve(y_i, s_i)
    print("\n      条目级 recall @ FPR（min 聚合）")
    for c in [0.10, 0.20, 0.25, 0.30, 0.50]:
        print(f"        FPR≤{c:>4.0%}   recall {recall_at_fpr(pts, c):>6.1%}")
    reach = [p for p in pts if p["tpr"] >= 0.75 and p["fpr"] <= 0.25]
    print(f"        双约束可行：{'是' if reach else '否'}"
          + (f"（{len(reach)} 个点）" if reach else ""))

    ok_self = selftest(dy, [d["d_max"] for d in digits], da["d_max"])

    print("\n=== 判据（数字 / 条目）===")
    checks = [
        ("数字级 AUC(d_max) ≥ 0.75", da["d_max"] >= 0.75, f"{da['d_max']:.3f}"),
        ("数字级 AUC(d_last) ≥ 0.75", da["d_last"] >= 0.75, f"{da['d_last']:.3f}"),
        ("尾部 − 首部 ≥ 0.15", da["d_last"] - da["d_first"] >= 0.15,
         f"{da['d_last'] - da['d_first']:+.3f}"),
        ("条目级 AUC(min) ≥ 0.75", ia["min"] >= 0.75, f"{ia['min']:.3f}"),
        ("数字级强约束可行（95%/10%）", bool(reach_d), f"{len(reach_d)} 个点"),
        ("数字级 CI 下界 ≥ 0.70", lo_d >= 0.70, f"{lo_d:.3f}"),
        ("判据自检通过", ok_self, "见上"),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<26} {detail}")
        ok &= bool(cond)
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="数字 / 条目级聚合检验")
    ap.add_argument("--read", default="data/eval/dnt_eval_v1_tokens.json")
    ap.add_argument("--set", default="data/eval/dnt_eval_v1.jsonl")
    args = ap.parse_args(argv)
    return run(args.read, args.set)


if __name__ == "__main__":
    sys.exit(main())
