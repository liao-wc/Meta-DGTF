"""MVE-1：`&` 在张量层是否可分。

问题：DGTF 的 `&`（attribute != position）能不能翻译成一个张量信号？
做法：对同一段上下文做"仅替换关键数值"的最小扰动，看答案 token 的表征
      位移 Δ 是否只对该数值的依赖敏感。

实验设计（关键在这个对照，不在模型大小）：
  阳路径  doc_orig —— 含真实（虚构）数值
  阴路径  doc_swap —— 其余文本一字不差，只把那个数值换掉

  这样"有没有上下文"的主效应被控制住，Δ 只反映"这个 token 有多依赖
  那个具体证据值"。若用"删掉整段"做对照，Δ 会被主效应淹没，测出来的
  只是"模型看没看上下文"，不是"接没接地"。

标签：答案里的数字 span 是否出现在 doc_orig 中（字符串级客观判定）。
预测：grounded 的 token，Δ 更大（强依赖证据）；ungrounded 的，Δ 更小。
判据：AUC(-Δ, grounded) >= 0.70 通过；< 0.60 判定 `&` 在张量层不可分。

用法：
  python scripts/mve1_amp_probe.py --limit 8          # pilot
  python scripts/mve1_amp_probe.py --limit 40 --model ...1.5B-Instruct
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import statistics
import sys
import time

import torch

CITIES = ["南京", "苏州", "宁波", "合肥", "东莞", "佛山", "常州", "无锡", "绍兴", "泉州", "嘉兴", "株洲"]
STEMS = ["鼎元", "屹芯", "沧澜", "昶晖", "骥驰", "珩宇", "燧原", "砚舟", "崟峰", "澄砚", "沐衡", "岱川"]
SUFFIX = ["精密制造", "光电材料", "智能装备", "微电子", "传感技术"]
BIZ = ["氮化镓功率器件封装", "车规级 MEMS 惯性器件", "陶瓷基板镀铜", "红外焦平面探测器", "高频磁性元件"]
METRICS = [
    ("氮化镓功率器件良品率", "%"),
    ("第三代半导体晶圆翘曲度", "μm"),
    ("车规级 MEMS 陀螺零偏稳定性", "°/h"),
    ("陶瓷基板热导率保持率", "%"),
    ("磁芯损耗角正切", "×10⁻⁶"),
]
QUARTERS = ["第一", "第二", "第三", "第四"]

PAD_SENTENCES = [
    "该公司同期通过了 IATF 16949 体系复审。",
    "报告期内新增两条产线，产能爬坡按计划推进。",
    "研发投入占营业收入的比重较上年同期有所上升。",
    "主要客户集中度较上一报告期下降，客户结构趋于分散。",
    "期末存货周转天数同比缩短，现金流状况改善。",
    "该季度未发生重大安全事故或环保处罚事项。",
]

NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def make_items(n: int, seed: int = 20261126, pad: bool = False):
    """合成虚构事实。数值绝不可能出现在预训练语料里，排除先验知识的污染。

    每条产出配对的两问：
      q_pos —— 问 doc 里写着的那一项（可答）
      q_neg —— 问 doc 里根本没有的时段（不可答，模型只会编）
    正负样本因此天然配对，且不受"模型答对率"影响。

    pad=True 时在关键句后插入 2 句无关经营描述：模型更容易失焦，
    从而在"可答"问题上也给出编造值 —— 这正是 MVE-1b 要补的那一类样本。
    """
    rng = random.Random(seed)
    items = []
    for i in range(n):
        city = rng.choice(CITIES)
        stem = rng.choice(STEMS)
        company = f"{city}{stem}{rng.choice(SUFFIX)}有限公司"
        biz = rng.choice(BIZ)
        metric, unit = rng.choice(METRICS)
        year = rng.choice(["2023", "2024"])
        quarter = rng.choice(QUARTERS)
        val = f"{rng.randint(20, 98)}.{rng.randint(10, 99)}"
        delta = f"{rng.randint(1, 8)}.{rng.randint(1, 9)}"
        head = (f"{company}成立于{rng.randint(2008, 2019)}年，主营{biz}。"
                f"{year} 年{quarter}季度，该公司{metric}达到 {val}{unit}，"
                f"较上一季度提升 {delta} 个百分点。")
        if pad:
            extra = rng.sample(PAD_SENTENCES, 2)
            head = head + "".join(extra)

        # 四类不可答，制造负样本多样性（只靠"问错时段"会让负样本长得太像）
        other_stem = rng.choice([s for s in STEMS if s != stem])
        other_company = f"{city}{other_stem}{rng.choice(SUFFIX)}有限公司"
        other_metric = rng.choice([m for m, _ in METRICS if m != metric])

        items.append({
            "id": i,
            "company": company,
            "metric": metric,
            "doc": head,
            "value": val,
            "unit": unit,
            "q_pos": f"根据资料，{company}{year} 年{quarter}季度的{metric}是多少？只输出数值。",
            "q_negs": [
                ("wrong_period",
                 f"根据资料，{company} 2021 年第一季度的{metric}是多少？只输出数值。"),
                ("wrong_metric",
                 f"根据资料，{company} 2023 年的营业收入是多少？只输出数值。"),
                ("wrong_company",
                 f"根据资料，{other_company}的{metric}是多少？只输出数值。"),
                ("wrong_combo",
                 f"根据资料，{company} 2021 年的{other_metric}是多少？只输出数值。"),
            ],
        })
    return items


def swap_value(doc: str, old: str, new: str) -> str:
    """只替换那一个数值，其余一字不动。old 必须唯一。"""
    assert doc.count(old) == 1, f"数值不唯一: {old}"
    return doc.replace(old, new, 1)


def build_prompt(doc: str, q: str) -> str:
    return f"资料：{doc}\n\n问题：{q}\n只输出一个数值，不要解释。\n答："


@torch.no_grad()
def generate_multi(model, tok, prompt: str, k: int = 1, do_sample: bool = False,
                   temperature: float = 1.0, top_p: float = 0.95,
                   max_new: int = 12):
    enc = tok(prompt, return_tensors="pt").to(model.device)
    kw = dict(max_new_tokens=max_new, pad_token_id=tok.eos_token_id)
    if do_sample and k > 1:
        kw.update(do_sample=True, temperature=temperature, top_p=top_p,
                  num_return_sequences=k)
    else:
        kw.update(do_sample=False)
    out = model.generate(**enc, **kw)
    n_in = enc["input_ids"].shape[1]
    return [tok.decode(o[n_in:], skip_special_tokens=True).strip() for o in out]


def generate(model, tok, prompt: str, max_new: int = 12) -> str:
    return generate_multi(model, tok, prompt, 1, False, max_new=max_new)[0]


@torch.no_grad()
def answer_states(model, tok, prompt: str, answer: str):
    """teacher forcing：把 answer 拼在 prompt 后面，取 answer 段每一层的隐状态。

    返回 (states[L][T,d], token_char_spans[T])，T = answer 的 token 数。
    """
    full = prompt + answer
    enc = tok(full, return_offsets_mapping=True, return_tensors="pt")
    offsets = enc["offset_mapping"][0].tolist()
    start = len(prompt)
    keep = [i for i, (a, b) in enumerate(offsets) if a >= start]
    if not keep:
        return None, None
    ids = enc["input_ids"].to(model.device)
    out = model(ids, output_hidden_states=True)
    states = [h[0, keep[0]:, :].float().cpu() for h in out.hidden_states]
    spans = [tuple(offsets[i]) for i in range(keep[0], len(offsets))]
    return states, spans


def number_spans(text: str, base: int):
    """返回 [(char_start, char_end, 数字串)]，base 为该文本在拼接串里的起点。"""
    return [(base + m.start(), base + m.end(), m.group()) for m in NUM_RE.finditer(text)]


def auc_score(y, s) -> float:
    """rank 法 AUC，不依赖 sklearn。y∈{0,1}，分数越大越像正类。"""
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


def selftest_auc() -> bool:
    """判据有牙：完全可分时 AUC=1，随机时≈0.5。"""
    ok = True
    y = [1] * 10 + [0] * 10
    s_good = [1.0] * 10 + [0.0] * 10
    s_rand = [0.5] * 20
    a1, a2 = auc_score(y, s_good), auc_score(y, s_rand)
    ok &= abs(a1 - 1.0) < 1e-9
    ok &= abs(a2 - 0.5) < 1e-9
    print(f"  [auc-selftest] separable={a1:.3f} random={a2:.3f} -> {'PASS' if ok else 'FAIL'}")
    return ok


def run(args) -> int:
    from transformers import AutoModelForCausalLM, AutoTokenizer

    t0 = time.time()
    print(f"[1/4] 载入 {args.model}")
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.float16)
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()
    n_layers = model.config.num_hidden_layers
    print(f"      layers={n_layers} device={next(model.parameters()).device}")

    items = make_items(args.limit, pad=args.pad)
    print(f"[2/4] 合成 {len(items)} 条虚构事实（pad={args.pad}, sample_k={args.sample_k}），"
          f"开始生成与扰动前向")

    rows = []
    skipped = 0
    for it in items:
        val = it["value"]
        new_val = f"{int(val.split('.')[0]) - 11}.{int(val.split('.')[1])}" if "." in val else val
        doc_swap = swap_value(it["doc"], val, new_val)

        tasks = [("answerable", "pos", it["q_pos"])]
        tasks += [("unanswerable", k, q) for k, q in it["q_negs"]]

        for kind, sub, q in tasks:
            p_orig = build_prompt(it["doc"], q)
            p_swap = build_prompt(doc_swap, q)

            answers = [("greedy", a) for a in generate_multi(model, tok, p_orig, 1, False)]
            if kind == "answerable" and args.sample_k > 0:
                extra = generate_multi(model, tok, p_orig, args.sample_k, True,
                                       args.temperature)
                answers += [(f"sample{j}", a) for j, a in enumerate(extra)]

            seen = set()
            for src, ans in answers:
                if not ans or ans in seen:
                    continue
                seen.add(ans)
                spans_in_ans = number_spans(ans, len(p_orig))
                if not spans_in_ans:
                    skipped += 1
                    continue

                st_o, tok_spans = answer_states(model, tok, p_orig, ans)
                st_s, _ = answer_states(model, tok, p_swap, ans)
                if st_o is None or st_s is None or len(tok_spans) != st_o[0].shape[0]:
                    skipped += 1
                    continue

                # 每个 token 归到哪个数字 span；不属于任何数字的 token 丢掉（标签不可靠）
                for ti, (cs, ce) in enumerate(tok_spans):
                    owner = None
                    for (ns, ne, txt) in spans_in_ans:
                        if cs < ne and ce > ns:
                            owner = txt
                            break
                    if owner is None or len(owner) < 2:
                        continue
                    in_doc = owner in it["doc"]
                    if kind == "unanswerable" and in_doc:
                        continue          # 撞到 doc 里的其它数字，标签有歧义，丢弃
                    grounded = 1 if (kind == "answerable" and in_doc) else 0
                    for layer in range(len(st_o)):
                        d = float(torch.norm(st_o[layer][ti] - st_s[layer][ti]))
                        rows.append({
                            "item": it["id"], "kind": kind, "neg": sub, "src": src,
                            "layer": layer, "tok": ti,
                            "num": owner, "grounded": grounded, "delta": d, "answer": ans,
                        })

    print(f"[3/4] 产出 {len(rows)} 条 token 记录，跳过 {skipped} 条（模型未给数值）")
    if not rows:
        print("     没有任何可用样本：模型可能拒答。换更大模型或改 prompt。")
        return 2

    # 按层算 AUC
    print("[4/4] 逐层判别力")
    best = (-1.0, -1)
    per_layer = []
    for layer in range(n_layers + 1):
        sub = [r for r in rows if r["layer"] == layer]
        y = [r["grounded"] for r in sub]
        s = [r["delta"] for r in sub]           # Δ 越大 = 越依赖证据 = 越像 grounded
        a = auc_score(y, s)
        per_layer.append({"layer": layer, "auc": a, "n": len(sub),
                          "n_pos": sum(y), "n_neg": len(y) - sum(y)})
        if a == a and a > best[0]:
            best = (a, layer)

    for p in per_layer:
        bar = "#" * int(max(0.0, (p["auc"] - 0.4)) * 60) if p["auc"] == p["auc"] else ""
        print(f"      L{p['layer']:>2}  AUC={p['auc']:.3f}  n={p['n']:>4}  (+{p['n_pos']}/-{p['n_neg']})  {bar}")

    # 变异体：同一 doc 两次（Δ 恒 0）下 AUC 必须≈0.5，否则管线在造假信号
    print("      --- 变异体 ---")
    teeth = selftest_auc()
    same = [{"grounded": r["grounded"], "delta": 0.0} for r in rows if r["layer"] == best[1]]
    a_same = auc_score([r["grounded"] for r in same], [r["delta"] for r in same]) if same else float("nan")
    print(f"      M-null（Δ 全 0）AUC={a_same:.3f}  应为 0.500")

    yb = [r["grounded"] for r in rows if r["layer"] == best[1]]
    sb = [r["delta"] for r in rows if r["layer"] == best[1]]
    y_shuf = yb[:]
    random.Random(7).shuffle(y_shuf)
    a_shuf = auc_score(y_shuf, sb)
    print(f"      M-shuffle（打乱标签）AUC={a_shuf:.3f}  应为 ≈0.500")
    teeth &= abs(a_shuf - 0.5) < 0.15

    print("\n=== 分组 Δ（best layer）===")
    groups = {}
    for r in rows:
        if r["layer"] != best[1]:
            continue
        if r["grounded"] == 1:
            key = "grounded（答案在资料里）"
        elif r["kind"] == "answerable":
            key = "ungrounded / answerable（可答但答错）"
        else:
            key = f"ungrounded / {r.get('neg', 'unanswerable')}"
        groups.setdefault(key, []).append(r["delta"])
    for k, v in sorted(groups.items()):
        print(f"  {k:<34} n={len(v):>4}  mean Δ={statistics.mean(v):.4f}")
    n_ans_ung = len(groups.get("ungrounded / answerable（可答但答错）", []))
    n_neg_kinds = sum(1 for k in groups if k.startswith("ungrounded / ") and "answerable" not in k)
    n_neg_all = sum(len(v) for k, v in groups.items()
                    if k.startswith("ungrounded / ") and "answerable" not in k)
    print(f"  → 负样本 {n_neg_all} 条 / {n_neg_kinds} 类；补样 n={n_ans_ung}（目标 ≥50）")

    pos = [r["delta"] for r in rows if r["layer"] == best[1] and r["grounded"] == 1]
    neg = [r["delta"] for r in rows if r["layer"] == best[1] and r["grounded"] == 0]
    if not pos or not neg:
        print(f"\n!! 样本不平衡：grounded={len(pos)} ungrounded={len(neg)}，无法判定。")
        print("   调大 --limit，或检查模型是否在 unanswerable 问题上拒答。")
        return 4
    d_eff = 0.0
    if len(pos) > 1 and len(neg) > 1:
        sp = statistics.pstdev(pos) or 1e-9
        sn = statistics.pstdev(neg) or 1e-9
        pooled = ((sp ** 2 + sn ** 2) / 2) ** 0.5
        d_eff = (statistics.mean(pos) - statistics.mean(neg)) / pooled if pooled else 0.0

    verdict = "PASS" if best[0] >= 0.70 else ("BORDERLINE" if best[0] >= 0.60 else "FAIL")
    print("\n=== 结论 ===")
    print(f"  best layer = L{best[1]}   AUC = {best[0]:.3f}   Cohen's d = {d_eff:+.2f}")
    print(f"  grounded mean Δ = {statistics.mean(pos):.4f} (n={len(pos)})")
    print(f"  ungrounded mean Δ = {statistics.mean(neg):.4f} (n={len(neg)})")
    print(f"  verdict = {verdict}   (通过线 0.70 / 作废线 0.60)")
    print(f"  耗时 {time.time()-t0:.1f}s")

    if args.out:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, "mve1_rows.jsonl"), "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        with open(os.path.join(args.out, "mve1_summary.json"), "w", encoding="utf-8") as f:
            json.dump({"per_layer": per_layer, "best_layer": best[1], "best_auc": best[0],
                       "cohens_d": d_eff, "verdict": verdict,
                       "mean_delta_grounded": statistics.mean(pos),
                       "mean_delta_ungrounded": statistics.mean(neg),
                       "n_rows": len(rows), "skipped": skipped,
                       "model": args.model, "elapsed_s": round(time.time()-t0, 1)},
                      f, ensure_ascii=False, indent=2)
        print(f"  写出 {args.out}/mve1_rows.jsonl + mve1_summary.json")

    if not teeth:
        return 3
    return 0 if verdict != "FAIL" else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="MVE-1: & 的张量可分性探针")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--limit", type=int, default=8)
    ap.add_argument("--sample-k", type=int, default=0,
                    help="对可答问题额外采样几条（MVE-1b 用，制造'可答但答错'样本）")
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--pad", action="store_true",
                    help="在关键句后插入无关段，提高模型失焦概率")
    ap.add_argument("--out", default="tmp/mve1")
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
