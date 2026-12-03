# -*- coding: utf-8 -*-
"""Check that every registered desktop MCP tool is documented in the playbook."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import sa_desktop_mcp as desktop  # noqa: E402

def main() -> int:
    pb = json.loads((ROOT / "dgtf_memory" / "tool_playbook.json")
                    .read_text(encoding="utf-8"))
    rows = list(pb.get("tools") or [])
    names = [str(x.get("name") or "") for x in rows]
    dup = sorted({n for n in names if names.count(n) > 1})
    missing = [t["name"] for t in desktop.TOOLS if t["name"] not in names]
    empty = [str(x.get("name")) for x in rows
             if not str(x.get("purpose") or "").strip()
             or not str(x.get("examples") or "").strip()]
    out = {"schema": "meta_dgtf.tool_playbook_check.v1",
           "playbook_tools": len(rows),
           "desktop_tools": len(desktop.TOOLS),
           "missing": missing, "duplicates": dup, "empty": empty,
           "ok": not missing and not dup and not empty}
    dst = ROOT / "docs" / "reports" / "tool_playbook_check_20261129.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("ok", "playbook_tools",
                                          "desktop_tools", "missing")},
                     ensure_ascii=False))
    return 0 if out["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
