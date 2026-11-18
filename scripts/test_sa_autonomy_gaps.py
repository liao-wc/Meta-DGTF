#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""聚合判据：SA 六项关键空白补齐后的回归门禁（+ live 证据零成本重放）。

逐项跑七个独立判据脚本，任一 FAIL 则整体 FAIL。独立脚本各自输出
docs/reports/*_test.json 证据；本聚合器只汇总退出码与摘要。

六项：
 1 进程级常驻（detached worker + 看门狗，不动系统服务/计划任务）
 2 复杂任务验收（多文件连续无人值守，明确不冒充 LLM 质量）
 3 人类协作（主动问人→挂起→答复→恢复）
 4 外部系统（mail/IM/CI/alert 端口 + 本地 mock）
 5 战略质量（完成结果回灌校准权重，影响后续提案）
 6 生产安全（执行前审批 gate + 提交级回滚）
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

STEPS = [
    ("daemon_supervisor", "scripts/test_sa_daemon_supervisor.py"),
    ("safety", "dgtf_super_agent/tests/test_autonomy_safety.py"),
    ("human", "dgtf_super_agent/tests/test_autonomy_human.py"),
    ("complex", "dgtf_super_agent/tests/test_autonomy_complex.py"),
    ("calibration", "dgtf_super_agent/tests/test_autonomy_calibration.py"),
    ("external", "dgtf_super_agent/tests/test_autonomy_external.py"),
    # live 证据判据：零成本重放 hy4flash 的 3 个多文件产出（不调 LLM）
    ("complex_live_evidence",
     "dgtf_super_agent/tests/test_complex_live_evidence.py"),
    # remote 余额感知：欠费自动剔除、TTL 缓存、未知不误杀（零成本注入）
    ("remote_balance", "dgtf_super_agent/tests/test_remote_balance.py"),
]


def main() -> int:
    import os
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"]
                                     if env.get("PYTHONPATH") else "")
    results = []
    for name, rel in STEPS:
        r = subprocess.run([sys.executable, str(ROOT / rel)], cwd=str(ROOT),
                           env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=900)
        tail = (r.stdout or "").strip().splitlines()
        summary = tail[-1] if tail else (r.stderr or "")[-300:]
        try:
            obj = json.loads((r.stdout or "").strip())
            line = "pass=%s fail=%s" % (obj.get("pass"), obj.get("fail"))
        except Exception:
            line = summary[:160]
        results.append({"name": name, "rc": r.returncode, "summary": line})
        print("[%s] %s rc=%s" % ("PASS" if r.returncode == 0 else "FAIL",
                                 name, r.returncode), flush=True)
        if r.returncode != 0:
            print((r.stdout or "")[-1200:], file=sys.stderr)
            print((r.stderr or "")[-1200:], file=sys.stderr)
    failed = [x["name"] for x in results if x["rc"] != 0]
    out = {"schema": "meta_dgtf.sa.autonomy_gaps.gate.v1",
           "total": len(results), "passed": len(results) - len(failed),
           "failed": failed, "steps": results}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "sa_autonomy_gaps_gate.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"total": len(results),
                      "passed": len(results) - len(failed),
                      "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
