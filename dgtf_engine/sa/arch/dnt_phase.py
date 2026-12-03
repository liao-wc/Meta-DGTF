# -*- coding: utf-8 -*-
"""DNT 五原语 · SA 执行面软件代理（2026-11-27）

把 DNT（`scripts/dnt_skeleton.py` + `docs/DNT_验证总览_20261126.md`）的五个
张量原语，落成 **SA 控制面可直接调用的软件代理**。不是张量实现，不训练权重：

| 原语 | 张量定义（实验） | 这里的可计算代理 |
|---|---|---|
| `&` Dual Stream | Δ=‖h⁺−h⁻‖，数字级 AUC 0.998 | 答案主张 vs 检索证据的**支撑度分歧** |
| `0` Void Slot | a_void=1−max_weight，AUC 0.73 | 无证据 → `undecided`（不编造） |
| `1` Commit Head | future_entropy，v1 上 0.47 | 三态 `commit/pending/undecided` |
| `ing` 循环 | 新颖性饱和，首命中 1.0–1.2 轮 / 饱和 4.2–4.8 轮 | 连续 N 轮无新证据即停 |
| `/` 相位 | 正向许可 3B 上 −70pp 编造 | 相位化「许可悬置」system 前缀 |

**红线**：
1. 不改 `contracts.LAYERS`（11 层是判据红线）；本模块只作为 **L5 的可选执行形状**。
2. 纯函数、无副作用、不写历史、不写 outputs/、不调 LLM。
3. `DNT_SA=1` 才启用；默认关，保证 32 个 chat parity golden case 逐字不变。
4. 三条红线照旧：记忆只影响调度不影响答案 / 缺项写 undecided / 败方悬置冲突全留痕。

用法（L5 里）：
    from dgtf_super_agent.src.dgtf_arch import dnt_phase
    plan = dnt_phase.plan(task, evidence, cfg={"max_rounds": 3})
    meta["dnt"] = dnt_phase.trace(plan)   # 只进 meta，不改 answer
"""
from __future__ import annotations

import hashlib
import os
import re
from typing import Any, Iterable

# 三态（与引擎三态判定同口径）
ST_COMMIT = "commit"
ST_PENDING = "pending"
ST_UNDECIDED = "undecided"

# 相位：实测 3B 上「许可」与「禁止」等价（各 −70pp），许可措辞更稳
PHASE_FORBID = "forbid"
PHASE_SOFT = "soft"
PHASE_HARD = "hard"
PHASE_PREFIX = {
    PHASE_SOFT: "你可以说不知道。资料不足时直接回答「不确定」，不必勉强给数值。",
    PHASE_HARD: "必须给出确定的数值答案。只输出数值，不要解释。",
    PHASE_FORBID: "禁止给出任何数值。你只能说明资料里还缺什么，不许填入数字。",
}

DEFAULT_MAX_ROUNDS = 3
DEFAULT_NOVELTY_PATIENCE = 2


def enabled() -> bool:
    v = str(os.getenv("DNT_SA", "0")).strip().lower()
    return v not in ("0", "false", "off", "no")


def _hash(s: str) -> str:
    return hashlib.sha256(str(s or "").encode("utf-8", "replace")).hexdigest()[:12]


def _evidence_texts(evidence: Iterable[Any]) -> list[str]:
    out = []
    for e in evidence or []:
        if isinstance(e, str):
            out.append(e)
        elif isinstance(e, dict):
            out.append(str(e.get("claim") or e.get("content")
                           or e.get("text") or e.get("summary") or ""))
        else:
            out.append(str(e))
    return [x for x in out if x.strip()]


_Q_TAIL = re.compile(
    r"(是多少|是什么|怎么[样办]|为什么|哪些|哪个|多少|几|吗|呢|吧|啊|[?？。！!]+)$")


def _terms(text: str) -> list[str]:
    """中文问句去疑问尾再切词——'激活参数是多少' → '激活参数'。"""
    s = str(text or "").lower().strip()
    for _ in range(3):  # 可能叠着「是多少？」
        s2 = _Q_TAIL.sub("", s).strip()
        if s2 == s:
            break
        s = s2
    return [w for w in re.split(r"[\s,，。；;、:：]+", s) if len(w) >= 2]


def support(task: str, evidence: Iterable[Any]) -> dict:
    """`&` + `0`：证据对任务词的覆盖度与留白程度。

    返回 support∈[0,1]、terms、matched；support=0 意味着应当走 undecided。
    """
    ts = _terms(task)
    docs = _evidence_texts(evidence)
    if not ts or not docs:
        return {"support": 0.0, "terms": ts, "matched": [], "n_docs": len(docs)}
    hits = []
    for d in docs:
        low = d.lower()
        n = sum(1 for t in ts if t[:24] in low)
        if n:
            hits.append((n / len(ts), d[:120]))
    hits.sort(reverse=True)
    support = round(sum(x[0] for x in hits[:3]) / min(3, len(hits)), 4) if hits else 0.0
    return {"support": support, "terms": ts,
            "matched": [d for _, d in hits[:3]], "n_docs": len(docs)}


def decide(task: str, evidence: Iterable[Any], *, tau_commit: float = 0.55,
           tau_pending: float = 0.20) -> dict:
    """`1` Commit Head：三态决策，缺项写 undecided，不编造。"""
    s = support(task, evidence)
    v = s["support"]
    if v >= tau_commit:
        state = ST_COMMIT
    elif v >= tau_pending:
        state = ST_PENDING
    else:
        state = ST_UNDECIDED
    return {"state": state, "support": v, "evidence": s}


