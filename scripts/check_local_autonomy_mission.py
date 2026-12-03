# -*- coding: utf-8 -*-
"""自驱动本地自主任务门禁：入队 → mission_worker 自动领取 → 完成。

只使用本地确定性执行器，不调用 DSH、不启用远程 API。
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))
sys.path.insert(0, str(ROOT))


def main():
    import agent_console as ac
    status = ac.local_autonomy_status()
    row = ac.local_autonomy_mission(
        "本地自主化验收：检查当前 App 与 DSH 守护状态，记录本地执行结果。")
    mid = str(row.get("id") or "")
    from dgtf_engine.sa.mission import get as mission_get

    deadline = time.time() + 120
    last = {}
    while time.time() < deadline:
        last = mission_get(ROOT, mid) or {}
        if str(last.get("status") or "") in ("done", "failed"):
            break
        time.sleep(1.0)
    out = {
        "ok": bool(status.get("ok")
                   and str(last.get("status") or "") == "done"),
        "mission_id": mid,
        "status": last.get("status"),
        "result": str(last.get("result") or "")[:1000],
        "error": str(last.get("error") or "")[:500],
        "local_status": status.get("checks"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
