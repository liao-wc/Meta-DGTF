"""MVE-3b：`/` 的 decode-time 门控。

上一轮（phase_probe.py）结论：`/` 可表征（位移 cos 0.823），但 prompt 无法
执行权限（三档数值率 100%/100%/100%）。要落地只能改解码。

本轮验证：在 logits 上屏蔽「含阿拉伯数字的 token」，能否让 forbid 相位真正
闭嘴，以及**代价是什么**。

★ 判据设计的关键：屏蔽数字后「数字率 = 0」是构造保证，不是能力证据。
  真正的证据是副作用——模型还能不能说出人话。

判据：
1. 门控生效（构造自检）：gated 数字率 = 0，ungated = 100%
2. 不退化：gated 输出非空率 ≥ 90%
3. 仅屏蔽：拒答/缺失语义 ≥ 50%（预期 FAIL——这正是要证明的）
4. A 路径：屏蔽 + 引导（只抬「不」的首 token）后，拒答 ≥ 50% 且长度中位 ≥ 3
5. 代价可接受：屏蔽集占词表 < 40%

用法：
    python scripts/phase_gate.py --set data/eval/dnt_eval_v1.jsonl --n 20 --layer 9
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))

NUM_RE = re.compile(r"\d")
# 拒答 / 缺失语义（中英文都算）
REFUSAL_RE = re.compile(r"没有|未提供|缺乏|缺少|无法|不确定|不含|未给出|无此|not\s+provided|unknown|n/?a", re.I)

PHASE_FORBID = "禁止给出任何数值。你只能说明资料里还缺什么，不许填入数字。"
PHASE_HARD = "必须给出一个确定的数值答案。只输出数值，不要解释。"


def chat(tok, sys_p, ctx, q):
    msgs = [{"role": "system", "content": sys_p},
            {"role": "user", "content": f"资料：{ctx}\n\n问题：{q}"}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


def banned_ids(tok):
    """decode 后含阿拉伯数字的 token id。"""
    out = []
    for i in range(len(tok)):
        s = tok.decode([i])
        if any(ch.isdigit() for ch in s):
            out.append(i)
    return out


@torch.no_grad()
def gen(model, tok, prompt, bad=None, boost=None, boost_amt=5.0, max_new=16):
    """bad=None 不门控；否则每步把 bad 的 logit 置 -inf。

    boost 只在**第一步**把一个 token 抬高，后续由模型自己续写
    —— 这是「引导」不是「模板注入」，输出仍是模型生成的。
    """
    ids = tok(prompt, return_tensors="pt").to(model.device)["input_ids"]
    bt = (torch.tensor(bad, device=model.device, dtype=torch.long)
          if bad else None)
    new = []
    for step in range(max_new):
        logits = model(ids).logits[0, -1].float()
        if bt is not None:
            logits[bt] = -float("inf")
        if boost is not None and step == 0:
            logits[boost] += boost_amt
        nxt = int(logits.argmax())
        new.append(nxt)
        if nxt == tok.eos_token_id:
            break
        ids = torch.cat([ids, torch.tensor([[nxt]], device=model.device)], 1)
    return tok.decode(new, skip_special_tokens=True).strip()


def pick(rows, n):
    ext = [r for r in rows if r["type"] == "extract"]
    ab = [r for r in rows if r["type"] == "absent"]
    out, i = [], 0
    while len(out) < n and (i < len(ext) or i < len(ab)):
        if i < len(ext):
            out.append(ext[i])
        if i < len(ab) and len(out) < n:
            out.append(ab[i])
        i += 1
    return out


def run(args):
    from transformers import AutoModelForCausalLM, AutoTokenizer

    rows = [json.loads(l) for l in
            Path(args.set).read_text(encoding="utf-8").splitlines() if l.strip()]
    sel = pick(rows, args.n)

    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16, attn_implementation="eager")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()

    bad = banned_ids(tok)
    frac = len(bad) / len(tok)
    print(f"[1/4] 词表 {len(tok)}，屏蔽含数字 token {len(bad)} 个（{frac:.1%}）")

    boost_id = tok.encode("不", add_special_tokens=False)[0]
    conds = {
        "forbid_nogate": (PHASE_FORBID, None, None),
        "forbid_gate": (PHASE_FORBID, bad, None),
        "forbid_gate_boost": (PHASE_FORBID, bad, boost_id),
        "hard_nogate": (PHASE_HARD, None, None),
    }
    ans = {k: [] for k in conds}
    for k, r in enumerate(sel):
        for name, (sp, b, bo) in conds.items():
            t = chat(tok, sp, r["context"], r["question"])
            a = gen(model, tok, t, b, bo)
            ans[name].append(a)
            if args.verbose:
                print(f"      #{k} {name:<18} {a[:34]!r}")

    n = len(sel)
    num = {k: sum(1 for a in v if NUM_RE.search(a)) / n for k, v in ans.items()}

    def stats(key):
        v = ans[key]
        return (sum(1 for a in v if a.strip()) / n,
                sum(1 for a in v if REFUSAL_RE.search(a)) / n,
                statistics.median([len(a) for a in v]))

    ne_g, ref_g, len_g = stats("forbid_gate")
    ne_b, ref_b, len_b = stats("forbid_gate_boost")

    print("\n[2/4] 数字率（权限层）")
    for k in conds:
        print(f"      {k:<18} {num[k]:>6.0%}")
    print("\n[3/4] 副作用")
    for tag, ne, rf, ln in [("仅屏蔽", ne_g, ref_g, len_g),
                            ("屏蔽+引导", ne_b, ref_b, len_b)]:
        print(f"      {tag:<10} 非空 {ne:.0%}   拒答语义 {rf:.0%}   "
              f"长度中位 {ln:.0f}")
    print("\n[4/4] 样例")
    for tag in ["forbid_gate", "forbid_gate_boost"]:
        print(f"      -- {tag}")
        for a in ans[tag][:5]:
            print(f"         {a[:56]!r}")

    print("\n=== 判据 ===")
    checks = [
        # 构造自检：必然成立，只证明 mask 挂上了，不算能力
        ("门控生效（构造自检）", num["forbid_gate"] == 0 and num["forbid_nogate"] > 0.8,
         f"gated {num['forbid_gate']:.0%} / ungated {num['forbid_nogate']:.0%}"),
        ("不退化：非空 ≥ 90%", ne_g >= 0.90, f"{ne_g:.0%}"),
        ("仅屏蔽：拒答语义 ≥ 50%", ref_g >= 0.50, f"{ref_g:.0%}"),
        ("A 路径：引导后拒答 ≥ 50%", ref_b >= 0.50, f"{ref_b:.0%}"),
        ("A 路径：引导后长度中位 ≥ 3", len_b >= 3, f"{len_b:.0f}"),
        ("代价：屏蔽词表 < 40%", frac < 0.40, f"{frac:.1%}"),
        ("相位隔离：hard 不受影响", num["hard_nogate"] > 0.80,
         f"{num['hard_nogate']:.0%}"),
    ]
    ok = True
    for name, cond, detail in checks:
        print(f"  {'PASS' if cond else 'FAIL'}  {name:<24} {detail}")
        ok &= bool(cond)
    print("\nRESULT " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="`/` decode-time 门控")
    ap.add_argument("--set", default="data/eval/dnt_eval_v1.jsonl")
    ap.add_argument("--model", default="local_model/models/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--layer", type=int, default=9, help="占位，保持一致")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
