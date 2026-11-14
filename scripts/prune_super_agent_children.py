# -*- coding: utf-8 -*-
"""收敛 Super Agent 子会话清单：默认只保留最近 3 个，防止 children 无限堆积。

背景：团队派发在无空闲子会话时会补建会话，长期并发下 app_state.children 可达数十个，
拖慢 App 视图与派发。此脚本只收敛“登记清单”，不删除 DSH 会话本体。

用法：python scripts/prune_super_agent_children.py [--keep 3] [--dry-run]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))
import app_conversation_state as acs  # noqa: E402

BACKUP = ROOT / "dgtf_memory" / "agent_console" / "children_backup.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    st = acs.load()
    children = list(st.get("children") or [])
    keep = max(0, int(args.keep))
    if len(children) <= keep:
        print(json.dumps({"ok": True, "before": len(children), "after": len(children),
                          "removed": 0}, ensure_ascii=False))
        return 0
    kept = children[-keep:] if keep else []
    removed = len(children) - len(kept)
    out = {"before": len(children), "after": len(kept), "removed": removed,
           "kept": [{"name": c.get("name"), "session_id": c.get("session_id")} for c in kept],
           "dry_run": bool(args.dry_run)}
    if not args.dry_run:
        st["children"] = kept
        try:
            st = acs.normalize(st)
        except Exception:
            pass
        acs.save(st)
        try:
            BACKUP.write_text(json.dumps({"children": kept}, ensure_ascii=False, indent=1),
                              encoding="utf-8")
        except Exception:
            pass
    out["ok"] = True
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