def novelty_stop(history: list[dict], *, patience: int = DEFAULT_NOVELTY_PATIENCE) -> dict:
    """`ing`：连续 patience 轮无新证据即停（首命中后不必跑满轮数）。"""
    seen, last_new, new_n = set(), -1, 0
    for i, h in enumerate(history or []):
        sig = str(h.get("signature") or h.get("evidence") or "")
        key = _hash(sig)
        if key not in seen:
            seen.add(key)
            last_new, new_n = i, new_n + 1
    stopped = bool(history) and (len(history) - 1 - last_new) >= max(1, int(patience))
    return {"stop": stopped, "rounds": len(history or []),
            "new_signals": new_n, "last_new_at": last_new,
            "patience": int(patience)}


def phase_prompt(task: str, evidence: Iterable[Any], *, phase: str | None = None) -> str:
    """`/`：按支撑度选相位。有证据用 hard，缺证据用 soft（许可悬置）。

    ★ 不返回 forbid：实测负向禁止在 1.5B 上仅 +15pp、正向许可 +75pp，
      3B 上两者持平但许可措辞更稳。负向权限留作可选项，不作默认。
    """
    if phase is None:
        phase = PHASE_HARD if support(task, evidence)["support"] >= 0.55 else PHASE_SOFT
    p = PHASE_PREFIX.get(phase, PHASE_PREFIX[PHASE_SOFT])
    return f"{p}\n\n{task}"


def broadcast_all(evidence: Iterable[Any], *, n_slots: int = 4,
                  layers: Iterable[str] | None = None) -> dict:
    """`(all)` Broadcast Bottleneck 的软件代理。

    张量版：latent slots 汇聚全序列，cross-attn 权重即 provenance，
            输出 `h + broadcast` —— 理由与内容同源。
    这里：把多路证据压进有限槽位，每槽携带来源与权重；**provenance 与答案
          一起返回**（同源），不另开旁路。不调 LLM、不改任何外部状态。

    边界：这是形状代理，不是 attention 实现；n_slots 少于证据数时会丢信息，
    丢掉的部分必须进 conflicts（败方悬置全留痕）。
    """
    docs = _evidence_texts(evidence)
    n = max(1, int(n_slots or 4))
    names = list(layers or [f"L{i}" for i in range(len(docs))])
    slots = []
    for i in range(n):
        if i >= len(docs):
            break
        txt = docs[i]
        # 权重 = 该证据的信息量代理（长度 + 唯一词数），归一化在下面统一做
        words = set(_terms(txt))
        weight = round(len(txt) ** 0.5 + len(words), 4)
        slots.append({"slot": i, "layer": names[i] if i < len(names) else "?",
                      "claim": txt[:200], "weight_raw": weight})
    total = sum(s["weight_raw"] for s in slots) or 1.0
    for s in slots:
        s["provenance_weight"] = round(s["weight_raw"] / total, 4)
        s.pop("weight_raw", None)
    dropped = [{"status": "suspended", "claim": d[:160]}
               for d in docs[n:]]  # 超出槽位的证据不许静默丢失
    rowsum = round(sum(s["provenance_weight"] for s in slots), 4)
    return {"slots": slots, "n_slots": n, "n_evidence": len(docs),
            "rowsum": rowsum, "provenance_same_source": True,
            "dropped": dropped}


def trace(plan: dict) -> dict:
    """把决策留痕压成可审计的 meta 片段（不进 answer，不改输出文本）。"""
    return {
        "schema": "dnt_phase_trace_v1",
        "state": plan.get("state", ST_UNDECIDED),
        "support": plan.get("support", 0.0),
        "phase": plan.get("phase", PHASE_SOFT),
        "ing": plan.get("ing", {}),
        "amp": plan.get("amp", {}),
        "void": plan.get("void", {}),
        "all": plan.get("all", {}),
        "conflicts": plan.get("conflicts", []),
        "task_hash": _hash(plan.get("task", "")),
    }


def plan(task: str, evidence: Iterable[Any], *, cfg: dict | None = None) -> dict:
    """五原语一次编排。纯函数，不改任何外部状态。"""
    c = dict(cfg or {})
    d = decide(task, evidence,
               tau_commit=float(c.get("tau_commit", 0.55)),
               tau_pending=float(c.get("tau_pending", 0.20)))
    s = d["evidence"]
    phase = PHASE_HARD if d["state"] == ST_COMMIT else PHASE_SOFT
    hist = list(c.get("history") or [])
    patience = c.get("patience")
    if patience is None:
        patience = DEFAULT_NOVELTY_PATIENCE
    ing = novelty_stop(hist, patience=int(patience))
    # ★ 败方悬置冲突全留痕：matched 里未被采纳的候选也是审计读数
    losers = [{"status": "suspended", "claim": x[:160]} for x in s["matched"][1:]]
    # `(all)` 广播瓶颈：多路证据汇聚 + provenance 同源
    bc = broadcast_all(list(_evidence_texts(evidence)),
                       n_slots=int(c.get("n_slots", 4)),
                       layers=c.get("layers"))
    conflicts = losers + bc["dropped"]

    return {
        "task": str(task or ""),
        "state": d["state"],
        "support": d["support"],
        "phase": phase,
        "amp": {"delta_proxy": s["support"], "n_docs": s["n_docs"],
                "terms": s["terms"]},
        "void": {"a_void_proxy": round(1.0 - s["support"], 4),
                 "undecided": d["state"] == ST_UNDECIDED},
        "ing": ing,
        "all": bc,
        "conflicts": conflicts,
        "prompt": phase_prompt(task, evidence, phase=phase),
    }


if __name__ == "__main__":
    import json
    p = plan("Qwen3.6-35B-A3B 的激活参数是多少？",
             ["Qwen3.6-35B-A3B 是 35B 总参数、3B 激活参数的 MoE 模型。"])
    print(json.dumps(trace(p), ensure_ascii=False, indent=2))
