# -*- coding: utf-8 -*-
"""DGTF charter/ontology 自测（零云）。"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "dgtf_v2"))

from dgtf_v2.charter import CHARTER_RULES, SYMBOLS, charter_hash, load  # noqa: E402
from dgtf_v2.ontology import build_report  # noqa: E402
from dgtf_v2.traversal import select_policy  # noqa: E402

fails = []


def ck(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (("  " + str(detail)) if (not cond and detail) else ""))
    if not cond:
        fails.append(name)


def main() -> int:
    c = load()
    ck("charter hash 稳定", len(c["hash"]) == 64 and charter_hash() == c["hash"])
    ck("charter 符号齐全", set(SYMBOLS) == {"0", "1", "ing", "/", "...", "&", "(all)", "dao"},
       sorted(SYMBOLS))
    ck("charter 八条规则", len(CHARTER_RULES) == 8, len(CHARTER_RULES))
    ck("dao 不得有分数", any("dao_score" in x.get("forbidden", []) for x in SYMBOLS.values()))
    fs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                key=lambda p: Path(p).stat().st_mtime, reverse=True)
    ck("有真实产物可翻译", bool(fs), len(fs))
    if fs:
        d = json.loads(Path(fs[0]).read_text(encoding="utf-8", errors="replace"))
        r = build_report(d)
        ck("report schema", r.get("schema") == "dgtf.ontology.report.v0.1")
        for k in ("zero", "tension", "integration", "generativity",
                  "falsifiability", "traversal", "dao", "audit"):
            ck("report 字段 " + k, k in r)
        ck("零完整性含 shadow 比率", "integrity_ratio" in r["zero"])
        ck("张力含保留率", "preservation_ratio" in r["tension"])
        ck("整合 gain 未测不补分", r["integration"].get("gain_measured") is False and r["integration"].get("integration_gain") is None)
        ck("生成性含事件总数", "events_total" in r["generativity"])
        ck("道审必须是 pending_human", r["dao"].get("status") == "pending_human")
        ck("道审无分数", "score" not in r["dao"])
        ck("v0.1 不硬阻断", r["audit"].get("hard_violations") == [])
    ck("traversal 跨域→dialectic", select_policy("宇宙的生成与文明的演化有何矛盾")["policy"] == "dialectic")
    ck("traversal 新概念→ascend", select_policy("什么是新的生成概念")["policy"] == "ascend")
    ck("traversal 现有框架→descend", select_policy("现有框架是否应继续默认优先")["policy"] == "descend")
    a = select_policy("宇宙的生成")
    ck("traversal shadow 不执行", a["shadow"] is True and a["executed"] is False)
    ck("traversal 有层序计划", bool(a.get("order")))
    print("TOTAL", len(fails), "FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())

