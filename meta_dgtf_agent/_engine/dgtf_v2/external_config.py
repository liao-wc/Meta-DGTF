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
    "guardian": {"enabled": True, "model": "deepseek-chat",
                 "runner": "app-dsh-headless",
                 "require_self_eval": True, "require_pass_for_signoff": False,
                 "timeout_sec": 120},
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
    for sec in ("rules", "ai", "benchmark", "guardian"):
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
        for sec in ("rules", "ai", "benchmark", "guardian"):
            merged[sec][k] = bool(merged[sec].get(k))
    merged["guardian"]["require_self_eval"] = bool(merged["guardian"].get("require_self_eval", True))
    merged["guardian"]["require_pass_for_signoff"] = bool(merged["guardian"].get("require_pass_for_signoff", False))
    merged["guardian"]["model"] = str(merged["guardian"].get("model") or "deepseek-chat")[:80]
    merged["guardian"]["runner"] = str(merged["guardian"].get("runner") or "app-dsh-headless")[:40]
    if merged["guardian"]["runner"] not in ("app-dsh-headless", "model"):
        merged["guardian"]["runner"] = "app-dsh-headless"
    try:
        merged["guardian"]["timeout_sec"] = max(10, min(180, int(merged["guardian"].get("timeout_sec") or 120)))
    except Exception:  # noqa: BLE001
        merged["guardian"]["timeout_sec"] = 120
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged
