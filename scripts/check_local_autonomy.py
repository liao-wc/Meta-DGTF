# -*- coding: utf-8 -*-
"""本地自主化门禁：不依赖 DSH、不依赖远程 API，真实跑一条本地 Agent 闭环。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))


def main():
    import agent_console as ac
    status = ac.local_autonomy_status()
    test = ac.local_autonomy_selftest()
    out = {
        "ok": bool(status.get("ok") and test.get("ok")),
        "status": status,
        "selftest": test,
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
