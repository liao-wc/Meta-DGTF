# -*- coding: utf-8 -*-
"""四层 probe 证据体检：版本对齐 + 全绿 + 新鲜度（只读）。

用法：
  python scripts/check_probe_evidence.py
  python scripts/check_probe_evidence.py --max-age-h 24
退出码：0 通过；1 不通过（并打印原因）。
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "outputs" / "_e2e_local" / "_layer_goals_probe_latest.json"


def highest_engine_version() -> str:
    best = None
    for p in (ROOT / "dgtf_engine/dgtf_v2/engine").glob("Meta-DGTF-V*.py"):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)\.py$", p.name)
        if not m:
            continue
        key = tuple(int(x) for x in m.groups())
        if best is None or key > best[0]:
            best = (key, "V%d.%d.%d" % key)
    return best[1] if best else ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-age-h", type=float, default=24.0)
    args = ap.parse_args()
    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), str(detail)))
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))

    eng = highest_engine_version()
    ck("engine_version_found", bool(eng), eng)
    ck("evidence_exists", EV.is_file(), str(EV))
    if not EV.is_file():
        print("TOTAL FAIL probe evidence missing")
        return 1
    try:
        d = json.loads(EV.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        ck("evidence_json", False, "%s: %s" % (type(exc).__name__, exc))
        return 1
    meta = d.get("meta") or {}
    ver = str(meta.get("engine_version") or "")
    ck("engine_version_aligned", ver == eng, "%s vs %s" % (ver, eng))
    ck("no_fail", int(d.get("fail") or 0) == 0, d.get("fail"))
    ck("not_not_run", not d.get("not_run"), str(d.get("not_run"))[:120])
    age_h = (time.time() - EV.stat().st_mtime) / 3600.0
    ck("fresh", age_h <= args.max_age_h, "age=%.1fh" % age_h)
    ck("pass_gt_0", int(d.get("pass") or 0) > 0, d.get("pass"))
    bad = [n for n, ok, _ in checks if not ok]
    print("TOTAL %d PASS %d FAIL %d | pass=%s fail=%s engine=%s age=%.1fh"
          % (len(checks), len(checks) - len(bad), len(bad),
             d.get("pass"), d.get("fail"), ver, age_h))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
