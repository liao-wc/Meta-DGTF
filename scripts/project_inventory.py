# -*- coding: utf-8 -*-
"""Project inventory: count modules/tests/scripts and write a report."""
from __future__ import annotations
import json, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent

tests = list((ROOT / "dgtf_super_agent" / "tests").glob("test_*.py"))
modules = list((ROOT / "dgtf_super_agent" / "src").rglob("*.py"))
scripts = list((ROOT / "scripts").glob("*.py"))
docs = list((ROOT / "docs" / "reports").glob("*.md"))
out = {"schema": "meta_dgtf.project_inventory.v1",
       "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
       "app": (ROOT / "dgtf_app" / "params.py").is_file(),
       "tests": len(tests), "modules": len(modules),
       "scripts": len(scripts), "reports": len(docs),
       "test_files": sorted(p.name for p in tests)[:40],
       "note": "autonomy loop generated inventory"}
dst = ROOT / "docs" / "reports" / "project_inventory_20261129.json"
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
fence = chr(96) * 3
md = ROOT / "docs" / "reports" / "project_inventory_20261129.md"
md.write_text("# 项目清单（自主生成）\n\n" + fence + "\n" +
              "tests：%d\nmodules：%d\nscripts：%d\nreports：%d\n" % (
                  out["tests"], out["modules"], out["scripts"], out["reports"]) +
              fence + "\n", encoding="utf-8")
print(json.dumps({k: out[k] for k in ("tests", "modules", "scripts", "reports")},
                 ensure_ascii=False))
