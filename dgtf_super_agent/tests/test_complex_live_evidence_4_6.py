# -*- coding: utf-8 -*-
"""complex_live 任务 4-6 的真实 LLM 产出重放判据（零成本，不调 LLM）。"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.complex_live import (  # noqa: E402
    TASKS, compile_check, unittest_check, verifier_check, write_files)


def main():
    ev = ROOT / "docs" / "reports" / "complex_live_evidence_4_6.json"
    assert ev.is_file(), str(ev)
    d = json.loads(ev.read_text(encoding="utf-8"))
    assert d.get("provider") == "deepseek", d.get("provider")
    assert d.get("model") == "deepseek-chat", d.get("model")
    assert d.get("passed") == 3, d.get("passed")
    records = d.get("records") or []
    assert len(records) == 3, len(records)
    for i, r in enumerate(records):
        idx = int(r.get("index") or 0)
        task = TASKS[idx - 1]
        bodies = r.get("file_bodies") or {}
        assert bodies, "record%d:no_bodies" % idx
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_files(root, bodies, task["seed"])
            c = compile_check(root, task["compile"])
            u = unittest_check(root)
            v = verifier_check(root, task)
            assert c.get("ok"), (idx, c)
            assert u.get("ok"), (idx, u)
            assert v.get("ok"), (idx, v)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
