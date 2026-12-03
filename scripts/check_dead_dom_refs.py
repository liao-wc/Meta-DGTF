# -*- coding: utf-8 -*-
"""死 DOM 引用检测：前端链路互通门（防死代码累积）。

背景
----
app.js 里 `$('#x')` / `getElementById('x')` 若在 index.html 找不到 `id="x"`、
且 app.js 也没有动态创建（`id="x"` 模板 / `id:'x'`），就是**死引用** ——
对应 UI 被删但 JS 没清，功能静默失效（例如 2.16.593 误删的 4 个执行器状态块）。

判据口径
--------
- 只扫「纯 id 查询」（id 只含 [a-z0-9-]），避开复杂选择器（含空格/逗号/属性/`>`）。
- 与基线 `docs/dead_dom_refs_baseline.json` 对比：
  - 基线内 → 记数通过（历史债，逐批清理，不阻塞现状）；
  - **基线外新增死引用 → 判红**（防止继续累积）。
- 修好一个（补回 DOM 或删掉死查询）后，从基线删除即可；本脚本发现「已清」的
  基线项会提示可收缩基线。

用法
----
  python scripts/check_dead_dom_refs.py            # 检查（有新增死引用则 exit 1）
  python scripts/check_dead_dom_refs.py --rebuild  # 用当前死引用重建基线
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "dgtf_app" / "static" / "app.js"
HTML = ROOT / "dgtf_app" / "static" / "index.html"
BASELINE = ROOT / "docs" / "dead_dom_refs_baseline.json"

_ID = r"[a-z0-9-]+"


def collect_dead() -> set:
    js = JS.read_text(encoding="utf-8", errors="replace")
    html = HTML.read_text(encoding="utf-8", errors="replace")

    html_ids = set(re.findall(r'id="([^"]+)"', html))
    lookup = set(re.findall(r"getElementById\(['\"](%s)['\"]\)" % _ID, js))
    lookup |= set(re.findall(r"\$\(['\"]#(%s)['\"]\)" % _ID, js))
    dynamic = set(re.findall(r"id=[\"'](%s)[\"']" % _ID, js))
    return lookup - html_ids - dynamic


def load_baseline() -> set:
    try:
        d = json.loads(BASELINE.read_text(encoding="utf-8", errors="replace"))
        return set(d.get("dead_refs") or [])
    except Exception:  # noqa: BLE001
        return set()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="死 DOM 引用检测")
    ap.add_argument("--rebuild", action="store_true", help="用当前死引用重建基线")
    a = ap.parse_args(argv)

    dead = collect_dead()
    base = load_baseline()

    if a.rebuild:
        BASELINE.write_text(json.dumps(
            {"schema": "dgtf.dead_dom_refs.v1", "count": len(dead),
             "dead_refs": sorted(dead)},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("baseline rebuilt: %d dead refs" % len(dead))
        return 0

    new = sorted(dead - base)
    cleared = sorted(base - dead)
    if cleared:
        print("NOTE baseline 可收缩（已清的死引用 %d）：%s"
              % (len(cleared), ", ".join(cleared[:10])))
    if new:
        print("FAIL 新增死引用 %d（请补回 DOM 或删死查询，或 --rebuild 登记）："
              % len(new))
        for x in new:
            print("  - " + x)
        return 1
    print("PASS dead dom refs: total=%d baseline=%d new=0"
          % (len(dead), len(base)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
