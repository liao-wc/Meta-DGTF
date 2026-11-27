# -*- coding: utf-8 -*-
"""已训练 LoRA 适配器池（只读盘点 + 按角色选臂，不改引擎主文件）。

判官/自检适配器已存在但未全部纳入调度。本模块提供真实目录扫描、
角色归类与确定性/UCB 选择；是否加载仍由 8772 服务与配置决定。
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SFT = ROOT / "llm_sft"
STATS = ROOT / "dgtf_memory" / "adapter_pool_stats.json"
ROLE_PREFIX = {
    "judge": "adapter_dgtf_judge_",
    "selfcheck": "adapter_dgtf_selfcheck_",
    "stage": "adapter_dgtf_stage",
    "generic": "adapter_qwen",
    "deepseek": "adapter_deepseek",
}


def _role(name: str) -> str:
    for role, prefix in ROLE_PREFIX.items():
        if name.startswith(prefix):
            return role
    return "other"


def scan() -> list:
    """返回真正可用（配置+权重齐全）的适配器清单。"""
    out = []
    if not SFT.is_dir():
        return out
    for d in sorted(SFT.iterdir()):
        if not d.is_dir() or not d.name.startswith("adapter_"):
            continue
        cfg = d / "adapter_config.json"
        weights = d / "adapter_model.safetensors"
        if not cfg.is_file() or not weights.is_file():
            continue
        try:
            meta = json.loads(cfg.read_text(encoding="utf-8")) or {}
        except Exception:
            meta = {}
        out.append({
            "id": d.name,
            "role": _role(d.name),
            "path": str(d),
            "base_model": str(meta.get("base_model_name_or_path") or ""),
            "rank": meta.get("r"),
            "weight_bytes": weights.stat().st_size,
            "has_tokenizer": (d / "tokenizer.json").is_file(),
        })
    return out


def _load_stats() -> dict:
    try:
        if STATS.is_file():
            return json.loads(STATS.read_text(encoding="utf-8")) or {}
    except Exception:
        pass
    return {}


def select(role: str = "judge", stats: dict | None = None) -> dict:
    """按角色选臂；无读数时按 id 确定性取第一个，避免随机漂移。"""
    items = [x for x in scan() if x["role"] == str(role or "judge")]
    if not items:
        return {"ok": False, "error": "no_adapter_for_role", "role": role}
    stats = stats if stats is not None else _load_stats()
    total = sum(int((stats.get(x["id"]) or {}).get("n") or 0) for x in items)
    best, best_score = items[0], -1.0
    for item in items:
        rec = stats.get(item["id"]) or {}
        n = int(rec.get("n") or 0)
        q = float(rec.get("mean_quality") or 0.0)
        score = q if n == 0 else q + 0.35 * math.sqrt(math.log(total + 1) / n)
        if score > best_score:
            best, best_score = item, score
    return {"ok": True, "role": role, "selected": best,
            "candidates": len(items)}


def record_outcome(adapter_id: str, quality: float) -> dict:
    if not any(x["id"] == adapter_id for x in scan()):
        return {"ok": False, "error": "unknown_adapter"}
    stats = _load_stats()
    rec = dict(stats.get(adapter_id) or {})
    n = int(rec.get("n") or 0) + 1
    old = float(rec.get("mean_quality") or 0.0)
    rec.update({"n": n,
                "mean_quality": old + (float(quality) - old) / n})
    stats[adapter_id] = rec
    STATS.parent.mkdir(parents=True, exist_ok=True)
    STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
    return {"ok": True, "adapter": adapter_id, "n": n}


def status() -> dict:
    items = scan()
    by_role = {}
    for x in items:
        by_role[x["role"]] = by_role.get(x["role"], 0) + 1
    return {"ok": True, "total": len(items), "by_role": by_role,
            "selected_judge": select("judge").get("selected", {}).get("id"),
            "selected_selfcheck": select("selfcheck").get("selected", {}).get("id")}
