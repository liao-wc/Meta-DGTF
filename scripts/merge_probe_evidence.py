# -*- coding: utf-8 -*-
"""合并多份四层探针证据（按 case 去重），产出可发布门禁使用的 latest 证据。

为什么需要
----------
`probe_layer_goals.py` 只有在**一次运行内 4 个 case 全绿**时才覆盖
`_layer_goals_probe_latest.json`。单个 case 真跑 10-25 分钟，一次 60-100 分钟的长跑
很容易被会话重启/引擎被外部终止打断（实例：case both 引擎退出码 4294967295），
已完成 case 的成果只能停在 partial 里，无法用于发布门禁。

本工具把「按 case 分批跑」的 partial 证据合并为全量 latest：
- 按 case id（0 / 1 / both / all）去重，后出现的覆盖先出现的；
- 校验四 case 齐全、engine_version 一致且等于当前最高版引擎；
- 逐层 checks 重算 pass/fail（不信任输入的计数），要求 fail=0 且无 not_run；
- 只有全部通过才写 latest（exit 0），否则打印缺口并 exit 1（不写）。

用法：
  python scripts/merge_probe_evidence.py runs/a_partial.json runs/b_partial.json ...
  python scripts/merge_probe_evidence.py --out outputs/_e2e_local/_layer_goals_probe_latest.json a.json b.json
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "outputs" / "_e2e_local" / "_layer_goals_probe_latest.json"
CASE_ORDER = ("0", "1", "both", "all")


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


def load_cases(paths):
    cases = {}
    versions = set()
    for raw in paths:
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        ver = str((d.get("meta") or {}).get("engine_version") or "")
        if ver:
            versions.add(ver)
        for c in d.get("cases") or []:
            cid = str(c.get("case") or "")
            if cid in CASE_ORDER:
                cases[cid] = c
    return cases, versions


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    cases, versions = load_cases(args.inputs)
    missing = [c for c in CASE_ORDER if c not in cases]
    if missing:
        print("FAIL 缺少 case：%s（已有：%s）" % (missing, sorted(cases)))
        return 1
    eng = highest_engine_version()
    if versions and (len(versions) > 1 or eng not in versions):
        print("FAIL engine_version 不一致或未对齐：%s（当前最高 %s）" % (sorted(versions), eng))
        return 1

    pass_n = 0
    fail_n = 0
    not_run = []
    for cid in CASE_ORDER:
        c = cases[cid]
        if c.get("not_run"):
            not_run.append("case %s: %s" % (cid, c.get("not_run")))
        for lay in c.get("layers") or []:
            for chk in lay.get("checks") or []:
                if chk.get("ok"):
                    pass_n += 1
                else:
                    fail_n += 1
    if fail_n or not_run:
        print("FAIL 未全绿：pass=%d fail=%d not_run=%s" % (pass_n, fail_n, not_run))
        return 1

    payload = {
        "meta": {
            "engine_version": eng,
            "merged": True,
            "merged_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "merged_from": [str(Path(x)) for x in args.inputs],
            "cases": list(CASE_ORDER),
        },
        "cases": [cases[cid] for cid in CASE_ORDER],
        "pass": pass_n,
        "fail": fail_n,
        "not_run": [],
    }
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("OK 合并 4 case -> %s（pass=%d fail=0 engine=%s）" % (out, pass_n, eng))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
