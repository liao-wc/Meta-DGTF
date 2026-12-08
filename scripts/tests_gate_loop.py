# -*- coding: utf-8 -*-
"""阶段一判据：动作/门禁映射 + 结构化错误 + verify_and_retry 链。

零外部依赖、零 LLM、零服务；用注入的假门禁跑通重试逻辑。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine" / "sa" / "autonomy"))
import verifier as V  # noqa: E402

FAILED = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + (" | " + detail if detail else ""))
    if not cond:
        FAILED.append(name)


def main() -> int:
    # 1) 映射表结构完整
    m = V.load_gate_map(str(ROOT))
    check("映射表 schema", m.get("schema") == "dgtf.action_gate_map.v1",
          m.get("schema", ""))
    check("映射表有规则", len(m.get("rules") or []) >= 8,
          "rules=%d" % len(m.get("rules") or []))
    check("映射表有 fallback", bool(m.get("fallback")), str(m.get("fallback")))

    # 2) 路径推断（含 Windows 反斜杠与 .workbuddy 前缀）
    cases = {
        "dgtf_app/server.py": ["app_selftest", "fast_gate"],
        "dgtf_app/static/app.js": ["app_selftest", "fast_gate"],
        "dgtf_engine/sa/autonomy/verifier.py": ["v2_tests", "fast_gate"],
        "scripts/start_app.ps1": ["ps_syntax"],
        "docs/某方案.md": [],
        ".workbuddy/memory/2026-12-09.md": [],
        r".\.workbuddy\memory\2026-12-09.md": [],
        "README.md": ["fast_gate"],
    }
    for p, exp in cases.items():
        got = V.infer_gates([p], str(ROOT))
        check("推断 " + p[:40], got == exp, "%s vs %s" % (got, exp))

    # 3) 结构化错误包含诊断与 hint
    diag = V.structure_gate_failure(
        "fast_gate",
        {"code": 1, "elapsed_s": 3.2,
         "output": "PASS a\nFAIL b: 断言不成立\nTraceback: boom\n"},
        ["dgtf_app/server.py"])
    check("结构化错误 gate", diag.get("gate") == "fast_gate")
    check("结构化错误有诊断", bool(diag.get("diagnostics")),
          str(diag.get("diagnostics"))[:80])
    check("结构化错误有 hint", "hint" in diag and "判据" in str(diag.get("hint")))
    check("结构化错误带变更文件", diag.get("changed_files") == ["dgtf_app/server.py"])

    # 4) verify_and_retry 链：注入假 run_gate，第 1 轮失败、第 2 轮通过
    v = V.Verifier(str(ROOT))
    calls = {"n": 0, "fixed": 0}

    def fake_run_gate(name, timeout=0):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"ok": False, "code": 1, "elapsed_s": 0.1,
                    "output": "FAIL injected: 断言不成立"}
        return {"ok": True, "code": 0, "elapsed_s": 0.1, "output": "PASS"}

    def fake_fix(d, rd):
        calls["fixed"] += 1
        check("回灌给 fix_fn 的是结构化诊断",
              d.get("gate") == "fast_gate" and bool(d.get("diagnostics")),
              str(d.get("diagnostic") if "diagnostic" in d else d.get("gate")))
        return True

    v.run_gate = fake_run_gate
    res = v.verify_and_retry(["README.md"], max_rounds=3, fix_fn=fake_fix)
    check("重试链最终通过", res.get("ok") is True, str(res.get("reason")))
    check("重试链轮数=2", len(res.get("rounds") or []) == 2,
          "rounds=%d" % len(res.get("rounds") or []))
    check("fix_fn 被调用一次", calls["fixed"] == 1, "fixed=%d" % calls["fixed"])

    # 5) 无门禁路径不应假跑
    res2 = v.verify_and_retry(["docs/x.md"], max_rounds=3)
    check("文档改动免门禁", res2.get("ok") is True
          and res2.get("reason") == "no_gate_required", str(res2.get("reason")))

    # 6) fix_fn 拒绝时立即停止，不空转
    def refuse(d, rd):
        return False
    calls["n"] = 0
    v.run_gate = fake_run_gate
    res3 = v.verify_and_retry(["README.md"], max_rounds=3, fix_fn=refuse)
    check("fix 拒绝即停", res3.get("reason") == "fix_refused", str(res3.get("reason")))
    check("fix 拒绝后只跑一轮", calls["n"] == 1, "calls=%d" % calls["n"])

    print("\nTOTAL %d · FAIL %d" % (18, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
