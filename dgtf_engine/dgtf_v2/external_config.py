# -*- coding: utf-8 -*-
"""外部验证配置：规则 / AI 双评 / 外部基准。"""
from __future__ import annotations
import json
from pathlib import Path

CFG = Path("docs/external_validation_config.json")

DEFAULTS = {
    "rules": {"enabled": True, "require_answer": True,
              "require_evidence": False, "require_uncertainty": False},
    "ai": {"enabled": True, "reviewers": ["dsh", "qwen"], "sample_size": 10},
    "benchmark": {"enabled": True, "min_records": 10, "source": "ai-proxy"},
}


def _merge(base, extra):
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


def load(path=CFG) -> dict:
    p = Path(path)
    data = {}
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            data = {}
    return _merge(DEFAULTS, data)


def save(cfg: dict, path=CFG) -> dict:
    base = load(path)
    merged = _merge(base, cfg if isinstance(cfg, dict) else {})
    # 最小校验
    for sec in ("rules", "ai", "benchmark"):
        if not isinstance(merged.get(sec), dict):
            merged[sec] = dict(DEFAULTS[sec])
    reviewers = merged["ai"].get("reviewers") or []
    merged["ai"]["reviewers"] = [x for x in reviewers if x in ("dsh", "qwen")]
    try:
        merged["ai"]["sample_size"] = max(1, min(100, int(merged["ai"].get("sample_size") or 10)))
    except Exception:  # noqa: BLE001
        merged["ai"]["sample_size"] = 10
    try:
        merged["benchmark"]["min_records"] = max(0, int(merged["benchmark"].get("min_records") or 10))
    except Exception:  # noqa: BLE001
        merged["benchmark"]["min_records"] = 10
    for k in ("enabled",):
        for sec in ("rules", "ai", "benchmark"):
            merged[sec][k] = bool(merged[sec].get(k))
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged
