# -*- coding: utf-8 -*-
"""研究议程校验自测。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from research_agenda_check import check  # noqa: E402

r = check()
print("lines", r["n"], "ok", r["ok"], "all_not_started", r["all_not_started"])
print("TOTAL", 0 if r["ok"] and r["n"] == 4 and r["all_not_started"] else 1, "FAIL")
raise SystemExit(0 if r["ok"] and r["n"] == 4 and r["all_not_started"] else 1)

