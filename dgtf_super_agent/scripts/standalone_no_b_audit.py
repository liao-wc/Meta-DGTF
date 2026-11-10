# -*- coding: utf-8 -*-
"""Audit that the standalone V2 chain does not import the DGTF production chain."""
import json, subprocess, sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent.parent
SUPER = PROJECT / "dgtf_super_agent"
ROOT = SUPER
FILES = ["meta_dgtf_agent/v2_mainchain.py", "meta_dgtf_agent/v2_chain_tools.py",
         "meta_dgtf_agent/v2_chain_runner.py", "meta_dgtf_agent/v2_chain_cli.py"]
checks = []
for rel in FILES:
    text = (ROOT / rel).read_text(encoding="utf-8")
    bad = [ln.strip() for ln in text.splitlines()
           if ln.strip().startswith(("import dgtf", "from dgtf"))]
    checks.append({"file": rel, "ok": not bad, "bad": bad})

code = ("import sys, tempfile; sys.path.insert(0, r'%s');" % SUPER +
        "from dgtf_super_agent.src.v2_chain_runner import run_workspace_chain;"
        "d=tempfile.mkdtemp();"
        "run_workspace_chain('t', d, d+'/runs');"
        "print('dgtf_v2' in sys.modules, 'dgtf_engine' in sys.modules)")
p = subprocess.run([sys.executable, "-c", code], cwd=str(PROJECT),
                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                   timeout=120)
out = (p.stdout or "").strip().splitlines()
loaded = out[-1] if out else ""
checks.append({"file": "runtime_imports", "ok": loaded == "False False",
               "detail": loaded, "stderr": (p.stderr or "")[-400:]})
ok = all(c["ok"] for c in checks)
data = {"schema": "meta_dgtf.standalone_no_b.v1", "ok": ok, "checks": checks}
(ROOT / "docs" / "standalone_no_b_audit_latest.json").write_text(
    json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": ok, "checks": [{"file": c["file"], "ok": c["ok"]} for c in checks]},
                 ensure_ascii=False))
raise SystemExit(0 if ok else 1)
