#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit acceptance for team result aggregation (no App server required)."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        from dgtf_super_agent.src.closed_loop import unify_super_agent

        exact = unify_super_agent("只回复：通过", [
            {"session_name": "子1", "session_id": "s1", "answer": "通过"},
            {"session_name": "子2", "session_id": "s2", "answer": "通过"},
        ])
        check("unify.exact_preserved",
              "通过" in exact.get("unified_answer", "")
              and (exact.get("governance") or {}).get("preserved_exact") is True,
              {"answer": exact.get("unified_answer"),
               "governance": exact.get("governance")})

        old_base = os.environ.get("DGTF_LLM_BASE_URL")
        old_model = os.environ.get("DGTF_LLM_MODEL")
        os.environ["DGTF_LLM_BASE_URL"] = "http://127.0.0.1:1/v1"
        os.environ["DGTF_LLM_MODEL"] = "local"
        try:
            import dgtf_app.llm_credentials as lc
            old_apply, old_key = lc.apply_env, lc.api_key
            lc.apply_env = lambda: {}
            lc.api_key = lambda: ""
            try:
                diff = unify_super_agent("统一分析", [
                    {"session_name": "架构", "session_id": "s1",
                     "answer": "架构结论：分层清晰。"},
                    {"session_name": "测试", "session_id": "s2",
                     "answer": "测试结论：覆盖不足。"},
                    {"session_name": "发布", "session_id": "s3",
                     "answer": "发布结论：门禁需加固。"},
                ])
            finally:
                lc.apply_env, lc.api_key = old_apply, old_key
        finally:
            for k, v in (("DGTF_LLM_BASE_URL", old_base),
                         ("DGTF_LLM_MODEL", old_model)):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        ans = str(diff.get("unified_answer") or "")
        gov = diff.get("governance") or {}
        check("unify.multi_result",
              "架构结论" in ans and "测试结论" in ans and "发布结论" in ans
              and "综合结论" in ans,
              {"answer": ans[:1200], "source_count": diff.get("source_count"),
               "governance": gov})
        check("unify.multi_governance",
              int(diff.get("source_count") or 0) == 3
              and str(gov.get("aggregation") or "") == "multi_result",
              {"source_count": diff.get("source_count"),
               "aggregation": gov.get("aggregation"),
               "llm_used": gov.get("llm_used")})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:500]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
