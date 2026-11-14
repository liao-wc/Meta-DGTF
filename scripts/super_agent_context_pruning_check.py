#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CADF pruning pilot: config gating, relevance retention, size bound."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        from dgtf_app import context_pruning as cp
        cfg = cp.config()
        check("cadf.config_shape", isinstance(cfg.get("enabled"), bool)
              and int(cfg.get("max_chars") or 0) >= 200, cfg)
        check("cadf.default_off", cp.enabled() is False, cfg)
        lines = []
        for i in range(50):
            lines.append("无关背景 %d：产业统计说明。" % i)
        lines.insert(20, "事实：2026年10月CPI同比上涨0.7%。")
        lines.insert(40, "事实：2026年10月PPI同比上涨5.7%。")
        text = "\n".join(lines)
        pruned = cp.prune_context(text, "CPI 同比 多少", 800)
        check("cadf.retain_relevant", "CPI" in pruned and "0.7" in pruned,
              pruned[:200])
        check("cadf.size_bound", len(pruned) <= 800, {"len": len(pruned)})
        short = cp.prune_context("短文本", "任意", 800)
        check("cadf.passthrough", short == "短文本", short)
        check("cadf.relevance_filtered",
              len(pruned) < len(text), {"text": len(text), "pruned": len(pruned)})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
