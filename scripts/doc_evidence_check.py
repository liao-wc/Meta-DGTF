# -*- coding: utf-8 -*-
"""Documentation evidence integrity: referenced files must exist."""
from __future__ import annotations
import json, re, sys
from pathlib import Path
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "reports" / "SA_FINAL_ACCEPTANCE_20261129.md"
text = DOC.read_text(encoding="utf-8")
refs = sorted(set(re.findall(
    r"docs/reports/[A-Za-z0-9_./\-]+\.(?:md|json|png|log)", text)))
missing = [p for p in refs if not (ROOT / p).is_file()]
out = {"ok": not missing, "doc": str(DOC), "refs": len(refs),
       "missing": missing}
(ROOT / "docs" / "reports" / "doc_evidence_check_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
raise SystemExit(0 if out["ok"] else 1)
