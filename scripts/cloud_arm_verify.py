# -*- coding: utf-8 -*-
"""Acceptance: cloud arm and hybrid cloud planner are really reachable.

Writes docs/reports/cloud_arm_verify_20261129.json.
"""
from __future__ import annotations
import json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src.dgtf_arch import action_governor as ag  # noqa: E402
from dgtf_engine.sa.llm import OpenAICompatibleClient  # noqa: E402

OUT = ROOT / "docs" / "reports" / "cloud_arm_verify_20261129.json"


def main() -> int:
    ag._ensure_dotenv_keys()
    base = os.getenv("DGTF_CLOUD_BASE_URL", "https://api.deepseek.com/v1")
    model = os.getenv("DGTF_CLOUD_MODEL", "deepseek-chat")
    c = OpenAICompatibleClient(base_url=base, model=model,
                               api_key_env="DEEPSEEK_API_KEY", timeout=60)
    txt = ag._cloud_complete_retry(
        c, "你是验证助手，只输出 JSON。",
        '请输出 JSON：{"status":"CLOUD_ARM_OK"}')
    direct = {"model": getattr(c, "model", None),
              "usage": dict(getattr(c, "last_usage", {}) or {}),
              "answer": str(txt)[:200]}
    p, err = ag.plan_action(
        "把 tmp/cloud_probe.txt 的创建时间整理成一句话",
        {"permission": "danger-full-access", "root": str(ROOT),
         "prefer_cloud": True, "session_id": "cloud-arm"})
    plan = {"tool": (p or {}).get("tool"),
            "arm": (p or {}).get("arm"),
            "model": (p or {}).get("planner_model"),
            "usage": (p or {}).get("usage"),
            "err": str(err)[:300]}
    ok = bool(direct["usage"].get("total_tokens")
              and "CLOUD_ARM_OK" in direct.get("answer", "")
              and plan.get("arm") == "cloud"
              and (plan.get("usage") or {}).get("total_tokens"))
    out = {"schema": "meta_dgtf.cloud_arm_verify.v1", "ok": ok,
           "base_url": base, "direct": direct, "planner": plan}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({"ok": ok,
                      "direct_model": direct["model"],
                      "direct_tokens": direct["usage"].get("total_tokens"),
                      "plan_arm": plan.get("arm"),
                      "plan_model": plan.get("model"),
                      "plan_tokens": (plan.get("usage") or {}).get(
                          "total_tokens")}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
