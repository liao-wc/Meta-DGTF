# -*- coding: utf-8 -*-
"""判据：WorkBuddy 执行面工具登记（tool spec + 发布类拒执行 + 审计 + 变异体）。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import workbuddy_skills as ws  # noqa: E402

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def main() -> int:
    # 审计落盘到临时文件：验证「调了真有产出」，同时不污染 governance_log
    td = tempfile.mkdtemp()
    audit_path = Path(td) / "audit.jsonl"
    os.environ["DGTF_WB_AUDIT_PATH"] = str(audit_path)
    names = [t["name"] for t in ws.TOOLS]
    check(len(names) >= 8, "tools_registered")
    check(len(names) == len(set(names)), "names_unique")
    for t in ws.TOOLS:
        check(bool(t.get("description")), "desc_" + t["name"])
        schema = t.get("inputSchema") or {}
        check(schema.get("type") == "object", "schema_" + t["name"])
        check("requires_user_confirm" in t, "confirm_flag_" + t["name"])

    publish = [t["name"] for t in ws.TOOLS if t.get("requires_user_confirm")]
    check(len(publish) >= 2, "publish_registered")
    for name in publish:
        r = ws.call(name)
        check(r.get("ok") is False, "publish_blocked_" + name)
        check(r.get("error") == "requires_user_confirm", "publish_error_" + name)

    # 自带变异体：未知工具必须判红
    check(ws.call("__no_such_tool__").get("ok") is False, "mutant_unknown_tool")

    source = (Path(ws.__file__)).read_text(encoding="utf-8")
    check("governance_log" in source, "audit_via_governance_log")
    check("logging.getLogger" in source, "audit_via_logger")

    server = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8")
    check("/api/self/workbuddy_skills" in server, "status_api")

    try:
        rows = [json.loads(x) for x in
                audit_path.read_text(encoding="utf-8").splitlines()] \
            if audit_path.is_file() else []
        # publish 两个 + unknown 一个 = 3 次受控调用，每次都必须落盘
        check(len(rows) >= 3, "audit_rows_persisted")
        check(any(str(r.get("goal") or "") == "workbuddy_skill_call"
                  for r in rows), "audit_goal")
        check(any(str(r.get("route") or "") == "workbuddy_skills"
                  for r in rows), "audit_route")
    finally:
        os.environ.pop("DGTF_WB_AUDIT_PATH", None)
        import shutil
        shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: workbuddy_skills 工具契约/发布拒执行/审计落盘/变异体 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
