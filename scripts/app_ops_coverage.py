# -*- coding: utf-8 -*-
"""生成 App 操作覆盖矩阵：真实 sheet-page、视图别名、受控操作、风险。"""
from __future__ import annotations

import json
from pathlib import Path

from dgtf_super_agent.src.dgtf_arch import app_ops
from dgtf_super_agent.src.dgtf_arch.action_runtime import ActionRuntime

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    html = (ROOT / "dgtf_app" / "static" / "index.html").read_text(encoding="utf-8")
    sheet_ids = set()
    for line in html.splitlines():
        if "sheet-page" in line and 'id="' in line:
            for part in line.split('id="')[1:]:
                sheet_ids.add(part.split('"', 1)[0])
    views = sorted(app_ops.VIEWS)
    rt = ActionRuntime(ROOT)
    runtime_views = []
    for v in views:
        alias = (app_ops.VIEWS[v].get("aliases") or [v])[0]
        out = rt.run("打开" + alias, mode="auto")
        acts = out.get("actions") or []
        ok = bool(out.get("ok")) and any(
            a.get("name") == "open_sheet" and a.get("target") == v
            for a in acts)
        runtime_views.append({"view": v, "task": "打开" + alias, "ok": ok})
    ops_schema = []
    for op, meta in sorted(app_ops.OPS.items()):
        args = {}
        for k in meta.get("required") or []:
            args[k] = "dummy"
        r = app_ops.ToolRegistry().validate_operation(op, args)
        ops_schema.append({"op": op, "schema_ok": bool(r.get("ok"))})
    out = {
        "schema": "dgtf.app_ops.coverage.v1",
        "sheet_pages": sorted(sheet_ids),
        "views": [{"id": v, "title": app_ops.VIEWS[v]["title"],
                   "aliases": app_ops.VIEWS[v]["aliases"],
                   "registry": True} for v in views],
        "operations": [{"id": k, "title": v["title"],
                        "method": v.get("method"),
                        "risk": v.get("risk"),
                        "path": v.get("path") or ""}
                       for k, v in sorted(app_ops.OPS.items())],
        "runtime_views": runtime_views,
        "ops_schema": ops_schema,
        "counts": {"sheet_pages": len(sheet_ids), "views": len(views),
                   "runtime_views_ok": sum(1 for x in runtime_views if x["ok"]),
                   "ops_schema_ok": sum(1 for x in ops_schema if x["schema_ok"]),
                   "operations": len(app_ops.OPS),
                   "coverage": (1.0 if set(views) >= sheet_ids else
                                round(len(set(views) & sheet_ids) / max(1, len(sheet_ids)), 4))},
        "missing_sheet_pages": sorted(sheet_ids - set(views)),
        "tool_schema": app_ops.openai_tools(),
    }
    dst = ROOT / "docs" / "reports" / "app_ops_coverage.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": not out["missing_sheet_pages"],
                      "counts": out["counts"],
                      "path": str(dst)}, ensure_ascii=False))
    return 0 if not out["missing_sheet_pages"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
